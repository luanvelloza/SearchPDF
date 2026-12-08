"""OCR text cache (data-model.md: OcrCacheEntry, CacheStats; research R7)."""

import os
import sqlite3
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePath

from spdf.extraction.ocr.cache import DB_NAME, OcrCache, default_cache_dir
from spdf.shared import ClearResult, PdfFile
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
    assert cache.average_page_bytes("windows") == (200, 2)
    assert cache.average_page_bytes("rapidocr") == (20, 1)
    assert cache.text_bytes() == 420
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
    assert [(e.engine, e.pages, e.text_bytes) for e in stats.engines] == [
        ("rapidocr", 1, 400), ("velho", 1, 200), ("windows", 2, 600)]
    factor = stats.size_bytes / 1200
    assert [e.approx_bytes for e in stats.engines] == [round(n * factor) for n in (400, 200, 600)]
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
