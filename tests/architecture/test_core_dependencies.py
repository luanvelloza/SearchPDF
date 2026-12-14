"""Fitness function: a plain `pip install spdf` (no extras) must work (FR-007 of 002).

Every module-level import in src/ must be the standard library, spdf itself or a declared
core dependency. Optional engines (rapidocr, winrt) may only be imported inside functions.
Regression: 0.2.0 imported `click` directly, which is not installed (Typer vendors it).
The window (spdf.gui, extra gui, 013) may import its own extra at module level: nothing
outside spdf.gui imports it (import-linter contracts).
"""

import ast
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "spdf"
CORE_DEPENDENCIES = {"pypdfium2", "typer", "rich", "rapidfuzz"}  # [project] dependencies in pyproject.toml
GUI_EXTRA = {"webview", "PIL"}  # extra gui, only inside spdf/gui


def _module_level_imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:  # top level only; imports inside functions are lazy by design
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0], node.lineno
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0], node.lineno


def test_module_level_imports_are_stdlib_spdf_or_core_dependencies():
    allowed = set(sys.stdlib_module_names) | {"spdf", "__future__"} | CORE_DEPENDENCIES
    offenders = [
        f"{path.relative_to(SRC.parent)}:{line} imports {name}"
        for path in SRC.rglob("*.py")
        for name, line in _module_level_imports(path)
        if name not in allowed and not (name in GUI_EXTRA and "gui" in path.relative_to(SRC).parts)
    ]
    assert not offenders, "\n".join(offenders)
