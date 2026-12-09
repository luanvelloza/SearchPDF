"""Deliberate dependency update with a 7-day quarantine (specs/005-install-packaging, R5).

Usage:  uv run python scripts/update_deps.py [--package NOME ...] [--security NOME=DATA ...]

1. Sets [tool.uv] exclude-newer to today - 7 days (UTC): versions published in the last week
   are not picked up yet.
2. --security NOME=DATA lets one package through the quarantine (a security fix published up to
   DATA, inclusive): [tool.uv] exclude-newer-package. Explain it in the commit.
3. uv lock --upgrade (or --upgrade-package for each --package).
4. Prints what changed and the direct dependencies with a newer release outside the tested
   range (the ceiling must be raised, and tested, by hand).

Only pyproject.toml and uv.lock are written. Exit code 0 with or without updates; 1 if uv fails.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUARANTINE_DAYS = 7
NEXT_STEPS = ("Próximos passos: uv sync --locked --all-extras; uv run pytest; "
              "uv run python scripts/audit_deps.py")


class UpdateError(Exception):
    """A user-facing error (message in Portuguese)."""


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


# -- quarantine (data-model.md: Quarentena.exclude-newer, Quarentena.exclude-newer-package) ----
def quarantine_date(now: datetime | None = None) -> str:
    """Today - 7 days, in UTC, as an absolute ISO-8601 date."""
    now = now or datetime.now(timezone.utc)
    day = now.astimezone(timezone.utc).date() - timedelta(days=QUARANTINE_DAYS)
    return f"{day.isoformat()}T00:00:00Z"


_EXCLUDE_NEWER = re.compile(r'^(exclude-newer\s*=\s*)"[^"]*"', re.MULTILINE)
_EXCLUDE_NEWER_PACKAGE = re.compile(r"^exclude-newer-package\s*=\s*\{[^}\n]*\}[ \t]*$",
                                    re.MULTILINE)


def set_exclude_newer(text: str, value: str) -> str:
    """Replace the value of the exclude-newer line, keeping everything else (comments too)."""
    new, count = _EXCLUDE_NEWER.subn(lambda m: f'{m.group(1)}"{value}"', text, count=1)
    if count != 1:
        raise UpdateError('pyproject.toml não tem a linha exclude-newer = "..." em [tool.uv].')
    return new


def parse_security(value: str) -> tuple[str, str]:
    """'NOME=AAAA-MM-DD' -> (normalized name, 'AAAA-MM-DDT23:59:59Z')."""
    name, sep, day = value.partition("=")
    try:
        if not (sep and name.strip()):
            raise ValueError
        parsed = date.fromisoformat(day.strip())
    except ValueError:
        raise UpdateError(f"--security espera NOME=AAAA-MM-DD (recebido: {value!r}).") from None
    return normalize(name.strip()), f"{parsed.isoformat()}T23:59:59Z"


def add_security_exception(text: str, name: str, day: str) -> str:
    """Let ``name`` through the quarantine for versions published up to ``day`` (inclusive)."""
    name, value = parse_security(f"{name}={day}")
    current = tomllib.loads(text).get("tool", {}).get("uv", {}).get("exclude-newer-package", {})
    packages = {**current, name: value}
    line = "exclude-newer-package = { " + ", ".join(
        f'{key} = "{packages[key]}"' for key in sorted(packages)) + " }"
    if _EXCLUDE_NEWER_PACKAGE.search(text):
        return _EXCLUDE_NEWER_PACKAGE.sub(line, text, count=1)
    match = re.search(r'^exclude-newer\s*=\s*"[^"]*"[^\n]*$', text, re.MULTILINE)
    if not match:
        raise UpdateError('pyproject.toml não tem a linha exclude-newer = "..." em [tool.uv].')
    return text[:match.end()] + "\n" + line + text[match.end():]


# -- registry and ranges -------------------------------------------------------------------
def parse_lock(text: str) -> dict[str, str]:
    """Locked version of every package from an index (spdf itself is left out)."""
    packages = tomllib.loads(text).get("package", []) if text else []
    return {normalize(p["name"]): p["version"] for p in packages
            if "registry" in p.get("source", {})}


_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_CEILING = re.compile(r"(?<![<>=!~])<(?!=)\s*([^,;\s]+)")


def _requirements(pyproject_text: str) -> list[str]:
    project = tomllib.loads(pyproject_text)["project"]
    lines = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        lines.extend(extra)
    own = normalize(project["name"])
    return [line for line in lines if normalize(_NAME.match(line).group(1)) != own]


def direct_names(pyproject_text: str) -> set[str]:
    """Declared dependencies: of the program, of the extras and of the groups (tools)."""
    lines = _requirements(pyproject_text)
    for group in tomllib.loads(pyproject_text).get("dependency-groups", {}).values():
        lines.extend(item for item in group if isinstance(item, str))  # skip include-group
    return {normalize(_NAME.match(line).group(1)) for line in lines}


def version_key(version: str) -> tuple[int, tuple[int, ...]]:
    """Enough of PEP 440 to compare releases: epoch and the numeric release."""
    epoch, _, rest = version.rpartition("!") if "!" in version else ("0", "", version)
    numbers = []
    for part in rest.split("."):
        digits = re.match(r"\d+", part)
        if not digits:
            break
        numbers.append(int(digits.group()))
        if digits.group() != part:
            break  # 2.0rc1: stop at the pre-release marker
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return int(epoch or 0), tuple(numbers)


def out_of_range(latest: dict[str, str], pyproject_text: str) -> list[tuple[str, str]]:
    """Direct dependencies whose latest release is at or above the ceiling, sorted by name."""
    ceilings: dict[str, str] = {}
    for line in _requirements(pyproject_text):
        match = _CEILING.search(line.split(";")[0])
        if match:
            ceilings[normalize(_NAME.match(line).group(1))] = match.group(1)
    found = []
    for name, version in latest.items():
        ceiling = ceilings.get(normalize(name))
        if ceiling and version_key(version) >= version_key(ceiling):
            found.append((normalize(name), version))
    return sorted(found)


def summarize(old: dict[str, str], new: dict[str, str], direct: set[str]) -> list[str]:
    changed = sorted(n for n in old.keys() & new.keys() if old[n] != new[n])
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    if not (changed or added or removed):
        return ["Nenhuma atualização."]
    lines = [f"Atualizadas: {len(changed)}"]
    width = max((len(n) for n in changed), default=0)
    for name in changed:
        tag = "" if name in direct else "   (indireta)"
        lines.append(f"  {name:<{width}} {old[name]} → {new[name]}{tag}")
    if added:
        lines.append("Novas: " + ", ".join(f"{n} {new[n]}" for n in added))
    if removed:
        lines.append("Removidas: " + ", ".join(f"{n} {old[n]}" for n in removed))
    return lines


# -- running uv ------------------------------------------------------------------------------
def uv_executable() -> str:
    uv = os.environ.get("UV") or shutil.which("uv")
    if not uv:
        raise UpdateError("uv não encontrado. Instale com: winget install --id=astral-sh.uv -e")
    return uv


def latest_versions() -> dict[str, str] | None:
    """Newest release of each installed package, ignoring the ceilings (None if unknown)."""
    proc = subprocess.run([uv_executable(), "pip", "list", "--outdated", "--format", "json"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        return None
    try:
        return {p["name"]: p["latest_version"] for p in json.loads(proc.stdout or "[]")}
    except (ValueError, KeyError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--package", action="append", default=[], metavar="NOME",
                        help="atualizar só este pacote (pode repetir)")
    parser.add_argument("--security", action="append", default=[], metavar="NOME=DATA",
                        help="correção de segurança dentro da quarentena (pode repetir)")
    args = parser.parse_args(argv)
    pyproject = ROOT / "pyproject.toml"
    lock_path = ROOT / "uv.lock"
    try:
        text = set_exclude_newer(pyproject.read_text(encoding="utf-8"), quarantine_date())
        for value in args.security:
            name, _ = parse_security(value)
            text = add_security_exception(text, name, value.partition("=")[2].strip())
        pyproject.write_text(text, encoding="utf-8", newline="\n")
        old = parse_lock(lock_path.read_text(encoding="utf-8") if lock_path.exists() else "")
        command = [uv_executable(), "lock"]
        if args.package:
            for name in args.package:
                command += ["--upgrade-package", name]
        else:
            command.append("--upgrade")
    except UpdateError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return 1
    print(f"Quarentena: versões publicadas até {quarantine_date()[:10]}.")
    if subprocess.run(command, cwd=ROOT).returncode != 0:
        print("✖ O uv lock falhou (mensagem acima).", file=sys.stderr)
        return 1
    new = parse_lock(lock_path.read_text(encoding="utf-8"))
    for line in summarize(old, new, direct_names(text)):
        print(line)
    latest = latest_versions()
    if latest is None:
        print("ℹ Não foi possível consultar as versões mais novas (faixas não conferidas).")
    else:
        outside = out_of_range(latest, text)
        if outside:
            print("Fora da faixa testada (precisa subir o teto e testar): "
                  + ", ".join(f"{n} {v}" for n, v in outside))
    print(NEXT_STEPS)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # ✔/✖ and accents also through a pipe
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
