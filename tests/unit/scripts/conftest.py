"""The maintenance scripts live in scripts/ (not a package): load them by path."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


def load_script(name: str):
    path = SCRIPTS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"spdf_scripts_{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def licenses():
    return load_script("licenses")


@pytest.fixture(scope="session")
def audit_deps():
    return load_script("audit_deps")


@pytest.fixture(scope="session")
def update_deps():
    return load_script("update_deps")


@pytest.fixture(scope="session")
def build_msix():
    return load_script("build_msix")
