"""OCR text cache in SQLite (002 research R7; protected since 014, ADR 0021).

- One entry per file path + page + engine; a changed file replaces the entry.
- Validity: file size, modification time (ns), dpi and rotation must match.
- Cap: 1 GiB of file size (db + WAL); least-recently-used entries are evicted.
- Lives in the user profile (not synced, never inside the input).
- Nothing readable: the file has a random secret, protected with the Windows account
  (spdf.shared.protection). With it, each text is encrypted (spdf.shared.cipher), and the path,
  and the size and date of the PDF, become codes (HMAC). Text that does not open counts as
  missing; a secret that does not open starts the cache again. Without protection, ``put``
  raises and nothing is written.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from pathlib import Path

from spdf.shared import (
    CACHE_LIMIT_BYTES,
    CacheStats,
    Cipher,
    ClearResult,
    EngineUsage,
    PdfFile,
    ProtectError,
    places,
    protect,
    to_extended,
    unprotect,
)

DB_NAME = "ocr-texto.sqlite3"  # not the readable ocr-cache.sqlite3 of older versions (014 R6)
LIMIT_BYTES = CACHE_LIMIT_BYTES  # moved to spdf.shared (009); name kept
TARGET_RATIO = 0.90
SCHEMA_VERSION = 1
SECRET_BYTES = 32

_META = "CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value BLOB NOT NULL)"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS ocr_text (
    doc       BLOB    NOT NULL,
    page      INTEGER NOT NULL,
    engine    TEXT    NOT NULL,
    stamp     BLOB    NOT NULL,
    dpi       INTEGER NOT NULL,
    rotate    TEXT    NOT NULL,
    text      BLOB    NOT NULL,
    bytes     INTEGER NOT NULL,
    last_used REAL    NOT NULL,
    PRIMARY KEY (doc, page, engine)
)
"""


def default_cache_dir() -> Path:
    """The folder of the OCR text (spdf.shared.places): local profile, not synced."""
    return places.cache_dir()


class OcrCache:
    BUSY_TIMEOUT_S = 30  # wait for another run holding the file (tests shorten it)

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.path = self.directory / DB_NAME
        self._con: sqlite3.Connection | None = None
        self._secret: bytes | None = None
        self._cipher: Cipher | None = None
        self._meta: dict[str, tuple[bytes, bytes]] = {}
        self._touched: list[tuple[bytes, int, str]] = []

    # -- connection -----------------------------------------------------------------
    def initialize(self) -> None:
        """Create the database, schema and WAL mode once, in the main process.

        Switching to WAL needs an exclusive lock, so it must happen before worker processes
        connect concurrently (WAL is persistent; workers then only connect).
        """
        con = self._db()
        if con.execute("PRAGMA journal_mode").fetchone()[0].lower() != "wal":
            con.execute("PRAGMA journal_mode=WAL")
        con.execute("BEGIN IMMEDIATE")
        with con:
            if con.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                # Another layout: the cache is disposable, recreate it.
                con.execute("DROP TABLE IF EXISTS ocr_text")
                con.execute("DROP TABLE IF EXISTS meta")
                con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            con.execute(_META)
            con.execute(_SCHEMA)
        try:
            self._key()
        except ProtectError:
            pass  # put() raises it again: the run goes on without keeping the text (FR-011)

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
        self._secret = self._cipher = None  # of the file, which may be deleted now
        self._meta.clear()

    def _files(self) -> list[Path]:
        return [p for p in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm"))
                if os.path.exists(to_extended(p))]

    def exists(self) -> bool:
        """Whether the database file is there (nothing is created to find out)."""
        return os.path.exists(to_extended(self.path))

    def file_size(self) -> int:
        """Disk space of the cache (database + WAL)."""
        return sum(os.path.getsize(to_extended(p)) for p in self._files()
                   if not str(p).endswith("-shm"))

    # -- entries ----------------------------------------------------------------------
    def _stored_secret(self) -> bytes | None:
        """The secret in the file; None if there is none or Windows does not open it."""
        row = self._db().execute("SELECT value FROM meta WHERE name='secret'").fetchone()
        try:
            return unprotect(row[0]) if row is not None else None
        except ProtectError:
            return None

    def _key(self) -> bytes:
        """The secret of the codes, made once per file. One that does not open (another account,
        a password reset by an administrator) starts the cache again: its codes are useless."""
        if self._secret is None:
            self._secret = self._stored_secret()
        if self._secret is None:
            con = self._db()
            con.execute("BEGIN IMMEDIATE")
            with con:
                secret = self._stored_secret()  # another process may have just made it
                if secret is None:
                    secret = secrets.token_bytes(SECRET_BYTES)
                    blob = protect(secret)
                    con.execute("DELETE FROM ocr_text")
                    con.execute("INSERT OR REPLACE INTO meta(name, value) VALUES ('secret', ?)",
                                (blob,))
            self._secret = secret
        return self._secret

    def _code(self, kind: str, value: str) -> bytes:
        data = f"{kind}\0{value}".encode("utf-8", "surrogatepass")
        return hmac.new(self._key(), data, hashlib.sha256).digest()

    def _text_cipher(self) -> Cipher:
        if self._cipher is None:
            self._cipher = Cipher(self._code("key", "text"))  # its own key, from the secret
        return self._cipher

    @staticmethod
    def _place(doc: bytes, page: int, engine: str) -> bytes:
        """What a text is tied to: one moved to another row does not open."""
        return doc + f"{page}\0{engine}".encode()

    def _file_meta(self, pdf_file: PdfFile) -> tuple[bytes, bytes]:
        """(doc, stamp): the codes of the path, and of the size and date, of one PDF."""
        path = os.path.normcase(os.path.abspath(str(pdf_file.path)))
        if path not in self._meta:
            st = os.stat(to_extended(pdf_file.path))
            self._meta[path] = (self._code("doc", path),
                                self._code("stamp", f"{st.st_size}\0{st.st_mtime_ns}"))
        return self._meta[path]

    def forget_file_meta(self) -> None:
        self._meta.clear()

    def get(self, pdf_file: PdfFile, page: int, engine: str, dpi: int,
            rotate: str = "auto") -> str | None:
        doc, stamp = self._file_meta(pdf_file)
        row = self._db().execute(
            "SELECT text FROM ocr_text WHERE doc=? AND page=? AND engine=? "
            "AND stamp=? AND dpi=? AND rotate=?",
            (doc, page, engine, stamp, dpi, rotate),
        ).fetchone()
        if row is None:
            return None
        try:
            text = self._text_cipher().open(row[0], self._place(doc, page, engine)).decode("utf-8")
        except (ProtectError, UnicodeDecodeError):  # counts as missing: the page is read again
            self._db().execute("DELETE FROM ocr_text WHERE doc=? AND page=? AND engine=? "
                               "AND text=?", (doc, page, engine, row[0]))
            return None
        self._touched.append((doc, page, engine))
        return text

    def put(self, pdf_file: PdfFile, page: int, engine: str, dpi: int, text: str,
            rotate: str = "auto") -> None:
        """Insert or replace; committed immediately (survives Ctrl+C). ``bytes`` is the size
        of the encrypted text. Raises ProtectError, and then nothing is written."""
        doc, stamp = self._file_meta(pdf_file)
        blob = self._text_cipher().seal(text.encode("utf-8"), self._place(doc, page, engine))
        self._db().execute(
            "INSERT OR REPLACE INTO ocr_text(doc, page, engine, stamp, dpi, rotate, text, "
            "bytes, last_used) VALUES (?,?,?,?,?,?,?,?,?)",
            (doc, page, engine, stamp, dpi, rotate, blob, len(blob), time.time()),
        )

    def stored_pages(self, pdf_file: PdfFile, engine: str, dpi: int,
                     rotate: str = "auto") -> set[int]:
        """Pages of one PDF whose text is kept and valid (same rule as ``get``), without
        touching last_used: the fill survey only looks (011 research R2)."""
        doc, stamp = self._file_meta(pdf_file)
        rows = self._db().execute(
            "SELECT page FROM ocr_text WHERE doc=? AND engine=? AND stamp=? "
            "AND dpi=? AND rotate=?",
            (doc, engine, stamp, dpi, rotate),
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
                    "UPDATE ocr_text SET last_used=? WHERE doc=? AND page=? AND engine=?",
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
