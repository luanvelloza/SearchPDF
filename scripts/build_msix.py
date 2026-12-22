"""Build the MSIX package of SearchPDF for the Microsoft Store (014, contracts/pacote-e-publicacao.md §1).

Usage:
    uv run python scripts/build_exe.py           (first: the program, the same of the .zip)
    uv run python scripts/build_msix.py          (test package, identity SearchPDF.Teste)
    uv run python scripts/build_msix.py --store  (the package sent to Partner Center)

The test package goes to build/msix: the folder pacote/ and SearchPDF-X.Y.Z-x64-teste.msix,
unsigned. With Developer Mode on, the folder is installed without a signature:

    Add-AppxPackage -Register build\\msix\\pacote\\AppxManifest.xml

--store writes dist/SearchPDF-X.Y.Z-x64.msix and its .sha256, with the identity of
packaging/msix/identity.toml. It refuses a tree with changes, a commit without the tag of the
version, a 0.x version and an identity that is empty or the test one. Partner Center signs it.

makeappx and makepri come from the official NuGet package Microsoft.Windows.SDK.BuildTools,
downloaded once to build/tools and checked against a fixed SHA-256 before it is extracted
(research R2). They do not go into the package.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MSIX = ROOT / "packaging" / "msix"
IMAGES = ROOT / "packaging" / "icon" / "msix"
PACKAGES = ROOT / "build" / "package"  # what scripts/build_exe.py leaves
TOOLS = ROOT / "build" / "tools"
EDITION = {"name": "Microsoft Store", "engines": ["windows"]}

TOOLS_VERSION = "10.0.28000.2957"
TOOLS_SHA256 = "b7163fc6f636172726d0985963e4f7f11c41afe1c7fdfe78f8051877360ed696"
TOOLS_URL = ("https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.buildtools/"
             f"{TOOLS_VERSION}/microsoft.windows.sdk.buildtools.{TOOLS_VERSION}.nupkg")
TOOLS_BIN = "bin/10.0.28000.0/x64"


class BuildError(Exception):
    """The package cannot be built; the message says why."""


@dataclass(frozen=True)
class Identity:
    """The identity of the package: Partner Center's, or the one of the test package."""

    name: str
    publisher: str
    publisher_display_name: str
    display_name: str = "SearchPDF"


TEST_IDENTITY = Identity("SearchPDF.Teste", "CN=SearchPDF Teste", "Luan Velloza",
                         "SearchPDF (teste)")


# -- version and identity ----------------------------------------------------------------------
def project_version() -> str:
    text = (ROOT / "src" / "spdf" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise BuildError("__version__ não encontrado em src/spdf/__init__.py.")
    return match.group(1)


def package_version(version: str) -> str:
    """X.Y.Z -> X.Y.Z.0: the fourth number belongs to the Store and must be 0."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise BuildError(f"Versão {version!r} não é X.Y.Z.")
    return f"{version}.0"


def read_identity(path: Path = MSIX / "identity.toml") -> Identity:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Identity(*(str(data.get(key, "")).strip()
                      for key in ("name", "publisher", "publisher_display_name")))


def git_state() -> tuple[bool, list[str]]:
    """(the tree has no changes, the tags of the current commit)."""
    git = shutil.which("git")
    if git is None:
        raise BuildError("git não encontrado.")
    status = subprocess.run([git, "status", "--porcelain"], cwd=ROOT, capture_output=True,
                            text=True, check=True).stdout
    tags = subprocess.run([git, "tag", "--points-at", "HEAD"], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout.split()
    return not status.strip(), tags


def store_problems(version: str, identity: Identity, clean: bool, tags: list[str]) -> list[str]:
    """Why this cannot be the package sent to the Store (empty: it can)."""
    problems = []
    if not clean:
        problems.append("há mudanças não salvas em commit")
    if f"v{version}" not in tags:
        problems.append(f"o commit atual não tem a tag v{version}")
    if version.split(".")[0] == "0":
        problems.append(f"a Store não aceita a versão {version}: a primeira é 1.0.0")
    if not (identity.name and identity.publisher and identity.publisher_display_name):
        problems.append("packaging/msix/identity.toml ainda não foi preenchido com a identidade "
                        "do Partner Center")
    elif (identity.name, identity.publisher) == (TEST_IDENTITY.name, TEST_IDENTITY.publisher):
        problems.append("packaging/msix/identity.toml tem a identidade de teste")
    return problems


def fill_manifest(template: str, identity: Identity, version: str) -> str:
    values = {"@NAME@": identity.name, "@PUBLISHER@": identity.publisher,
              "@PUBLISHER_DISPLAY_NAME@": identity.publisher_display_name,
              "@DISPLAY_NAME@": identity.display_name, "@VERSION@": package_version(version)}
    for key, value in values.items():
        template = template.replace(key, _xml(value))
    return template


def _xml(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 .replace('"', "&quot;"))


# -- the tools ---------------------------------------------------------------------------------
def _download(url: str, target: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)


def fetch_tools(folder: Path = TOOLS, download=_download) -> Path:
    """The folder with makeappx.exe and makepri.exe, downloaded and checked once."""
    extracted = folder / TOOLS_VERSION
    tools = extracted / TOOLS_BIN
    if (tools / "makeappx.exe").is_file() and (tools / "makepri.exe").is_file():
        return tools
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / f"buildtools-{TOOLS_VERSION}.nupkg"
    if not archive.is_file():
        partial = archive.with_name(archive.name + ".partial")
        download(TOOLS_URL, partial)
        partial.replace(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != TOOLS_SHA256:
        archive.unlink()
        raise BuildError(f"SHA-256 inesperado das ferramentas da Microsoft ({digest}); nada foi "
                         "extraído. Rode de novo para baixar outra vez.")
    shutil.rmtree(extracted, ignore_errors=True)
    with zipfile.ZipFile(archive) as package:
        for member in package.namelist():
            if member.startswith(TOOLS_BIN + "/"):
                package.extract(member, extracted)
    return tools


def _run(command: list[str]) -> None:
    proc = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if proc.returncode != 0:
        raise BuildError(f"{Path(command[0]).name} falhou (código {proc.returncode}):\n"
                         + (proc.stdout + proc.stderr)[-3000:])


# -- the package -------------------------------------------------------------------------------
def find_program(version: str, store: bool) -> Path:
    """The folder of build_exe.py for this version (the release build for the Store)."""
    names = [f"spdf-{version}-windows-x64"] + ([] if store else [f"spdf-{version}-dev-windows-x64"])
    for name in names:
        if (PACKAGES / name / "programa" / "spdf-gui.exe").is_file():
            return PACKAGES / name
    raise BuildError(f"Gere antes o executável da versão {version}: "
                     "uv run python scripts/build_exe.py")


def assemble(built: Path, folder: Path, identity: Identity, version: str, tools: Path) -> None:
    """The package folder: the program, the licenses, the edition, the images and the manifest."""
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(built / "programa", folder)
    shutil.copytree(built / "licencas", folder / "licencas")
    shutil.copy2(built / "LICENCAS.txt", folder)
    (folder / "lib" / "spdf" / "shared" / "edition.json").write_text(
        json.dumps(EDITION, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest = fill_manifest((MSIX / "AppxManifest.xml").read_text(encoding="utf-8"), identity,
                             version)
    (folder / "AppxManifest.xml").write_text(manifest, encoding="utf-8")
    shutil.copytree(IMAGES, folder / "Assets")
    # resources.pri from a folder with only the images: the index has nothing of the program.
    index = folder.parent / f"{folder.name}-pri"
    shutil.rmtree(index, ignore_errors=True)
    shutil.copytree(IMAGES, index / "Assets")
    shutil.copy2(folder / "AppxManifest.xml", index)
    _run([str(tools / "makepri.exe"), "new", "/pr", str(index), "/cf", str(MSIX / "priconfig.xml"),
          "/mn", str(index / "AppxManifest.xml"), "/of", str(folder / "resources.pri"), "/o"])
    shutil.rmtree(index)


def pack(folder: Path, target: Path, tools: Path) -> None:
    target.unlink(missing_ok=True)
    _run([str(tools / "makeappx.exe"), "pack", "/o", "/d", str(folder), "/p", str(target)])


def build(store: bool, version: str | None, output: Path | None) -> Path:
    real = project_version()
    if store:
        if version is not None:
            raise BuildError("--version é só para o pacote de teste.")
        clean, tags = git_state()
        identity = read_identity()
        problems = store_problems(real, identity, clean, tags)
        if problems:
            raise BuildError("O pacote da Store não pode ser gerado: " + "; ".join(problems) + ".")
    else:
        identity = TEST_IDENTITY
    built = find_program(real, store)
    version = version or real
    package_version(version)  # X.Y.Z before anything is copied
    tools = fetch_tools()
    work = output or (ROOT / "build" / "msix")
    folder = work / "pacote"
    assemble(built, folder, identity, version, tools)
    if not store:
        target = work / f"SearchPDF-{version}-x64-teste.msix"
        pack(folder, target, tools)
        print(f"✔ {folder}\n✔ {target} (sem assinatura; instale a pasta no modo de desenvolvedor)")
        return target
    dist = output or (ROOT / "dist")
    dist.mkdir(parents=True, exist_ok=True)
    target = dist / f"SearchPDF-{version}-x64.msix"
    pack(folder, target, tools)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    with (dist / f"{target.name}.sha256").open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{digest}  {target.name}\n")
    print(f"✔ {target}\n  {target.stat().st_size / 1024 / 1024:.1f} MB · SHA-256 {digest}")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", action="store_true",
                        help="o pacote enviado ao Partner Center (dist/), com identity.toml")
    parser.add_argument("--version", help="outra versão X.Y.Z, só no pacote de teste (para o "
                                          "teste de atualização)")
    parser.add_argument("--output", type=Path, help="outra pasta de saída (testes)")
    args = parser.parse_args(argv)
    try:
        build(args.store, args.version, args.output.resolve() if args.output else None)
    except BuildError as exc:
        print(f"✖ {exc}")
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # ✔/✖ and accents also through a pipe
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
