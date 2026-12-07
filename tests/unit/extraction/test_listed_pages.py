"""Only the pages asked for by a find list are read (010 research R7)."""

from contextlib import closing
from pathlib import Path, PurePath

from spdf.extraction import OcrCache, iter_listed_pages
from spdf.extraction.ocr.context import OcrContext, OcrSettings
from spdf.shared import PdfFile, TextSource
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import make_blank_pdf, make_text_pdf

LONG_TEXT = "Recibo de pagamento com texto suficiente para não precisar de OCR " * 2


def _pdf(path: Path) -> PdfFile:
    return PdfFile(path, PurePath(path), path.stat().st_size)


def _read(pdf, pages, ocr=None, ocr_pages=frozenset(), ocr_auto=True):
    forced = {n: ocr for n in ocr_pages}
    items = list(iter_listed_pages(pdf, pages, ocr, forced, ocr_auto))
    return items[0], items[1:]


def test_only_the_pages_asked_for_in_order(tmp_path):
    pdf = _pdf(make_text_pdf(tmp_path / "a.pdf", [[f"pagina {i}"] for i in range(1, 7)]))
    total, groups = _read(pdf, [5, 2, 99, 5])
    assert total == 6
    assert [[t.page_number for t in g] for g in groups] == [[2], [5]]
    assert "pagina 5" in groups[1][0].text


def test_ocr_only_on_the_pages_asked_for(tmp_path):
    path = make_blank_pdf(tmp_path / "scan.pdf", 6)
    engine = FakeEngine()
    ctx = OcrContext(_pdf(path), engine, OcrSettings(engine_name="fake", rotate="none"))
    _, groups = _read(_pdf(path), [2, 4], ctx)
    assert len(engine.calls) == 2
    assert [[t.source for t in g] for g in groups] == [[TextSource.LAYER, TextSource.OCR]] * 2


def test_forced_ocr_page_even_with_enough_text(tmp_path):
    path = make_text_pdf(tmp_path / "t.pdf", [[LONG_TEXT], [LONG_TEXT], [LONG_TEXT]])
    engine = FakeEngine()
    ctx = OcrContext(_pdf(path), engine, OcrSettings(engine_name="fake", rotate="none"))
    _, groups = _read(_pdf(path), [1, 3], ctx, ocr_pages=frozenset({3}))
    assert len(engine.calls) == 1
    assert [len(g) for g in groups] == [1, 2] and groups[1][1].source is TextSource.OCR


def test_without_automatic_ocr_only_the_forced_pages(tmp_path):
    path = make_blank_pdf(tmp_path / "scan.pdf", 6)
    engine = FakeEngine()
    ctx = OcrContext(_pdf(path), engine, OcrSettings(engine_name="fake", rotate="none"))
    _, groups = _read(_pdf(path), [1, 5], ctx, ocr_pages=frozenset({5}), ocr_auto=False)
    assert len(engine.calls) == 1
    assert [len(g) for g in groups] == [1, 2]


def test_always_uses_the_cache(tmp_path):
    path = make_text_pdf(tmp_path / "t.pdf", [[LONG_TEXT]])
    pdf = _pdf(path)
    cache = OcrCache(tmp_path / "cache")
    cache.initialize()
    settings = OcrSettings(engine_name="fake", rotate="none", cache_dir=str(tmp_path / "cache"))
    first = FakeEngine()
    _read(pdf, [1], OcrContext(pdf, first, settings, cache=cache), ocr_pages=frozenset({1}))
    second = FakeEngine()
    ctx = OcrContext(pdf, second, settings, cache=cache)
    _, groups = _read(pdf, [1], ctx, ocr_pages=frozenset({1}))
    assert len(first.calls) == 1 and second.calls == [] and ctx.pages_cached == 1
    assert groups[0][1].source is TextSource.OCR
    cache.close()


def test_the_pdf_is_closed_when_the_reader_stops(tmp_path):
    path = make_text_pdf(tmp_path / "c.pdf", [["a"], ["b"], ["c"]])
    with closing(iter_listed_pages(_pdf(path), [1, 2])) as items:
        assert next(items) == 3
        next(items)
    path.unlink()  # Windows would refuse to delete an open file


def test_each_forced_page_uses_its_own_engine(tmp_path):
    """A list may name different engines (spec, Session 2026-12-07)."""
    path = make_blank_pdf(tmp_path / "scan.pdf", 4)
    pdf = _pdf(path)
    auto, rapid = FakeEngine(), FakeEngine()
    auto_ctx = OcrContext(pdf, auto, OcrSettings(engine_name="windows", rotate="none"))
    rapid_ctx = OcrContext(pdf, rapid, OcrSettings(engine_name="rapidocr", rotate="none"))
    items = list(iter_listed_pages(pdf, [1, 2, 3], auto_ctx, {2: rapid_ctx, 3: rapid_ctx}))
    assert len(rapid.calls) == 2 and len(auto.calls) == 1
    assert [len(g) for g in items[1:]] == [2, 2, 2]
