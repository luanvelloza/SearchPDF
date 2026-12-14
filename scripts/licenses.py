"""Third-party license list and texts, checked against the constitution (005, research R7).

Usage:  uv run python scripts/licenses.py [--output ARQUIVO] [--texts PASTA] [--check]
                                          [--tools] [--bundle]

Reads the distributions of the environment it runs in (development or the executable's).

- Scope: what ships with spdf, i.e. its dependencies and those of the installed extras,
  followed transitively. The tools (dev, build and audit groups) are left out.
- --output: the list; Markdown (THIRD_PARTY_LICENSES.md) or plain text (.txt, the package).
- --texts: copies each library's license files into PASTA/<name>-<version>/.
- --bundle: for the executable package: adds the Python runtime, the cx_Freeze base
  executable (freeze-core) and cx_Freeze's startup code, copied into the package, to the list
  and to the texts.
- --check: exit code 1 if a license is forbidden or unknown (constitution, "Licença").
- --tools: checks only the tools, by the tools rule (constitution 2.3.0): weak copyleft
  (LGPL, MPL) accepted; GPL, AGPL or unknown -> exit code 1.

A license comes from License-Expression (PEP 639), else the classifiers, else the License field
when it is a valid SPDX expression, else packaging/license-overrides.toml (filled by hand).
Components bundled inside a library with no metadata of their own (e.g. the WebView2 SDK DLLs
inside pywebview, 013) are listed in the same file under [embedded] and ship with that library.
Standard library only (packaging.markers is used when available, to evaluate markers exactly).
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import re
import shutil
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = ROOT / "packaging" / "license-overrides.toml"
PROJECT = "spdf"

# -- license classes ------------------------------------------------------------------------
PERMISSIVE = {
    "MIT", "MIT-0", "MIT-CMU", "BSD", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "Apache-2.0",
    "ISC", "PSF-2.0", "Python-2.0", "Unlicense", "HPND", "Zlib", "CC0-1.0", "BSL-1.0",
}
WEAK_COPYLEFT_PER_FILE = {"MPL-2.0"}  # accepted only in indirect, unmodified dependencies
WEAK_COPYLEFT = {"MPL-2.0", "LGPL-2.0", "LGPL-2.1", "LGPL-3.0", "LGPL"}  # tools only
STRONG_COPYLEFT = {"GPL-2.0", "GPL-3.0", "GPL", "AGPL-3.0", "AGPL"}

CLASSIFIERS = {
    "MIT License": "MIT",
    "MIT No Attribution License (MIT-0)": "MIT-0",
    "BSD License": "BSD",
    "Apache Software License": "Apache-2.0",
    "ISC License (ISCL)": "ISC",
    "Python Software Foundation License": "PSF-2.0",
    "The Unlicense (Unlicense)": "Unlicense",
    "Historical Permission Notice and Disclaimer (HPND)": "HPND",
    "zlib/libpng License": "Zlib",
    "Boost Software License 1.0 (BSL-1.0)": "BSL-1.0",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "GNU Lesser General Public License v2 (LGPLv2)": "LGPL-2.0",
    "GNU Lesser General Public License v2 or later (LGPLv2+)": "LGPL-2.0-or-later",
    "GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0",
    "GNU Lesser General Public License v3 or later (LGPLv3+)": "LGPL-3.0-or-later",
    "GNU Library or Lesser General Public License (LGPL)": "LGPL",
    "GNU General Public License (GPL)": "GPL",
    "GNU General Public License v2 (GPLv2)": "GPL-2.0",
    "GNU General Public License v2 or later (GPLv2+)": "GPL-2.0-or-later",
    "GNU General Public License v3 (GPLv3)": "GPL-3.0",
    "GNU General Public License v3 or later (GPLv3+)": "GPL-3.0-or-later",
    "GNU Affero General Public License v3": "AGPL-3.0",
    "GNU Affero General Public License v3 or later (AGPLv3+)": "AGPL-3.0-or-later",
}

# Ranks: OR keeps the best option, AND the worst part.
RANK = {"permitida": 0, "permitida-indireta": 1, "desconhecida": 2, "proibida": 3}


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _base_id(license_id: str) -> str:
    """'GPL-3.0-or-later' -> 'GPL-3.0'; 'LGPL-2.1-only' -> 'LGPL-2.1'."""
    return re.sub(r"(-only|-or-later|\+)$", "", license_id)


def _known(license_id: str) -> bool:
    base = _base_id(license_id)
    return base in PERMISSIVE | WEAK_COPYLEFT | STRONG_COPYLEFT


def program_id_status(license_id: str, relation: str) -> str:
    base = _base_id(license_id)
    if base in PERMISSIVE:
        return "permitida"
    if base in WEAK_COPYLEFT_PER_FILE:
        return "permitida-indireta" if relation == "indireta" else "proibida"
    if base in WEAK_COPYLEFT | STRONG_COPYLEFT:
        return "proibida"
    return "desconhecida"


def tool_id_status(license_id: str) -> str:
    base = _base_id(license_id)
    if base in PERMISSIVE | WEAK_COPYLEFT:
        return "permitida"
    if base in STRONG_COPYLEFT:
        return "proibida"
    return "desconhecida"


# -- SPDX expressions: id, WITH, AND, OR and parentheses ---------------------------------------
_TOKEN = re.compile(r"\(|\)|[A-Za-z0-9.+:-]+")


def _tokens(expression: str) -> list[str]:
    tokens = _TOKEN.findall(expression)
    if "".join(tokens) != re.sub(r"\s+", "", expression):
        raise ValueError(expression)  # characters outside the grammar (commas, prose...)
    return tokens


def evaluate(expression: str, id_status) -> str:
    """Status of an SPDX expression; ``id_status(id)`` rates a single license id."""
    tokens = _tokens(expression)
    pos = 0

    def peek() -> str | None:
        return tokens[pos] if pos < len(tokens) else None

    def take() -> str:
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError(expression)
        pos += 1
        return tokens[pos - 1]

    def factor() -> str:
        token = take()
        if token == "(":
            result = either()
            if take() != ")":
                raise ValueError(expression)
            return result
        if token in ("(", ")") or token.upper() in ("AND", "OR", "WITH"):
            raise ValueError(expression)
        if (peek() or "").upper() == "WITH":
            take()
            take()  # the exception (LLVM-exception, Classpath-exception-2.0...) only adds rights
        return id_status(token)

    def both() -> str:
        result = factor()
        while (peek() or "").upper() == "AND":
            take()
            result = max(result, factor(), key=RANK.__getitem__)
        return result

    def either() -> str:
        result = both()
        while (peek() or "").upper() == "OR":
            take()
            result = min(result, both(), key=RANK.__getitem__)
        return result

    result = either()
    if pos != len(tokens):
        raise ValueError(expression)
    return result


def _valid_expression(text: str) -> bool:
    try:
        ids = [t for t in _tokens(text) if t not in "()" and t.upper() not in ("AND", "OR")]
        evaluate(text, lambda i: "permitida")
    except ValueError:
        return False
    names = [t for i, t in enumerate(ids) if i == 0 or ids[i - 1].upper() != "WITH"]
    return bool(names) and all(_known(t) for t in names if t.upper() != "WITH")


def program_status(expression: str | None, relation: str) -> str:
    """data-model.md: Item da lista de licenças.situação, for what ships with spdf."""
    if not expression:
        return "desconhecida"
    try:
        return evaluate(expression, lambda i: program_id_status(i, relation))
    except ValueError:
        return "desconhecida"


def tool_status(expression: str | None) -> str:
    if not expression:
        return "desconhecida"
    try:
        return evaluate(expression, tool_id_status)
    except ValueError:
        return "desconhecida"


# -- distributions -----------------------------------------------------------------------------
@dataclass(frozen=True)
class Dist:
    name: str
    version: str
    license_expression: str | None = None
    classifiers: tuple[str, ...] = ()
    license_field: str | None = None
    requires: tuple[str, ...] = ()
    extras: tuple[str, ...] = ()
    license_files: tuple[Path, ...] = field(default=(), compare=False)


_LICENSE_NAME = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.IGNORECASE)


def _from_metadata(dist: metadata.Distribution) -> Dist:
    md = dist.metadata
    license_field = (md.get("License") or "").strip()
    files = []
    for f in dist.files or []:
        parts = f.parts
        in_dist_info = parts and parts[0].endswith(".dist-info")
        if in_dist_info and ("licenses" in parts[1:-1] or _LICENSE_NAME.match(parts[-1])):
            files.append(Path(dist.locate_file(f)))
    return Dist(
        name=md["Name"], version=md["Version"],
        license_expression=(md.get("License-Expression") or "").strip() or None,
        classifiers=tuple(md.get_all("Classifier") or ()),
        license_field=license_field if license_field and "\n" not in license_field else None,
        requires=tuple(dist.requires or ()),
        extras=tuple(md.get_all("Provides-Extra") or ()),
        license_files=tuple(files),
    )


def installed_dists() -> list[Dist]:
    seen: dict[str, Dist] = {}
    for dist in metadata.distributions():
        item = _from_metadata(dist)
        seen.setdefault(normalize(item.name), item)
    return list(seen.values())


@dataclass(frozen=True)
class Embedded:
    """A component bundled inside a library, with no metadata of its own ([embedded])."""

    name: str
    version: str
    license: str
    inside: str
    files: tuple[Path, ...] = field(default=(), compare=False)


def load_embedded(path: Path = OVERRIDES, *, base: Path | None = None) -> list[Embedded]:
    """[embedded] of license-overrides.toml; files are relative to the file's folder."""
    if not path.exists():
        return []
    base = path.parent if base is None else base
    table = tomllib.loads(path.read_text(encoding="utf-8")).get("embedded", {})
    return [Embedded(name, entry["version"], entry["license"], entry["inside"],
                     tuple(base / f for f in entry.get("files", ())))
            for name, entry in table.items()]


def load_overrides(path: Path = OVERRIDES) -> dict[str, str]:
    if not path.exists():
        return {}
    packages = tomllib.loads(path.read_text(encoding="utf-8")).get("packages", {})
    return {normalize(name): entry["license"] for name, entry in packages.items()}


def license_of(dist: Dist, overrides: dict[str, str]) -> tuple[str | None, str]:
    """data-model.md: Item da lista de licenças.licença -> (SPDX expression, origin)."""
    if dist.license_expression:
        return dist.license_expression, "License-Expression"
    found = [CLASSIFIERS[c.split("::")[-1].strip()] for c in dist.classifiers
             if c.startswith("License ::") and c.split("::")[-1].strip() in CLASSIFIERS]
    if found:
        return " OR ".join(dict.fromkeys(found)), "classificador"
    if dist.license_field and _valid_expression(dist.license_field):
        return dist.license_field, "License"
    if normalize(dist.name) in overrides:
        return overrides[normalize(dist.name)], "license-overrides.toml"
    return None, ""


# -- scope: spdf and its extras, followed transitively (Item da lista de licenças.relação) ----
_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")

try:  # exact marker evaluation when packaging is available (it is in both environments)
    from packaging.markers import Marker
except ImportError:  # pragma: no cover - fallback: rely on what is installed
    Marker = None


def _applies(marker_text: str, extras: tuple[str, ...]) -> bool:
    if not marker_text:
        return True
    if Marker is None:
        return "extra" not in marker_text or bool(extras)
    marker = Marker(marker_text)
    return any(marker.evaluate({"extra": extra}) for extra in (*extras, ""))


def _dependencies(dist: Dist, extras: tuple[str, ...]) -> list[str]:
    names = []
    for requirement in dist.requires:
        spec, _, marker = requirement.partition(";")
        if _applies(marker.strip(), extras):
            names.append(normalize(_REQ_NAME.match(spec).group(1)))
    return names


def program_scope(dists: list[Dist]) -> dict[str, str]:
    """Normalized name -> 'direta' or 'indireta' for what ships with spdf."""
    by_name = {normalize(d.name): d for d in dists}
    root = by_name[PROJECT]
    relation: dict[str, str] = {}
    queue = []
    for name in _dependencies(root, root.extras or ("",)):
        if name != PROJECT and name in by_name and name not in relation:
            relation[name] = "direta"
            queue.append(name)
    while queue:
        for name in _dependencies(by_name[queue.pop()], ()):
            if name != PROJECT and name in by_name and name not in relation:
                relation[name] = "indireta"
                queue.append(name)
    return relation


@dataclass(frozen=True)
class Item:
    """data-model.md: Item da lista de licenças."""

    name: str
    version: str
    license: str | None
    origin: str
    relation: str
    status: str
    files: tuple[Path, ...] = field(default=(), compare=False)


def program_items(dists: list[Dist], overrides: dict[str, str]) -> list[Item]:
    by_name = {normalize(d.name): d for d in dists}
    items = []
    for name, relation in program_scope(dists).items():
        dist = by_name[name]
        expression, origin = license_of(dist, overrides)
        items.append(Item(dist.name, dist.version, expression, origin, relation,
                          program_status(expression, relation), dist.license_files))
    return sorted(items, key=lambda i: normalize(i.name))


def embedded_items(dists: list[Dist], embedded: list[Embedded]) -> list[Item]:
    """The components bundled inside a library that ships with spdf."""
    shipped = set(program_scope(dists))
    return [Item(e.name, e.version, e.license, "license-overrides.toml", f"embutida ({e.inside})",
                 program_status(e.license, "indireta"), e.files)
            for e in embedded if normalize(e.inside) in shipped]


def tool_items(dists: list[Dist], overrides: dict[str, str]) -> list[Item]:
    shipped = set(program_scope(dists)) | {PROJECT}
    items = []
    for dist in dists:
        if normalize(dist.name) in shipped:
            continue
        expression, origin = license_of(dist, overrides)
        items.append(Item(dist.name, dist.version, expression, origin, "ferramenta",
                          tool_status(expression), dist.license_files))
    return sorted(items, key=lambda i: normalize(i.name))


def bundle_items(dists: list[Dist], overrides: dict[str, str]) -> list[Item]:
    """Copied into the executable package besides the libraries: Python and the cx_Freeze base."""
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    version = ".".join(map(str, sys.version_info[:3]))
    items = [Item("Python", version, "PSF-2.0", "python.org", "executável",
                  program_status("PSF-2.0", "direta"),
                  (python_license,) if python_license.exists() else ())]
    labels = {"freeze-core": "freeze-core (executável-base)",   # bases/console-*.exe
              "cx-freeze": "cx_Freeze (inicialização do executável)"}
    for dist in dists:
        label = labels.get(normalize(dist.name))
        if label:
            expression, origin = license_of(dist, overrides)
            items.append(Item(label, dist.version, expression, origin, "executável",
                              program_status(expression, "direta"), dist.license_files))
    return items


# -- output ------------------------------------------------------------------------------------
MARKDOWN_HEADER = """# Licenças de terceiros

Gerado por `scripts/licenses.py`; não edite à mão. Bibliotecas distribuídas com o `spdf`: as
dependências do programa e de todos os extras (motores de OCR e janela), e os componentes
embutidos nelas. As ferramentas de desenvolvimento não são distribuídas e não entram nesta lista.

| Biblioteca | Versão | Licença | Relação |
|---|---|---|---|
"""


def render(items: list[Item], markdown: bool) -> str:
    if markdown:
        rows = [f"| {i.name} | {i.version} | {i.license or '?'} | {i.relation} |" for i in items]
        return MARKDOWN_HEADER + "\n".join(rows) + "\n"
    lines = ["Licenças de terceiros distribuídas com o spdf (biblioteca versão · licença · relação).",
             "Os textos estão na pasta licencas.", ""]
    lines += [f"{i.name} {i.version} · {i.license or '?'} · {i.relation}" for i in items]
    return "\n".join(lines) + "\n"


def copy_texts(items: list[Item], folder: Path) -> list[str]:
    """Copy each item's license files; returns the names without any file."""
    missing = []
    for item in items:
        if not item.files:
            missing.append(item.name)
            continue
        library = item.name.split(" (")[0]  # "freeze-core (executável-base)" -> "freeze-core"
        target = folder / re.sub(r"[^\w.+-]+", "_", f"{library}-{item.version}")
        for path in item.files:
            parts = path.parts
            relative = Path(*parts[parts.index("licenses") + 1:]) if "licenses" in parts \
                else Path(path.name)
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / relative)
    return missing


def _problems(items: list[Item]) -> list[Item]:
    return [i for i in items if i.status in ("proibida", "desconhecida")]


def _describe(item: Item) -> str:
    license_text = item.license or "sem licença identificada"
    return f"    {item.name} {item.version}: {license_text} ({item.status})"


def main(argv: list[str] | None = None, *, dists: list[Dist] | None = None,
         overrides: dict[str, str] | None = None,
         embedded: list[Embedded] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, help="grava a lista (.md ou .txt)")
    parser.add_argument("--texts", type=Path, help="copia os textos das licenças para a pasta")
    parser.add_argument("--check", action="store_true", help="código 1 com licença proibida ou desconhecida")
    parser.add_argument("--tools", action="store_true", help="confere só as ferramentas")
    parser.add_argument("--bundle", action="store_true", help="acrescenta o Python e o executável-base")
    args = parser.parse_args(argv)
    dists = installed_dists() if dists is None else dists
    overrides = load_overrides() if overrides is None else overrides
    embedded = load_embedded() if embedded is None else embedded

    if args.tools:
        items = tool_items(dists, overrides)
        for item in items:
            print(f"  {item.name} {item.version} · {item.license or '?'} · {item.status}")
        problems = _problems(items)
        if problems:
            print(f"✖ {len(problems)} ferramenta(s) com licença proibida ou desconhecida "
                  "(constituição 2.3.0: GPL e AGPL não são aceitas nem nas ferramentas):")
            print("\n".join(_describe(i) for i in problems))
            return 1
        print(f"✔ {len(items)} ferramentas, todas com licença aceita.")
        return 0

    items = program_items(dists, overrides) + embedded_items(dists, embedded)
    if args.bundle:
        items = bundle_items(dists, overrides) + items
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(render(items, args.output.suffix.lower() == ".md"),
                               encoding="utf-8", newline="\n")
    if args.texts:
        missing = copy_texts(items, args.texts)
        if missing:
            print("ℹ Sem arquivo de licença no pacote (a lista registra a licença): "
                  + ", ".join(missing))
    problems = _problems(items)
    if problems:
        print(f"✖ {len(problems)} licença(s) proibida(s) ou desconhecida(s):")
        print("\n".join(_describe(i) for i in problems))
        print("  Uma licença sem metadados pode ser preenchida em packaging/license-overrides.toml.")
        return 1 if args.check else 0
    print(f"✔ {len(items)} bibliotecas, todas com licença compatível com MIT.")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # ✔/✖ and accents also through a pipe
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
