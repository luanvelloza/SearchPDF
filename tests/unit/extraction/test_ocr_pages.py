"""Which pages go through OCR, and what the extraction yields (FakeEngine)."""

from pathlib import Path, PurePath

from spdf.extraction import iter_page_texts
from spdf.extraction.ocr.context import OcrContext, OcrSettings
from spdf.shared import PdfFile, TextSource
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import (
    BAD_LAYER,
    filler,
    make_blank_pdf,
    make_scanned_pdf,
    make_text_pdf,
    scanned_receipt,
)


def _pdf(path: Path) -> PdfFile:
    return PdfFile(path, PurePath(path.name), path.stat().st_size)


def _run(path: Path, engine: FakeEngine, **settings):
    ctx = OcrContext(_pdf(path), engine, OcrSettings(engine_name="fake", **settings))
    texts = list(iter_page_texts(_pdf(path), ocr=ctx))
    return ctx, texts


def test_page_without_text_goes_through_ocr(tmp_path: Path):
    engine = FakeEngine()
    ctx, texts = _run(make_blank_pdf(tmp_path / "b.pdf", 1), engine)
    assert [t.source for t in texts] == [TextSource.LAYER, TextSource.OCR]
    assert texts[1].text == engine.text and texts[1].page_number == 1
    assert ctx.pages_ocr == 1 and len(engine.calls) == 1


def test_short_text_goes_through_ocr_but_long_text_does_not(tmp_path: Path):
    engine = FakeEngine()
    short = make_text_pdf(tmp_path / "s.pdf", [["Cabeçalho curto"]])
    _, texts = _run(short, engine, min_chars=50)
    assert [t.source for t in texts] == [TextSource.LAYER, TextSource.OCR]
    long = make_text_pdf(tmp_path / "l.pdf", [filler(1)])
    ctx, texts = _run(long, engine, min_chars=50)
    assert [t.source for t in texts] == [TextSource.LAYER]
    assert ctx.pages_ocr == 0


def test_force_ocr_on_mostly_image_page_with_text_layer(tmp_path: Path):
    path = make_scanned_pdf(tmp_path / "r.pdf", [scanned_receipt()], layer_text=BAD_LAYER)
    _, texts = _run(path, FakeEngine())
    assert [t.source for t in texts] == [TextSource.LAYER]  # layer >= 50 chars, no force
    _, texts = _run(path, FakeEngine(), force=True)
    assert [t.source for t in texts] == [TextSource.LAYER, TextSource.OCR]


def test_engine_failure_becomes_page_failure_and_other_pages_continue(tmp_path: Path):
    path = make_blank_pdf(tmp_path / "b.pdf", 3)
    ctx, texts = _run(path, FakeEngine(fail=True))
    assert [t.page_number for t in texts] == [1, 2, 3]
    assert all(t.source is TextSource.LAYER for t in texts)
    assert [f.page_number for f in ctx.failures] == [1, 2, 3]
    assert ctx.failures[0].relative_path == PurePath("b.pdf")
    assert "falha simulada" in ctx.failures[0].detail
    assert ctx.pages_ocr == 3
