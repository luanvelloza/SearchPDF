"""OCR text cache in SQLite (research R7; data-model.md OcrCacheEntry, CacheStats).

- One entry per file path + page + engine; a changed file replaces the entry.
- Validity: file size, modification time (ns) and dpi must match.
- Cap: 1 GiB of file size (db + WAL); least-recently-used entries are evicted.
- Lives in the user profile (not synced, never inside the input); not encrypted.
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

from spdf.shared import (
    CACHE_LIMIT_BYTES,
    CacheStats,
    ClearResult,
    EngineUsage,
    PdfFile,
    to_extended,
)

DB_NAME = "ocr-cache.sqlite3"
LIMIT_BYTES = CACHE_LIMIT_BYTES  # moved to spdf.shared (009); name kept
TARGET_RATIO = 0.90
SCHEMA_VERSION = 2  # 2: added the "rotate" validity column (research R15)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ocr_text (
    path      TEXT    NOT NULL,
    page      INTEGER NOT NULL,
    engine    TEXT    NOT NULL,
    size      INTEGER NOT NULL,
    mtime_ns  INTEGER NOT NULL,
    dpi       INTEGER NOT NULL,
    rotate    TEXT    NOT NULL,
    text      TEXT    NOT NULL,
    bytes     INTEGER NOT NULL,
    last_used REAL    NOT NULL,
    PRIMARY KEY (path, page, engine)
)
"""


def default_cache_dir() -> Path:
    """SPDF_CACHE_DIR, or %LOCALAPPDATA%\\spdf (local profile, not synced)."""
    override = os.environ.get("SPDF_CACHE_DIR")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return Path(local) / "spdf"


class OcrCache:
    BUSY_TIMEOUT_S = 30  # wait for another run holding the file (tests shorten it)

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.path = self.directory / DB_NAME
        self._con: sqlite3.Connection | None = None
        self._meta: dict[str, tuple[int, int]] = {}
        self._touched: list[tuple[str, int, str]] = []

    # -- connection -----------------------------------------------------------------
    def initialize(self) -> None:
        """Create the database, schema and WAL mode once, in the main process.

        Switching to WAL needs an exclusive lock, so it must happen before worker processes
        connect concurrently (WAL is persistent; workers then only connect).
        """
        con = self._db()
        if con.execute("PRAGMA journal_mode").fetchone()[0].lower() != "wal":
            con.execute("PRAGMA journal_mode=WAL")
        if con.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            # Older layout (e.g. a 0.3.0 pre-release cache): the cache is disposable, recreate it.
            con.execute("DROP TABLE IF EXISTS ocr_text")
            con.execute(_SCHEMA)
            con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        con.execute(_SCHEMA)

    def _db(self) -> sqlite3.Connection:
        if self._con is None:
            os.makedirs(to_extended(self.directory), exist_ok=True)
            con = sqlite3.connect(str(self.path), timeout=self.BUSY_TIMEOUT_S,
                                  isolation_level=None)
            con.execute(f"PRAGMA busy_timeout={int(self.BUSY_TIMEOUT_S * 1000)}")
            con.execute("PRAGMA synchronous=NORMAL")
            self._con = con
            if con.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                self.initialize()
        return self._con

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None

    def _files(self) -> list[Path]:
        return [p for p in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm"))
                if os.path.exists(to_extended(p))]

    def file_size(self) -> int:
        """Disk space of the cache (database + WAL)."""
        return sum(os.path.getsize(to_extended(p)) for p in self._files()
                   if not str(p).endswith("-shm"))

    # -- entries ----------------------------------------------------------------------
    @staticmethod
    def _key_path(pdf_file: PdfFile) -> str:
        return os.path.normcase(os.path.abspath(str(pdf_file.path)))

    def _file_meta(self, pdf_file: PdfFile) -> tuple[str, int, int]:
        key = self._key_path(pdf_file)
        if key not in self._meta:
            st = os.stat(to_extended(pdf_file.path))
            self._meta[key] = (st.st_size, st.st_mtime_ns)
        size, mtime_ns = self._meta[key]
        return key, size, mtime_ns

    def forget_file_meta(self) -> None:
        self._meta.clear()

    def get(self, pdf_file: PdfFile, page: int, engine: str, dpi: int,
            rotate: str = "auto") -> str | None:
        key, size, mtime_ns = self._file_meta(pdf_file)
        row = self._db().execute(
            "SELECT text FROM ocr_text WHERE path=? AND page=? AND engine=? "
            "AND size=? AND mtime_ns=? AND dpi=? AND rotate=?",
            (key, page, engine, size, mtime_ns, dpi, rotate),
        ).fetchone()
        if row is None:
            return None
        self._touched.append((key, page, engine))
        return row[0]

    def put(self, pdf_file: PdfFile, page: int, engine: str, dpi: int, text: str,
            rotate: str = "auto") -> None:
        """Insert or replace; committed immediately (survives Ctrl+C)."""
        key, size, mtime_ns = self._file_meta(pdf_file)
        self._db().execute(
            "INSERT OR REPLACE INTO ocr_text(path, page, engine, size, mtime_ns, dpi, rotate, text, "
            "bytes, last_used) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (key, page, engine, size, mtime_ns, dpi, rotate, text, len(text.encode("utf-8")),
             time.time()),
        )

    def stored_pages(self, pdf_file: PdfFile, engine: str, dpi: int,
                     rotate: str = "auto") -> set[int]:
        """Pages of one PDF whose text is kept and valid (same rule as ``get``), without
        touching last_used: the fill survey only looks (011 research R2)."""
        key, size, mtime_ns = self._file_meta(pdf_file)
        rows = self._db().execute(
            "SELECT page FROM ocr_text WHERE path=? AND engine=? AND size=? AND mtime_ns=? "
            "AND dpi=? AND rotate=?",
            (key, engine, size, mtime_ns, dpi, rotate),
        ).fetchall()
        return {row[0] for row in rows}

    def _scalar(self, sql: str, args: tuple = ()) -> tuple:
        """One row of an aggregate query; zeros when there is no cache file (nothing created)."""
        if not self._files():
            return (0, 0)
        return self._db().execute(sql, args).fetchone()

    def average_page_bytes(self, engine: str) -> tuple[int, int]:
        """(average text bytes per page, pages) of one engine (fill volume, 011 research R4)."""
        average, count = self._scalar(
            "SELECT COALESCE(AVG(bytes),0), COUNT(*) FROM ocr_text WHERE engine=?", (engine,))
        return round(average), count

    def text_bytes(self) -> int:
        """Sum of every text kept (file factor of the estimate and of the per-engine usage)."""
        return self._scalar("SELECT COALESCE(SUM(bytes),0), 0 FROM ocr_text")[0]

    def count_since(self, timestamp: float) -> int:
        """Rows used or written since ``timestamp``: counted before and after the eviction at
        the end of a fill, they give the pages of that fill that left (011 research R5)."""
        return self._scalar("SELECT COUNT(*), 0 FROM ocr_text WHERE last_used>=?",
                            (timestamp,))[0]

    def flush_touches(self) -> None:
        """Update last_used of the entries read since the last flush (one transaction)."""
        if self._touched and self._con is not None:
            now = time.time()
            with self._con:
                self._con.execute("BEGIN")
                self._con.executemany(
                    "UPDATE ocr_text SET last_used=? WHERE path=? AND page=? AND engine=?",
                    [(now, *t) for t in self._touched],
                )
        self._touched.clear()
        self._meta.clear()

    # -- limits and administration ------------------------------------------------
    def _compact(self) -> bool:
        """Rewrite the file without free pages and empty the WAL. False when another
        connection (another spdf run) kept it from finishing (011 research R10)."""
        con = self._db()
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            con.execute("VACUUM")
            busy = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
        except sqlite3.OperationalError:
            return False
        return not busy

    def enforce_limit(self, limit_bytes: int = LIMIT_BYTES) -> int:
        """Evict least-recently-used entries until the file is <= 90% of the cap."""
        if not self._files() or self.file_size() <= limit_bytes:
            return 0
        target = int(limit_bytes * TARGET_RATIO)
        con = self._db()
        removed = 0
        while self.file_size() > target:
            total, count = con.execute("SELECT COALESCE(SUM(bytes),0), COUNT(*) FROM ocr_text").fetchone()
            if count == 0:
                break
            excess = self.file_size() - target
            share = excess / max(self.file_size(), 1)
            batch = max(1, int(count * share) + 1)
            con.execute(
                "DELETE FROM ocr_text WHERE rowid IN (SELECT rowid FROM ocr_text ORDER BY last_used "
                "LIMIT ?)", (batch,),
            )
            removed += min(batch, count)
            self._compact()
        return removed

    def stats(self, limit_bytes: int = LIMIT_BYTES) -> CacheStats:
        """Usage of the cache; limit_bytes is the cap in effect (ocr.cache_max, 009). One
        EngineUsage per engine with text, by name; its space is its share of the text times
        the file size (011 research R9)."""
        rows: list[tuple[str, int, int]] = []
        if self._files():
            try:
                rows = self._db().execute(
                    "SELECT engine, COUNT(*), COALESCE(SUM(bytes),0) FROM ocr_text "
                    "GROUP BY engine ORDER BY engine").fetchall()
            except sqlite3.Error:
                rows = []
        size = self.file_size()
        total_text = sum(r[2] for r in rows)
        factor = size / total_text if total_text else 0
        engines = tuple(EngineUsage(engine, pages, text, round(text * factor))
                        for engine, pages, text in rows)
        return CacheStats(path=self.path, size_bytes=size, pages=sum(r[1] for r in rows),
                          limit_bytes=limit_bytes, engines=engines)

    def _count(self, engine: str | None = None) -> int:
        if engine is None:
            return self._scalar("SELECT COUNT(*), 0 FROM ocr_text")[0]
        return self._scalar("SELECT COUNT(*), 0 FROM ocr_text WHERE engine=?", (engine,))[0]

    def _delete_rows(self, engine: str | None, pages: int, before: int) -> ClearResult:
        """Delete inside the file (another run may have it open), then compact. Raises
        sqlite3.Error if not even the rows can be deleted."""
        con = self._db()
        if engine is None:
            con.execute("DELETE FROM ocr_text")
        else:
            con.execute("DELETE FROM ocr_text WHERE engine=?", (engine,))
        compacted = self._compact()
        return ClearResult(engine, pages, max(0, before - self.file_size()), compacted)

    def clear_engine(self, engine: str) -> ClearResult:
        """Delete the text of one engine and compact the file (`spdf ocr clear --ocr-engine`,
        011 research R10). Without text of that engine, compacts only if there is free space."""
        if not self._files():
            return ClearResult(engine, 0, 0, True)
        before = self.file_size()
        pages = self._count(engine)
        if pages:
            return self._delete_rows(engine, pages, before)
        compacted = True
        if self._db().execute("PRAGMA freelist_count").fetchone()[0] > 0:
            compacted = self._compact()
        return ClearResult(engine, 0, max(0, before - self.file_size()), compacted)

    def clear(self) -> ClearResult:
        """Delete all the text (`spdf ocr clear`): the files, or, when another run has them
        open (Windows cannot delete an open file), the rows inside, then compact (R11)."""
        if not self._files():
            return ClearResult(None, 0, 0, True)
        pages = self._count()
        freed = self.file_size()  # measured before closing: closing merges the WAL into the db
        self.close()
        try:
            for p in self._files():
                os.remove(to_extended(p))
        except PermissionError:
            return self._delete_rows(None, pages, freed)
        return ClearResult(None, pages, freed, True)
