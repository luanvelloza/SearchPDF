"""Where the data of each form of installation is kept (014, ADR 0020, data-model.md)."""

import json
from pathlib import Path

import pytest

from spdf.shared import current_edition, places

FAMILY = "LuanVelloza.SearchPDF_abc123"


@pytest.fixture
def profile(tmp_path, monkeypatch):
    home = tmp_path / "João da Silva"
    roaming, local = home / "AppData" / "Roaming", home / "AppData" / "Local"
    monkeypatch.setenv("APPDATA", str(roaming))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    for name in ("SPDF_CONFIG_DIR", "SPDF_CACHE_DIR", "SPDF_GUI_DIR"):
        monkeypatch.delenv(name, raising=False)
    return roaming, local


@pytest.fixture
def edition(tmp_path, monkeypatch):
    def use(name: str | None) -> None:
        path = tmp_path / "edition.json"
        if name is not None:
            path.write_text(json.dumps({"name": name, "engines": ["windows"]}), encoding="utf-8")
        monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
        current_edition.cache_clear()

    yield use
    current_edition.cache_clear()


@pytest.fixture
def family(monkeypatch):
    def use(name: str | None) -> None:
        monkeypatch.setattr(places, "package_family", lambda: name)

    return use


def test_store_app_keeps_everything_in_its_own_folder(profile, edition, family):
    roaming, local = profile
    (local / "spdf").mkdir(parents=True)  # data of another form: never used (FR-006)
    (roaming / "spdf").mkdir(parents=True)
    edition(places.STORE_EDITION)
    family(FAMILY)
    own = local / "Packages" / FAMILY / "LocalState" / "spdf"
    assert places.is_store_app()
    assert places.config_dir() == own
    assert places.cache_dir() == own
    assert places.window_dir() == own / "janela"


@pytest.mark.parametrize(("name", "package"), [
    (None, None),                          # uv and development
    ("executável", None),
    (None, "PythonSoftwareFoundation.Python.3.14_x"),  # spdf run by the Python of the Store
    ("executável", FAMILY),
    ("Microsoft Store", None),             # the package folder run outside the package
])
def test_the_other_forms_keep_the_folders_of_today(profile, edition, family, name, package):
    roaming, local = profile
    edition(name)
    family(package)
    assert not places.is_store_app()
    assert places.config_dir() == roaming / "spdf"
    assert places.cache_dir() == local / "spdf"
    assert places.window_dir() == local / "spdf" / "janela"


def test_the_variables_of_the_tests_come_first(profile, edition, family, monkeypatch, tmp_path):
    edition(places.STORE_EDITION)
    family(FAMILY)
    for name in ("CONFIG", "CACHE", "GUI"):
        monkeypatch.setenv(f"SPDF_{name}_DIR", str(tmp_path / name))
    assert places.config_dir() == tmp_path / "CONFIG"
    assert places.cache_dir() == tmp_path / "CACHE"
    assert places.window_dir() == tmp_path / "GUI"


def test_an_invalid_edition_file_does_not_choose_the_store_folder(profile, tmp_path, monkeypatch,
                                                                  family):
    path = tmp_path / "edition.json"
    path.write_text("{", encoding="utf-8")
    monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
    current_edition.cache_clear()
    family(FAMILY)
    assert places.cache_dir() == profile[1] / "spdf"
    current_edition.cache_clear()


def test_without_the_profile_variables(profile, monkeypatch, tmp_path):
    monkeypatch.delenv("APPDATA")
    monkeypatch.delenv("LOCALAPPDATA")
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "user"))
    monkeypatch.setenv("HOME", str(tmp_path / "user"))
    assert places.config_dir() == tmp_path / "user" / "AppData" / "Roaming" / "spdf"
    assert places.cache_dir() == tmp_path / "user" / "AppData" / "Local" / "spdf"


def test_this_process_has_no_package():
    """The tests run outside a package: Windows answers so, and nothing is raised."""
    assert places.package_family() is None


def test_package_family_reads_what_windows_answers(monkeypatch):
    class Kernel32:
        @staticmethod
        def GetCurrentPackageFamilyName(length, buffer):  # noqa: N802 - the name of Windows
            if buffer is None:
                length._obj.value = len(FAMILY) + 1
                return 122
            buffer.value = FAMILY
            return 0

    monkeypatch.setattr(places, "_kernel32", lambda: Kernel32())
    assert places.package_family() == FAMILY


def test_windows_without_packages(monkeypatch):
    monkeypatch.setattr(places, "_kernel32", lambda: object())
    assert places.package_family() is None


def test_paths_are_paths(profile):
    assert all(isinstance(p, Path) for p in (places.config_dir(), places.cache_dir(),
                                             places.window_dir()))
