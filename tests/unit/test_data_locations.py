"""The data folders are the same in every form of installation (005, US4, FR-022, ADR 0016).

data-model.md: Lugar dos dados. The executable only differs by its edition file; the folders of
the configuration and of the OCR cache must not depend on it.
"""

from pathlib import Path

import pytest

from spdf.config.store import CONFIG_NAME, config_dir, config_path
from spdf.extraction.ocr.cache import DB_NAME, default_cache_dir
from spdf.shared import current_edition


@pytest.fixture
def profile(tmp_path, monkeypatch):
    """A simulated profile: APPDATA and LOCALAPPDATA set, the test variables removed."""
    roaming = tmp_path / "João Silva" / "AppData" / "Roaming"
    local = tmp_path / "João Silva" / "AppData" / "Local"
    monkeypatch.setenv("APPDATA", str(roaming))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.delenv("SPDF_CONFIG_DIR", raising=False)
    monkeypatch.delenv("SPDF_CACHE_DIR", raising=False)
    return roaming, local


def test_python_install_uses_the_profile_folders(profile):
    roaming, local = profile
    assert current_edition() is None
    assert config_dir() == roaming / "spdf"
    assert config_path() == roaming / "spdf" / CONFIG_NAME
    assert default_cache_dir() == local / "spdf"
    assert DB_NAME == "ocr-cache.sqlite3"


def test_executable_uses_the_same_folders(profile, executable_edition):
    roaming, local = profile
    assert current_edition() is not None
    assert config_dir() == roaming / "spdf"
    assert default_cache_dir() == local / "spdf"


def test_folders_do_not_depend_on_the_program_folder(profile, monkeypatch, tmp_path):
    """Nothing is kept next to the program (it is replaced on update): the current folder and
    the program path play no part."""
    roaming, local = profile
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.executable", str(tmp_path / "Programs" / "spdf" / "spdf.exe"))
    assert config_dir() == roaming / "spdf"
    assert default_cache_dir() == local / "spdf"
    assert not str(config_dir()).startswith(str(Path.cwd() / "Programs"))


def test_the_three_folders_come_from_one_place(profile, monkeypatch, tmp_path):
    """014: config, cache and window ask spdf.shared.places, so the Store app moves them all."""
    from spdf.gui.store import gui_dir
    from spdf.shared import places

    monkeypatch.delenv("SPDF_GUI_DIR", raising=False)
    monkeypatch.setattr(places, "_store_dir", lambda: tmp_path / "LocalState" / "spdf")
    assert config_dir() == default_cache_dir() == tmp_path / "LocalState" / "spdf"
    assert gui_dir() == tmp_path / "LocalState" / "spdf" / "janela"
