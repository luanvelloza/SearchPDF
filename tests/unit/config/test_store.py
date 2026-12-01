"""config.toml location, tolerant reading, atomic writing and backups (specs/009-config)."""

import os
import time
from pathlib import Path

import pytest

from spdf.config import store
from spdf.config.store import WarningKind, config_dir, load_config

MB = 1024 ** 2


def kinds(cfg):
    return [w.kind for w in cfg.warnings]


# -- location (research R1) -------------------------------------------------------------
def test_config_dir_order(monkeypatch, tmp_path, isolated_config):
    assert config_dir() == isolated_config
    monkeypatch.delenv("SPDF_CONFIG_DIR")
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert config_dir() == tmp_path / "Roaming" / "spdf"
    monkeypatch.delenv("APPDATA")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "user"))
    assert config_dir() == tmp_path / "user" / "AppData" / "Roaming" / "spdf"


def _no_location(monkeypatch):
    monkeypatch.delenv("SPDF_CONFIG_DIR")
    monkeypatch.delenv("APPDATA", raising=False)

    def fail(cls):
        raise RuntimeError("no home")

    monkeypatch.setattr(Path, "home", classmethod(fail))


def test_no_location_gives_defaults_and_warning(monkeypatch):
    _no_location(monkeypatch)
    cfg = load_config()
    assert cfg.path is None and not cfg.exists and cfg.values == {}
    assert kinds(cfg) == [WarningKind.NO_LOCATION]
    with pytest.raises(OSError):
        store.save({"ocr.dpi": 400})


# -- reading ----------------------------------------------------------------------------
def test_missing_and_empty_files(write_config):
    cfg = load_config()
    assert not cfg.exists and cfg.readable and cfg.values == {} and cfg.warnings == ()
    write_config("")
    cfg = load_config()
    assert cfg.exists and cfg.readable and cfg.values == {} and cfg.warnings == ()


def test_valid_file(write_config):
    write_config('[ocr]\nenabled = true\nengine = "rapidocr"\ncache_max = "500MB"\nrotate = "cw"\n')
    cfg = load_config()
    assert cfg.values == {"ocr.enabled": True, "ocr.engine": "rapidocr",
                          "ocr.cache_max": 500 * MB, "ocr.rotate": "cw"}
    assert cfg.warnings == ()


@pytest.mark.parametrize("content", [b"[ocr\nengine = 'x'", b"\xff\xfe[ocr]"])
def test_unreadable_file(isolated_config, content):
    (isolated_config / "config.toml").write_bytes(content)
    cfg = load_config()
    assert cfg.exists and not cfg.readable and cfg.values == {}
    assert kinds(cfg) == [WarningKind.UNREADABLE]
    assert str(cfg.path) in cfg.warnings[0].message
    assert cfg.warnings[0].message.startswith("Configuração ignorada:")


def test_unreadable_when_path_is_a_folder(isolated_config):
    (isolated_config / "config.toml").mkdir()
    cfg = load_config()
    assert not cfg.readable and kinds(cfg) == [WarningKind.UNREADABLE]


def test_unknown_and_invalid_entries_keep_the_valid_ones(write_config):
    write_config('cor = "azul"\n[ocr]\ndpi = 5000\nengine = "rapidocr"\nsub = 1\n'
                 'rotate = "' + "x" * 60 + '"\n[outra]\na = 1\n')
    cfg = load_config()
    assert cfg.readable and cfg.values == {"ocr.engine": "rapidocr"}
    by_key = {w.key: w for w in cfg.warnings}
    assert by_key["cor"].kind is WarningKind.UNKNOWN_KEY
    assert by_key["ocr.sub"].kind is WarningKind.UNKNOWN_KEY
    assert by_key["outra"].kind is WarningKind.UNKNOWN_KEY
    assert by_key["ocr.dpi"].kind is WarningKind.INVALID_VALUE
    assert by_key["ocr.dpi"].message == (
        "Configuração: valor inválido para ocr.dpi (5000): aceito inteiro de 72 a 600. Usando 300.")
    assert len(by_key["ocr.rotate"].raw) == 40  # truncated
    assert "chave desconhecida 'ocr.sub' ignorada" in by_key["ocr.sub"].message


def test_known_section_that_is_not_a_table(write_config):
    write_config("ocr = 5\n")
    cfg = load_config()
    assert cfg.values == {} and kinds(cfg) == [WarningKind.INVALID_VALUE]
    assert cfg.warnings[0].message == "Configuração: 'ocr' deveria ser uma seção [ocr]."


# -- writing (FR-004, FR-005, SC-008) ----------------------------------------------------
def test_save_keeps_only_non_defaults_and_deletes_when_empty(isolated_config):
    path = store.save({"ocr.dpi": 300, "ocr.engine": "rapidocr", "ocr.enabled": True})
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Gerado pelo spdf")
    assert load_config().values == {"ocr.engine": "rapidocr", "ocr.enabled": True}
    assert "dpi" not in text
    store.save({"ocr.dpi": 300})
    assert not path.exists()


def test_save_creates_the_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("SPDF_CONFIG_DIR", str(tmp_path / "nova" / "pasta"))
    path = store.save({"ocr.dpi": 400})
    assert path == tmp_path / "nova" / "pasta" / "config.toml" and path.exists()


def test_atomic_write_keeps_previous_file(monkeypatch, isolated_config):
    path = store.save({"ocr.dpi": 400})
    before = path.read_bytes()

    def boom(src, dst):
        raise OSError("disco cheio")

    monkeypatch.setattr(store.os, "replace", boom)
    with pytest.raises(OSError):
        store.save({"ocr.dpi": 500})
    assert path.read_bytes() == before
    assert [p.name for p in isolated_config.iterdir()] == ["config.toml"]  # no .tmp left


# -- backups (research R3, constitution II) ---------------------------------------------
def test_backups_are_numbered_listed_and_deleted(isolated_config, write_config):
    write_config("[ocr")
    first = store.backup_unreadable()
    write_config("[ocr")
    second = store.backup_unreadable()
    assert (first.name, second.name) == ("config.toml.bak", "config.toml.2.bak")
    write_config("[ocr")
    store.backup_unreadable()
    cfg = load_config()
    assert [p.name for p in cfg.backups] == ["config.toml.bak", "config.toml.2.bak", "config.toml.3.bak"]
    assert store.delete_backups() == 3
    assert list(isolated_config.iterdir()) == []


def test_delete_removes_the_file(write_config):
    path = write_config("[ocr]\ndpi = 400\n")
    assert store.delete() is True and not path.exists()
    assert store.delete() is False


# -- performance (SC-006) ---------------------------------------------------------------
def test_load_is_fast(write_config):
    write_config('[ocr]\nenabled = true\nengine = "rapidocr"\ndpi = 400\nrotate = "cw"\n'
                 'min_chars = 30\ncache_max = "2GB"\n')
    start = time.perf_counter()
    for _ in range(10):
        load_config()
    assert (time.perf_counter() - start) / 10 < 0.05
    assert os.environ["SPDF_CONFIG_DIR"]
