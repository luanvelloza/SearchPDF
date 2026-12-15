"""Packaging rules (specs/005-install-packaging, research R2-R4 and R16).

- the Python version is the tested one (>=3.14, no ceiling);
- every direct dependency, of the program and of each extra, has a minimum and a ceiling
  (data-model.md: Faixa testada.mínimo, Faixa testada.teto);
- the development tools are a dependency group, never an extra people can install.
"""

import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
PROJECT = PYPROJECT["project"]


def _direct_requirements() -> list[Requirement]:
    """Requirements of [project] and of every extra, without spdf's own extras (spdf[ocr])."""
    lines = list(PROJECT["dependencies"])
    for extra in PROJECT.get("optional-dependencies", {}).values():
        lines.extend(extra)
    requirements = [Requirement(line) for line in lines]
    return [r for r in requirements if r.name != PROJECT["name"]]


def test_requires_python_is_the_tested_version():
    assert PROJECT["requires-python"] == ">=3.14"


def test_every_direct_dependency_has_a_minimum_and_a_ceiling():
    offenders = []
    for req in _direct_requirements():
        operators = {spec.operator for spec in req.specifier}
        if ">=" not in operators or "<" not in operators:
            offenders.append(f"{req.name}: '{req.specifier}' (precisa de >=mínimo e <teto)")
    assert not offenders, "\n".join(offenders)


def test_dev_is_a_dependency_group_not_an_extra():
    assert "dev" not in PROJECT.get("optional-dependencies", {})
    assert "dev" in PYPROJECT["dependency-groups"]


# -- dependency registry (US2; data-model.md: Registro de versões, Quarentena.exclude-newer) --
LOCK_PATH = ROOT / "uv.lock"


def _normalize(name: str) -> str:
    import re

    return re.sub(r"[-_.]+", "-", name).lower()


def _lock_packages() -> list[dict]:
    return tomllib.loads(LOCK_PATH.read_text(encoding="utf-8"))["package"]


def test_the_registry_exists():
    assert LOCK_PATH.is_file(), "uv.lock não existe: rode `uv lock`"


def test_every_external_package_has_a_sha256_hash():
    offenders = []
    for package in _lock_packages():
        if "registry" not in package.get("source", {}):
            continue  # spdf itself (editable/virtual)
        files = [package.get("sdist", {}), *package.get("wheels", [])]
        if not any(f.get("hash", "").startswith("sha256:") for f in files):
            offenders.append(f"{package['name']} {package.get('version')}")
    assert not offenders, "pacotes sem hash sha256 no uv.lock:\n" + "\n".join(offenders)


def test_every_direct_dependency_is_in_the_registry():
    locked = {_normalize(p["name"]) for p in _lock_packages()}
    missing = sorted({_normalize(r.name) for r in _direct_requirements()} - locked)
    assert not missing, f"dependências diretas fora do uv.lock: {missing}"


def test_quarantine_is_an_absolute_date():
    from datetime import datetime

    value = PYPROJECT["tool"]["uv"]["exclude-newer"]
    assert isinstance(value, str)
    datetime.fromisoformat(value.replace("Z", "+00:00"))  # raises on "7 days" and the like


# -- the executables start their worker processes through main() (US3, research R10; 013 R14) ---
@pytest.mark.parametrize("client", ["cli", "gui"])
def test_freeze_support_is_the_first_statement_of_main(client):
    import ast

    tree = ast.parse((ROOT / "src" / "spdf" / client / "__init__.py").read_text(encoding="utf-8"))
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    body = [n for n in main.body
            if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]  # docstring
    first = body[0]
    assert isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
    assert ast.unparse(first.value.func) == "multiprocessing.freeze_support"
