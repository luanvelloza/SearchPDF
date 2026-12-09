"""Packaging rules (specs/005-install-packaging, research R2-R4 and R16).

- the Python version is the tested one (>=3.14, no ceiling);
- every direct dependency, of the program and of each extra, has a minimum and a ceiling
  (data-model.md: Faixa testada.mínimo, Faixa testada.teto);
- the development tools are a dependency group, never an extra people can install.
"""

import tomllib
from pathlib import Path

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
