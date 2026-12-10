"""Fitness function (012 R12): the run events depend only on the standard library and the
shared contracts, so any presenter (terminal, tests, the window of 013) can use them."""

import ast
import sys
from pathlib import Path

EVENTS = Path(__file__).resolve().parents[2] / "src" / "spdf" / "shared" / "events.py"
ALLOWED_PROJECT = {"spdf.shared.contracts"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_events_use_only_the_standard_library_and_the_contracts():
    for name in _imports(EVENTS):
        top = name.split(".")[0]
        if top == "__future__" or top in sys.stdlib_module_names:
            continue
        assert name in ALLOWED_PROJECT, f"spdf/shared/events.py não pode importar {name}"
