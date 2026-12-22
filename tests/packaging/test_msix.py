"""The test package of the Store, installed for real in Developer Mode (014 US1, T041).

Marker `packaging`: excluded from the default run. Run with:  uv run pytest -m packaging
Needs Developer Mode and the program of scripts/build_exe.py (built here if missing). Installs
the test identity SearchPDF.Teste, never the one of the Store, and removes it at the end.

Checks: the content of the package, `spdf --version` through the alias, the data in LocalState
(FR-006), the folders of the other forms of installation untouched (FR-008), an update that
keeps the data, an uninstall without leftovers (SC-004) and the same result as the executable
(SC-006).
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import winreg
from pathlib import Path

import pytest

from spdf import __version__
from tests.pdf_factory import filler, make_tree, maria

pytestmark = pytest.mark.packaging

ROOT = Path(__file__).resolve().parents[2]
NAME = "SearchPDF.Teste"
LOCAL = Path(os.environ["LOCALAPPDATA"])
ALIAS = LOCAL / "Microsoft" / "WindowsApps" / "spdf.exe"
OTHER_FORMS = (LOCAL / "spdf", Path(os.environ["APPDATA"]) / "spdf")  # executable and uv
OVERRIDES = ("SPDF_CONFIG_DIR", "SPDF_CACHE_DIR", "SPDF_GUI_DIR", "SPDF_EDITION_FILE")


def _developer_mode() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion"
                            r"\AppModelUnlock") as key:
            return winreg.QueryValueEx(key, "AllowDevelopmentWithoutDevLicense")[0] == 1
    except OSError:
        return False


if not _developer_mode():
    pytest.skip("o modo de desenvolvedor do Windows está desligado", allow_module_level=True)


def _powershell(command: str) -> str:
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.strip()


def _package() -> dict | None:
    out = _powershell(f"Get-AppxPackage -Name '{NAME}' | Select-Object PackageFamilyName, "
                      "PackageFullName, Version, InstallLocation | ConvertTo-Json -Compress")
    return json.loads(out) if out else None


def _snapshot(folders) -> dict[str, tuple[int, int]]:
    """Name, size and time of every file of the other forms (read only)."""
    found = {}
    for folder in folders:
        for path in folder.rglob("*") if folder.is_dir() else ():
            if path.is_file():
                stat = path.stat()
                found[str(path)] = (stat.st_size, stat.st_mtime_ns)
    return found


def _build_msix(output: Path, *more: str) -> Path:
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_msix.py"), "--output",
                           str(output), *more], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=900)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]
    return output / "pacote"


def _find_program() -> Path | None:
    for name in (f"spdf-{__version__}-windows-x64", f"spdf-{__version__}-dev-windows-x64"):
        folder = ROOT / "build" / "package" / name
        if (folder / "programa" / "spdf.exe").is_file():
            return folder
    return None


@pytest.fixture(scope="module")
def program():
    """The program of build_exe.py for this version (built once if it is not there)."""
    if _find_program() is None:
        proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_exe.py"), "--output",
                               str(ROOT / "build" / "exe-dist")], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=1800)
        assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]
    return _find_program()


@pytest.fixture(scope="module")
def installed(program, tmp_path_factory):
    """The test package registered from a folder of its own; removed at the end."""
    if _package() is not None:
        pytest.skip(f"{NAME} já está instalado: remova antes (Get-AppxPackage {NAME} | "
                    "Remove-AppxPackage)")
    others = _snapshot(OTHER_FORMS)
    folder = _build_msix(tmp_path_factory.mktemp("msix"))
    _powershell(f"Add-AppxPackage -Register '{folder / 'AppxManifest.xml'}'")
    package = _package()
    state = {"folder": folder, "package": package, "others": others,
             "data": LOCAL / "Packages" / package["PackageFamilyName"]}
    yield state
    if _package() is not None:
        _powershell(f"Get-AppxPackage -Name '{NAME}' | Remove-AppxPackage")


def _store_env(**more: str) -> dict[str, str]:
    """The environment of someone who opens a terminal: none of the test folders."""
    env = {k: v for k, v in os.environ.items() if k not in OVERRIDES}
    return dict(env, PYTHONIOENCODING="utf-8", COLUMNS="200", **more)


def _spdf(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([str(ALIAS), *args], env=env or _store_env(), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


# -- the package -------------------------------------------------------------------------------
def test_the_content(installed):
    folder = installed["folder"]
    for name in ("AppxManifest.xml", "resources.pri", "LICENCAS.txt", "spdf.exe", "spdf-gui.exe"):
        assert (folder / name).is_file(), name
    assert any((folder / "licencas").iterdir())
    images = {p.name for p in (ROOT / "packaging" / "icon" / "msix").glob("*.png")}
    assert {p.name for p in (folder / "Assets").glob("*.png")} == images
    edition = json.loads((folder / "lib" / "spdf" / "shared" / "edition.json").read_text("utf-8"))
    assert edition == {"name": "Microsoft Store", "engines": ["windows"]}
    assert installed["package"]["Version"] == f"{__version__}.0"


def test_the_version_through_the_alias(installed):
    r = _spdf("--version")
    assert r.returncode == 0 and r.stdout.strip() == f"spdf {__version__} (Microsoft Store)"


def test_the_data_stays_in_local_state(installed):
    r = _spdf("config", "set", "ocr.dpi", "400")
    assert r.returncode == 0, r.stdout + r.stderr
    config = installed["data"] / "LocalState" / "spdf" / "config.toml"
    assert config.is_file() and "400" in config.read_text(encoding="utf-8")
    assert str(config) in r.stdout
    assert _snapshot(OTHER_FORMS) == installed["others"]


def test_the_same_result_as_the_executable(installed, program, tmp_path):
    root = tmp_path / "RH"
    make_tree(root, {"a.pdf": ([maria(1), filler(2)], [1]), "sub/b.pdf": ([filler(1), maria(2)], [2])})
    results = {}
    for name, command in (("exe", [str(program / "programa" / "spdf.exe")]), ("store", [str(ALIAS)])):
        out = tmp_path / name
        data = tmp_path / f"dados-{name}"
        env = _store_env(SPDF_CONFIG_DIR=str(data / "c"), SPDF_CACHE_DIR=str(data / "o"),
                         SPDF_GUI_DIR=str(data / "j"))
        proc = subprocess.run([*command, "extract", "-t", "maria jose", "-i", str(root), "-o",
                               str(out), "-w", "1"], env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        [run] = list(out.iterdir())
        with (run / "relatorio.csv").open(encoding="utf-8-sig") as stream:
            rows = [row[:3] for row in csv.reader(stream, delimiter=";")]
        files = sorted(p.relative_to(run).as_posix() for p in run.rglob("*.pdf"))
        results[name] = (rows, files)
    assert results["exe"] == results["store"] and results["exe"][1]


def test_an_update_keeps_the_data(installed, tmp_path):
    major, minor, patch = (int(n) for n in __version__.split("."))
    newer = f"{major}.{minor}.{patch + 1}"
    folder = _build_msix(tmp_path / "nova", "--version", newer)
    _powershell(f"Add-AppxPackage -Register '{folder / 'AppxManifest.xml'}'")
    assert _package()["Version"] == f"{newer}.0"
    config = installed["data"] / "LocalState" / "spdf" / "config.toml"
    assert "400" in config.read_text(encoding="utf-8")
    assert _spdf("config", "get", "ocr.dpi").stdout.strip().endswith("400")


def test_uninstalling_leaves_nothing(installed, tmp_path):
    """The last test of the module: SC-004. What was extracted stays where it is (the policy)."""
    root = tmp_path / "RH"
    make_tree(root, {"a.pdf": ([maria(1), filler(2)], [1])})
    proc = _spdf("extract", "-t", "maria jose", "-i", str(root), "-o", str(tmp_path / "saida"),
                 "-w", "1")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    results = _snapshot([tmp_path / "saida"])
    assert results
    _powershell(f"Get-AppxPackage -Name '{NAME}' | Remove-AppxPackage")
    assert _package() is None
    assert not installed["data"].exists()
    assert not ALIAS.exists()  # no other package offers spdf.exe
    assert _snapshot(OTHER_FORMS) == installed["others"]
    assert _snapshot([tmp_path / "saida"]) == results
