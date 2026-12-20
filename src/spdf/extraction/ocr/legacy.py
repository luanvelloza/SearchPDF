"""The OCR text kept readable by versions up to 0.11.0 is deleted (014, research R7, ADR 0021).

It is not converted: the person was never asked whether to keep it (FR-014).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from spdf.shared import to_extended

LEGACY_DB_NAME = "ocr-cache.sqlite3"
BUSY_TIMEOUT_S = 2  # another program is writing in it: try again at the next start


def delete_legacy_text(directory: Path) -> int:
    """Delete the old file with its -wal and -shm; return how many pages of text went away.

    While another program has it open, Windows does not delete it: its content is erased now and
    the file goes at a later start. Never raises: what cannot be done now is tried again.
    """
    database = Path(directory) / LEGACY_DB_NAME
    files = [database, Path(f"{database}-wal"), Path(f"{database}-shm")]
    if not any(os.path.lexists(to_extended(f)) for f in files):
        return 0
    pages = _count(database) if os.path.lexists(to_extended(database)) else 0
    for file in files:
        try:
            os.remove(to_extended(file))
        except FileNotFoundError:
            continue
        except OSError:  # open in another program: the database is the first one to refuse
            return pages if file != database or _erase_content(database) else 0
    return pages


def _connect(database: Path) -> sqlite3.Connection:
    return sqlite3.connect(str(database), timeout=BUSY_TIMEOUT_S, isolation_level=None)


def _count(database: Path) -> int:
    try:
        with closing(_connect(database)) as con:
            return con.execute("SELECT COUNT(*) FROM ocr_text").fetchone()[0]
    except sqlite3.Error:  # not a database, or without the table
        return 0


def _erase_content(database: Path) -> bool:
    """Delete the rows, overwriting them, and shrink the files; False if they are in use."""
    try:
        with closing(_connect(database)) as con:
            con.execute("PRAGMA secure_delete=ON")
            con.execute("DELETE FROM ocr_text")
            try:
                con.execute("VACUUM")
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:  # someone is reading: the file goes at a later start
                pass
            return True
    except sqlite3.Error:
        return False


__all__ = ["LEGACY_DB_NAME", "delete_legacy_text"]
