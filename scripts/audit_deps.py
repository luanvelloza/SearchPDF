"""Known-vulnerability check of the locked dependencies (specs/005-install-packaging, R6).

Usage:  uv run python scripts/audit_deps.py

1. uv export: the locked list (every extra and group, with hashes) to a temporary file.
2. pip-audit on that list, against the public vulnerability database (PyPI/OSV). Only package
   names and versions leave the machine, never user data.
3. Each vulnerability is "aceita" when a valid exception in packaging/audit-exceptions.toml
   covers it (same package, id or alias, review_by not past), otherwise "bloqueia".

Exit codes: 0 nothing blocks; 1 something blocks; 2 the tool failed (no internet, bad file).
Standard library only (pip-audit runs as a separate program).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCEPTIONS = ROOT / "packaging" / "audit-exceptions.toml"
EXCEPTIONS_LABEL = "packaging/audit-exceptions.toml"


class AuditError(Exception):
    """The check could not run (message in Portuguese)."""


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass(frozen=True)
class VulnException:
    """data-model.md: Exceção de vulnerabilidade (id, package, reason, review_by)."""

    id: str
    package: str
    reason: str
    review_by: date


@dataclass(frozen=True)
class Finding:
    """data-model.md: Resultado da verificação de vulnerabilidades."""

    package: str
    version: str
    id: str
    fix: str
    status: str  # "aceita" or "bloqueia"
    review_by: date | None = None


def load_exceptions(path: Path) -> list[VulnException]:
    if not path.exists():
        return []
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8")).get("exception", [])
    except tomllib.TOMLDecodeError as exc:
        raise AuditError(f"{EXCEPTIONS_LABEL} inválido: {exc}") from exc
    result = []
    for number, entry in enumerate(entries, start=1):
        fields = {key: entry.get(key) for key in ("id", "package", "reason", "review_by")}
        missing = [key for key in ("id", "package", "reason") if not isinstance(fields[key], str)
                   or not fields[key].strip()]
        if missing or not isinstance(fields["review_by"], date):
            problem = (f"falta {', '.join(missing)}" if missing
                       else "review_by deve ser uma data (ex.: 2027-01-31)")
            raise AuditError(f"{EXCEPTIONS_LABEL}, exceção {number}: {problem}.")
        result.append(VulnException(fields["id"].strip(), normalize(fields["package"]),
                                    fields["reason"].strip(), fields["review_by"]))
    return result


def classify(report: dict, exceptions: list[VulnException], today: date) -> list[Finding]:
    findings = []
    for dep in report.get("dependencies", []):
        name = normalize(dep["name"])
        for vuln in dep.get("vulns", []):
            ids = {vuln["id"], *vuln.get("aliases", [])}
            match = next((e for e in exceptions if e.package == name and e.id in ids
                          and e.review_by >= today), None)
            fixes = vuln.get("fix_versions") or []
            findings.append(Finding(
                package=dep["name"], version=dep["version"], id=vuln["id"],
                fix=fixes[0] if fixes else "sem correção",
                status="aceita" if match else "bloqueia",
                review_by=match.review_by if match else None,
            ))
    return findings


def _tool(name: str) -> str:
    found = os.environ.get("UV") if name == "uv" else None
    found = found or shutil.which(name)
    if not found:
        raise AuditError(f"{name} não encontrado.")
    return found


def run_pip_audit() -> dict:
    """uv export (with hashes) + pip-audit --format json; returns the parsed report."""
    with tempfile.TemporaryDirectory(prefix="spdf-audit-") as folder:
        requirements = Path(folder) / "requirements.txt"
        export = subprocess.run(
            [_tool("uv"), "export", "--format", "requirements-txt", "--all-extras",
             "--all-groups", "--no-emit-project", "--locked", "--quiet",
             "--output-file", str(requirements)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if export.returncode != 0:
            raise AuditError(f"uv export falhou: {export.stderr.strip()}")
        audit = subprocess.run(
            [sys.executable, "-m", "pip_audit", "-r", str(requirements), "--require-hashes",
             "--disable-pip", "--format", "json", "--progress-spinner", "off"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        report = json.loads(audit.stdout)
        report["dependencies"]  # noqa: B018 - shape check
    except (ValueError, KeyError, TypeError):
        detail = audit.stderr.strip().splitlines()[-1:] or ["sem saída"]
        raise AuditError(f"pip-audit falhou: {detail[0]}") from None
    return report


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def main(argv: list[str] | None = None, *, run_audit: Callable[[], dict] = run_pip_audit,
         exceptions_path: Path = EXCEPTIONS, today: date | None = None) -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    today = today or date.today()
    try:
        exceptions = load_exceptions(exceptions_path)
        report = run_audit()
    except AuditError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return 2
    checked = len(report.get("dependencies", []))
    findings = classify(report, exceptions, today)
    blocking = [f for f in findings if f.status == "bloqueia"]
    accepted = [f for f in findings if f.status == "aceita"]
    if not findings:
        print(f"✔ Nenhuma vulnerabilidade conhecida ({checked} pacotes verificados).")
        return 0
    if blocking:
        print(f"✖ {_plural(len(blocking), 'vulnerabilidade', 'vulnerabilidades')} "
              "sem correção ou justificativa:")
        for f in blocking:
            fix = f"corrigida em {f.fix}" if f.fix != "sem correção" else f.fix
            print(f"    {f.package} {f.version} — {f.id} — {fix}")
    else:
        print(f"✔ Nenhuma vulnerabilidade sem justificativa ({checked} pacotes verificados).")
    if accepted:
        until = min(f.review_by for f in accepted)
        print(f"ℹ {_plural(len(accepted), 'exceção aceita', 'exceções aceitas')} "
              f"({EXCEPTIONS_LABEL}), revisar até {until.isoformat()}.")
    return 1 if blocking else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # ✔/✖ and accents also through a pipe
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
