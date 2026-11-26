"""OCR text cache (data-model.md: OcrCacheEntry, CacheStats; research R7)."""

import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePath

from spdf.extraction.ocr.cache import DB_NAME, OcrCache, default_cache_dir
from spdf.shared import PdfFile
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
    freed = cache.clear()
    assert freed >= stats.size_bytes > 0
    assert not any((tmp_path / "c").glob(DB_NAME + "*"))
    assert OcrCache(tmp_path / "c").clear() == 0


def _writer(args):
    directory, path, worker = args
    cache = OcrCache(Path(directory))
    pdf = PdfFile(Path(path), PurePath("a.pdf"), os.path.getsize(path))
    for page in range(50):
        cache.put(pdf, page + 1, f"motor{worker}", 300, "t" * 500)
    cache.close()
    return worker


def test_concurrent_writers(tmp_path: Path):
    pdf = _pdf(tmp_path / "a.pdf")
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(_writer, [(str(tmp_path / "c"), str(pdf.path), w) for w in (1, 2)]))
    assert OcrCache(tmp_path / "c").stats().pages == 100
