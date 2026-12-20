"""The readable text kept by versions up to 0.11.0 is deleted (014, research R7, FR-012)."""

import os
import sqlite3
from pathlib import Path

import pytest

from spdf.extraction.ocr import legacy
from spdf.extraction.ocr.cache import DB_NAME

OLD = "ocr-cache.sqlite3"
SCHEMA = ("CREATE TABLE ocr_text (path TEXT, page INTEGER, engine TEXT, size INTEGER, "
          "mtime_ns INTEGER, dpi INTEGER, rotate TEXT, text TEXT, bytes INTEGER, last_used REAL, "
          "PRIMARY KEY (path, page, engine))")


def make_old_cache(folder: Path, pages: int, *, keep_open: bool = False):
    folder.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(folder / OLD, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(SCHEMA)
    con.executemany("INSERT INTO ocr_text VALUES ('c:\\rh\\folha.pdf',?,'windows',1,1,300,'auto',"
                    "?,1,1)", [(p, "MARIA DA SILVA " * 50) for p in range(pages)])
    con.execute("PRAGMA user_version=2")
    if keep_open:
        return con
    con.close()
    return None


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.name.startswith(OLD))


def readable(folder: Path) -> bool:
    return any(b"MARIA" in p.read_bytes() or b"folha.pdf" in p.read_bytes()
               for p in folder.iterdir())


@pytest.fixture(autouse=True)
def short_wait(monkeypatch):
    monkeypatch.setattr(legacy, "BUSY_TIMEOUT_S", 0.2)


def test_pages_are_deleted_and_counted_once(tmp_path):
    make_old_cache(tmp_path, 12)
    assert legacy.delete_legacy_text(tmp_path) == 12
    assert leftovers(tmp_path) == []
    assert legacy.delete_legacy_text(tmp_path) == 0


def test_an_empty_old_cache_goes_in_silence(tmp_path):
    make_old_cache(tmp_path, 0)
    assert legacy.delete_legacy_text(tmp_path) == 0
    assert leftovers(tmp_path) == []


def test_without_an_old_cache_nothing_is_created(tmp_path):
    assert legacy.delete_legacy_text(tmp_path / "nada") == 0
    assert not (tmp_path / "nada").exists()


def test_a_file_with_a_defect_is_deleted_too(tmp_path):
    (tmp_path / OLD).write_bytes(b"MARIA, isto nao e um banco")
    (tmp_path / f"{OLD}-wal").write_bytes(b"MARIA")
    assert legacy.delete_legacy_text(tmp_path) == 0
    assert leftovers(tmp_path) == []


def test_text_still_in_the_wal_goes_away(tmp_path):
    """A run that was killed leaves the text in the -wal, with no database open."""
    con = make_old_cache(tmp_path / "a", 5, keep_open=True)
    copy = tmp_path / "b"
    copy.mkdir()
    for name in leftovers(tmp_path / "a"):
        (copy / name).write_bytes((tmp_path / "a" / name).read_bytes())
    con.close()
    assert b"MARIA" in (copy / f"{OLD}-wal").read_bytes()
    assert legacy.delete_legacy_text(copy) == 5
    assert leftovers(copy) == []


def test_open_in_another_program_the_content_goes_and_the_file_later(tmp_path):
    other = make_old_cache(tmp_path, 30, keep_open=True)
    try:
        assert legacy.delete_legacy_text(tmp_path) == 30
        assert (tmp_path / OLD).exists() and not readable(tmp_path)
    finally:
        other.close()
    assert legacy.delete_legacy_text(tmp_path) == 0             # warned once only
    assert leftovers(tmp_path) == []


def test_busy_in_another_program_is_tried_again_later(tmp_path):
    other = make_old_cache(tmp_path, 30, keep_open=True)
    other.execute("BEGIN IMMEDIATE")                            # writing right now
    try:
        assert legacy.delete_legacy_text(tmp_path) == 0         # no error, no notice
        assert (tmp_path / OLD).exists()
    finally:
        other.execute("ROLLBACK")
        other.close()
    assert legacy.delete_legacy_text(tmp_path) == 30
    assert leftovers(tmp_path) == []


def test_the_new_file_is_never_touched(tmp_path):
    make_old_cache(tmp_path, 1)
    (tmp_path / DB_NAME).write_bytes(b"novo")
    legacy.delete_legacy_text(tmp_path)
    assert (tmp_path / DB_NAME).read_bytes() == b"novo"


def test_a_folder_that_cannot_be_read_is_not_an_error(tmp_path):
    blocker = tmp_path / "arquivo"
    blocker.write_text("x", encoding="utf-8")
    assert legacy.delete_legacy_text(blocker / "spdf") == 0
    assert os.path.exists(blocker)
