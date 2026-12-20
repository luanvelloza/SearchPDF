"""OCR text cache (data-model.md: OcrCacheEntry, CacheStats; research R7; protected: 014, ADR 0021)."""

import os
import sqlite3
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePath

import pytest

from spdf.extraction.ocr.cache import DB_NAME, OcrCache, default_cache_dir
from spdf.extraction.ocr import cache as cache_module
from spdf.shared import ClearResult, PdfFile, ProtectError
from tests.pdf_factory import filler, make_text_pdf


def _pdf(path: Path) -> PdfFile:
    if not path.exists():
        make_text_pdf(path, [filler(1)])
    return PdfFile(path, PurePath(path.name), path.stat().st_size)


def test_location_follows_env(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SPDF_CACHE_DIR", str(tmp_path / "c"))
    assert default_cache_dir() == tmp_path / "c"
    monkeypatch.delenv("SPDF_CACHE_DIR")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    assert default_cache_dir() == tmp_path / "local" / "spdf"


def test_get_put_and_validity(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    assert cache.get(pdf, 1, "windows", 300) is None
    cache.put(pdf, 1, "windows", 300, "MARIA")
    assert cache.get(pdf, 1, "windows", 300) == "MARIA"
    assert cache.get(pdf, 1, "windows", 200) is None        # other dpi
    assert cache.get(pdf, 1, "rapidocr", 300) is None       # engines never mix
    assert cache.get(pdf, 2, "windows", 300) is None


def test_changed_file_is_invalid_and_replaced_not_accumulated(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    path = tmp_path / "a.pdf"
    pdf = _pdf(path)
    cache.put(pdf, 1, "windows", 300, "velho")
    time.sleep(0.01)
    make_text_pdf(path, [filler(1), filler(2)])               # size and mtime change
    pdf2 = PdfFile(path, PurePath(path.name), path.stat().st_size)
    cache.forget_file_meta()
    assert cache.get(pdf2, 1, "windows", 300) is None
    cache.put(pdf2, 1, "windows", 300, "novo")
    assert cache.get(pdf2, 1, "windows", 300) == "novo"
    assert cache.stats().pages == 1


def test_path_case_is_the_same_key(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "x")
    upper = PdfFile(Path(str(pdf.path).upper()), pdf.relative_path, pdf.size)
    assert cache.get(upper, 1, "windows", 300) == "x"


def test_lru_eviction_keeps_file_under_limit(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    for page in range(1, 301):
        cache.put(pdf, page, "windows", 300, f"pagina {page} " + "x" * 2000)
    cache.get(pdf, 300, "windows", 300)                      # recently used
    cache.flush_touches()
    big = cache.file_size()
    limit = big // 3
    removed = cache.enforce_limit(limit)
    assert removed > 0
    assert cache.file_size() <= 0.9 * limit
    assert cache.get(pdf, 300, "windows", 300) is not None    # most recent survives
    assert cache.get(pdf, 1, "windows", 300) is None          # oldest went first


def test_clear_and_stats(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "x" * 1000)
    stats = cache.stats()
    assert stats.pages == 1 and stats.size_bytes > 0 and stats.limit_bytes == 1 << 30
    result = cache.clear()
    assert result.freed_bytes >= stats.size_bytes > 0
    assert (result.engine, result.pages, result.compacted) == (None, 1, True)
    assert not any((tmp_path / "c").glob(DB_NAME + "*"))
    assert OcrCache(tmp_path / "c").clear() == ClearResult(None, 0, 0, True)


def _writer(args):
    directory, path, worker = args
    cache = OcrCache(Path(directory))
    pdf = PdfFile(Path(path), PurePath("a.pdf"), os.path.getsize(path))
    for page in range(50):
        cache.put(pdf, page + 1, f"motor{worker}", 300, "t" * 500)
    cache.close()
    return worker


def test_concurrent_writers(tmp_path: Path):
    """Regression: many processes on a fresh cache once failed with 'database is locked'."""
    pdf = _pdf(tmp_path / "a.pdf")
    initializer = OcrCache(tmp_path / "c")
    initializer.initialize()  # as the pipeline does before starting workers
    initializer.close()
    workers = 8
    with ProcessPoolExecutor(workers) as pool:
        list(pool.map(_writer, [(str(tmp_path / "c"), str(pdf.path), w) for w in range(workers)]))
    assert OcrCache(tmp_path / "c").stats().pages == 50 * workers


def test_cache_failure_never_fails_the_file(tmp_path: Path):
    from spdf.extraction import iter_page_texts
    from spdf.extraction.ocr.context import OcrContext, OcrSettings
    from tests.fake_ocr import FakeEngine
    from tests.pdf_factory import make_blank_pdf

    class BrokenCache:
        def get(self, *a):
            raise RuntimeError("database is locked")

        def put(self, *a):
            raise RuntimeError("database is locked")

        def flush_touches(self):
            raise RuntimeError("database is locked")

    path = make_blank_pdf(tmp_path / "b.pdf", 2)
    pdf = PdfFile(path, PurePath("b.pdf"), path.stat().st_size)
    ctx = OcrContext(pdf, FakeEngine(), OcrSettings(engine_name="fake"), cache=BrokenCache())
    texts = list(iter_page_texts(pdf, ocr=ctx))
    assert sum(1 for t in texts if t.source.name == "OCR") == 2 and not ctx.failures


def test_stats_reports_the_limit_in_effect(tmp_path: Path):
    """009 US3: CacheStats.limit_bytes follows ocr.cache_max."""
    cache = OcrCache(tmp_path / "c")
    assert cache.stats().limit_bytes == 1 << 30
    assert cache.stats(100 * 1024 ** 2).limit_bytes == 100 * 1024 ** 2


# -- 011: queries for the fill (data-model.md: OcrCache; research R2, R4, R5) ---------------
def test_stored_pages_follows_the_validity_of_get_and_does_not_touch(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    path = tmp_path / "a.pdf"
    pdf = _pdf(path)
    cache.put(pdf, 1, "windows", 300, "um", "auto")
    cache.put(pdf, 3, "windows", 300, "tres", "auto")
    cache.put(pdf, 2, "rapidocr", 300, "dois", "auto")     # other engine
    cache.put(pdf, 4, "windows", 200, "quatro", "auto")    # other dpi
    cache.put(pdf, 5, "windows", 300, "cinco", "none")     # other orientation
    before = cache._db().execute("SELECT page, last_used FROM ocr_text ORDER BY page").fetchall()
    assert cache.stored_pages(pdf, "windows", 300, "auto") == {1, 3}
    assert cache.stored_pages(pdf, "rapidocr", 300, "auto") == {2}
    cache.flush_touches()
    after = cache._db().execute("SELECT page, last_used FROM ocr_text ORDER BY page").fetchall()
    assert after == before                                   # last_used untouched
    time.sleep(0.01)
    make_text_pdf(path, [filler(1), filler(2)])              # the PDF changed
    cache.forget_file_meta()
    changed = PdfFile(path, PurePath(path.name), path.stat().st_size)
    assert cache.stored_pages(changed, "windows", 300, "auto") == set()


def test_average_page_bytes_text_bytes_and_count_since(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    assert cache.average_page_bytes("windows") == (0, 0)
    assert cache.text_bytes() == 0
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "a" * 100)
    cache.put(pdf, 2, "windows", 300, "b" * 300)
    cache.put(pdf, 3, "rapidocr", 300, "ç" * 10)             # 20 bytes in UTF-8
    sizes = dict(cache._db().execute("SELECT page, LENGTH(text) FROM ocr_text"))
    assert sizes == {1: 128, 2: 328, 3: 48}                   # UTF-8 plus 28 bytes
    assert cache.average_page_bytes("windows") == (228, 2)
    assert cache.average_page_bytes("rapidocr") == (sizes[3], 1)
    assert cache.text_bytes() == sum(sizes.values())
    mark = time.time()
    time.sleep(0.01)
    assert cache.count_since(mark) == 0
    cache.put(pdf, 4, "windows", 300, "novo")
    assert cache.count_since(mark) == 1
    assert cache.count_since(0) == 4


def test_queries_without_a_cache_file_create_nothing(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    assert cache.average_page_bytes("windows") == (0, 0)
    assert cache.text_bytes() == 0
    assert cache.count_since(0) == 0
    assert not (tmp_path / "c").exists()


# -- 011 US2: usage per engine (data-model.md: CacheStats.engines, EngineUsage) -------------
def test_stats_has_one_line_per_engine_in_name_order(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    assert cache.stats().engines == ()
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "a" * 300)
    cache.put(pdf, 2, "windows", 300, "b" * 300)
    cache.put(pdf, 1, "rapidocr", 300, "c" * 400)
    cache.put(pdf, 1, "velho", 300, "d" * 200)       # an engine no longer installed
    stats = cache.stats()
    assert [(e.engine, e.pages) for e in stats.engines] == [
        ("rapidocr", 1), ("velho", 1), ("windows", 2)]
    stored = [e.text_bytes for e in stats.engines]
    assert sum(stored) == cache.text_bytes() and min(stored) >= 200
    factor = stats.size_bytes / sum(stored)
    assert [e.approx_bytes for e in stats.engines] == [round(n * factor) for n in stored]
    assert stats.pages == 4


def test_stats_without_a_cache_file_has_no_engines(tmp_path: Path):
    stats = OcrCache(tmp_path / "nada").stats()
    assert stats.engines == () and stats.pages == 0
    assert not (tmp_path / "nada").exists()



# -- 011 US3: clear one engine; clear with the file in use (research R10, R11) ---------------
def _two_engines(tmp_path: Path) -> tuple[OcrCache, PdfFile]:
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    for page in range(1, 101):
        cache.put(pdf, page, "windows", 300, "w" * 2000)
        cache.put(pdf, page, "rapidocr", 300, "r" * 2000)
    return cache, pdf


def test_clear_engine_keeps_the_other_engines_and_shrinks_the_file(tmp_path: Path):
    cache, pdf = _two_engines(tmp_path)
    cache._compact()
    before = cache.file_size()
    result = cache.clear_engine("rapidocr")
    assert (result.engine, result.pages, result.compacted) == ("rapidocr", 100, True)
    assert result.freed_bytes == before - cache.file_size() > 0
    assert cache.get(pdf, 7, "windows", 300) == "w" * 2000
    assert cache.get(pdf, 7, "rapidocr", 300) is None
    assert [e.engine for e in cache.stats().engines] == ["windows"]


def test_clear_engine_without_text_compacts_the_free_space(tmp_path: Path):
    cache, _ = _two_engines(tmp_path)
    cache._db().execute("DELETE FROM ocr_text WHERE engine='rapidocr'")   # left free pages
    before = cache.file_size()
    result = cache.clear_engine("rapidocr")
    assert (result.pages, result.compacted) == (0, True)
    assert result.freed_bytes == before - cache.file_size() > 0
    assert OcrCache(tmp_path / "nada").clear_engine("windows") == ClearResult("windows", 0, 0, True)
    assert not (tmp_path / "nada").exists()


def test_clear_with_the_file_open_elsewhere_deletes_the_rows(tmp_path: Path):
    cache, pdf = _two_engines(tmp_path)
    other = sqlite3.connect(cache.path)                      # another run has the file open
    try:
        result = cache.clear()
        assert (result.pages, result.compacted) == (200, True)
        assert cache.path.exists() and cache.stats().pages == 0
        assert result.freed_bytes > 0
    finally:
        other.close()


def test_clear_that_cannot_compact_says_so(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(OcrCache, "BUSY_TIMEOUT_S", 0.2)
    cache, _ = _two_engines(tmp_path)
    other = sqlite3.connect(cache.path, isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT COUNT(*) FROM ocr_text").fetchall()   # a reader in the middle of a run
    try:
        result = cache.clear_engine("rapidocr")
        assert (result.pages, result.compacted) == (100, False)
        assert [e.engine for e in cache.stats().engines] == ["windows"]
        result = cache.clear()
        assert (result.pages, result.compacted) == (100, False)
        assert cache.stats().pages == 0
    finally:
        other.close()
    result = cache.clear()                                    # later: files deleted
    assert (result.pages, result.compacted) == (0, True) and result.freed_bytes > 0


# -- 014: protected text and coded paths (ADR 0021, data-model.md) ---------------------------
def _private_pdf(tmp_path: Path) -> PdfFile:
    folder = tmp_path / "Pasta Sigilosa"
    folder.mkdir()
    return _pdf(folder / "folha-de-marco.pdf")


def _readable(folder: Path, *words: str) -> list[tuple[str, str]]:
    return [(path.name, word) for path in folder.rglob("*") if path.is_file() for word in words
            for encoding in ("utf-8", "utf-16-le")
            if word.lower().encode(encoding) in path.read_bytes().lower()]


def test_nothing_readable_in_the_files(tmp_path: Path):
    words = ("maria", "conceição", "folha-de-marco", "sigilosa")
    cache = OcrCache(tmp_path / "c")
    cache.put(_private_pdf(tmp_path), 1, "windows", 300, "maria da conceição " * 50)
    cache.flush_touches()
    names = {p.name for p in (tmp_path / "c").iterdir()}
    assert {DB_NAME, f"{DB_NAME}-wal"} <= names                 # the WAL is looked at too
    assert _readable(tmp_path / "c", *words) == []
    cache._compact()
    cache.close()
    assert _readable(tmp_path / "c", *words) == []


def test_path_size_and_date_of_the_pdf_are_not_columns(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _private_pdf(tmp_path)
    cache.put(pdf, 1, "windows", 300, "x")
    st = os.stat(pdf.path)
    columns = {r[1] for r in cache._db().execute("PRAGMA table_info(ocr_text)")}
    assert columns == {"doc", "page", "engine", "stamp", "dpi", "rotate", "text", "bytes",
                       "last_used"}
    row = cache._db().execute("SELECT * FROM ocr_text").fetchone()
    assert st.st_size not in row and st.st_mtime_ns not in row


def test_the_code_of_a_path_depends_on_the_secret(tmp_path: Path):
    """Testing names against copied files is useless without the secret (FR-010)."""
    pdf = _private_pdf(tmp_path)
    codes = set()
    for name in ("c1", "c2"):
        cache = OcrCache(tmp_path / name)
        cache.put(pdf, 1, "windows", 300, "x")
        codes |= set(cache._db().execute("SELECT doc, stamp FROM ocr_text").fetchone())
        cache.close()
    assert len(codes) == 4 and all(len(code) == 32 for code in codes)


@pytest.mark.parametrize("text", ["", "ç", "linha\n" * 3000])
def test_any_text_comes_back_the_same(tmp_path: Path, text):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, text)
    cache.close()
    assert OcrCache(tmp_path / "c").get(pdf, 1, "windows", 300) == text


def test_text_that_does_not_open_counts_as_missing(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    for page in (1, 2):
        cache.put(pdf, page, "windows", 300, f"pagina {page}")
    blob = bytearray(cache._db().execute("SELECT text FROM ocr_text WHERE page=1").fetchone()[0])
    blob[-1] ^= 1
    cache._db().execute("UPDATE ocr_text SET text=? WHERE page=1", (bytes(blob),))
    assert cache.get(pdf, 1, "windows", 300) is None
    assert cache.stored_pages(pdf, "windows", 300) == {2}       # the row is gone: read again
    assert cache.get(pdf, 2, "windows", 300) == "pagina 2"


def test_text_moved_to_another_row_does_not_open(tmp_path: Path):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    for page in (1, 2):
        cache.put(pdf, page, "windows", 300, f"pagina {page}")
    cache._db().execute("UPDATE ocr_text SET text=(SELECT text FROM ocr_text WHERE page=1) "
                        "WHERE page=2")
    assert cache.get(pdf, 2, "windows", 300) is None
    assert cache.get(pdf, 1, "windows", 300) == "pagina 1"


def test_secret_that_does_not_open_starts_again(tmp_path: Path):
    """Another account, or a password reset by an administrator (FR-011)."""
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "x")
    cache._db().execute("UPDATE meta SET value=? WHERE name='secret'", (b"de outra conta",))
    cache.close()
    again = OcrCache(tmp_path / "c")
    assert again.get(pdf, 1, "windows", 300) is None
    assert again.stats().pages == 0
    again.put(pdf, 1, "windows", 300, "novo")
    again.close()
    assert OcrCache(tmp_path / "c").get(pdf, 1, "windows", 300) == "novo"


def test_without_protection_nothing_is_written(tmp_path: Path, monkeypatch):
    cache = OcrCache(tmp_path / "c")
    pdf = _pdf(tmp_path / "a.pdf")
    cache.put(pdf, 1, "windows", 300, "x")

    def fail(data):
        raise ProtectError("sem proteção")

    with monkeypatch.context() as patch:
        patch.setattr(cache_module.Cipher, "seal", lambda *args: fail(b""))
        with pytest.raises(ProtectError):
            cache.put(pdf, 2, "windows", 300, "MARIA")
    assert cache.stats().pages == 1
    monkeypatch.setattr(cache_module, "protect", fail)
    fresh = OcrCache(tmp_path / "d")
    fresh.initialize()                                          # the search goes on (FR-011)
    with pytest.raises(ProtectError):
        fresh.put(pdf, 1, "windows", 300, "MARIA")
    assert fresh.stats().pages == 0
    assert _readable(tmp_path / "c", "maria") == _readable(tmp_path / "d", "maria") == []


def _first_put(args):
    directory, path, page = args
    cache = OcrCache(Path(directory))
    cache.put(PdfFile(Path(path), PurePath("a.pdf"), os.path.getsize(path)), page, "windows", 300,
              f"pagina {page}")
    cache.close()


def test_processes_that_start_together_share_the_secret(tmp_path: Path):
    pdf = _pdf(tmp_path / "a.pdf")
    pages = range(1, 9)
    initializer = OcrCache(tmp_path / "c")
    initializer.initialize()
    initializer._db().execute("DELETE FROM meta")               # the secret is still to be made
    initializer.close()
    with ProcessPoolExecutor(8) as pool:
        list(pool.map(_first_put, [(str(tmp_path / "c"), str(pdf.path), p) for p in pages]))
    cache = OcrCache(tmp_path / "c")
    assert [cache.get(pdf, p, "windows", 300) for p in pages] == [f"pagina {p}" for p in pages]


def test_the_file_of_older_versions_is_another_one(tmp_path: Path):
    """An old version on the same computer cannot replace the new file (014 research R6)."""
    assert DB_NAME == "ocr-texto.sqlite3"
    folder = tmp_path / "c"
    folder.mkdir()
    (folder / "ocr-cache.sqlite3").write_bytes(b"antigo")
    OcrCache(folder).put(_pdf(tmp_path / "a.pdf"), 1, "windows", 300, "x")
    assert (folder / "ocr-cache.sqlite3").read_bytes() == b"antigo"
