"""Fitness function: dependency rules of docs/ARQUITETURA.md §4 (constitution, principle VI)."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_import_contracts_are_kept():
    exe = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert exe, "lint-imports not found in the active environment"
    proc = subprocess.run([exe], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_window_contracts_are_declared():
    """The 013 rules (research R18) cannot be dropped from pyproject.toml without notice."""
    import tomllib

    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "tool"]["importlinter"]["contracts"]
    layers = next(c for c in contracts if c["type"] == "layers")
    assert layers["layers"][0] == "spdf.cli | spdf.gui"   # independent clients, on top
    forbidden = {tuple(c["source_modules"]): set(c["forbidden_modules"])
                 for c in contracts if c["type"] == "forbidden"}
    assert {"spdf.config", "spdf.report", "rich"} <= forbidden[("spdf.gui",)]
    libraries = next(f for s, f in forbidden.items() if "spdf.cli" in s and "spdf.search" in s
                     and "webview" in f)
    assert libraries == {"webview", "PIL", "clr"}
