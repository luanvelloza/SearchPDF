"""One list of texts per page (007 research R3), so a reader can stop right after a page."""

from contextlib import closing
from pathlib import Path, PurePath

from spdf.extraction import iter_page_groups, iter_page_texts
from spdf.extraction.ocr.context import OcrContext, OcrSettings
from spdf.shared import PdfFile, TextSource
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import make_blank_pdf, make_text_pdf


def _pdf(path: Path) -> PdfFile:
    return PdfFile(path, PurePath(path.name), path.stat().st_size)


def test_one_group_per_page_without_ocr(tmp_path: Path):
    pdf = _pdf(make_text_pdf(tmp_path / "a.pdf", [["um"], ["dois"], ["três"]]))
    groups = list(iter_page_groups(pdf))
    assert [[t.page_number for t in g] for g in groups] == [[1], [2], [3]]
    assert all(g[0].source is TextSource.LAYER for g in groups)


def test_group_has_layer_and_ocr_text(tmp_path: Path):
    path = make_blank_pdf(tmp_path / "b.pdf", 2)
    ctx = OcrContext(_pdf(path), FakeEngine(), OcrSettings(engine_name="fake"))
    groups = list(iter_page_groups(_pdf(path), ocr=ctx))
    assert [[t.source for t in g] for g in groups] == [[TextSource.LAYER, TextSource.OCR]] * 2


def test_stopping_after_a_page_does_not_ocr_the_next_one(tmp_path: Path):
    path = make_blank_pdf(tmp_path / "c.pdf", 5)
    engine = FakeEngine()
    ctx = OcrContext(_pdf(path), engine, OcrSettings(engine_name="fake"))
    with closing(iter_page_groups(_pdf(path), ocr=ctx)) as groups:
        first = next(groups)
    assert first[0].page_number == 1
    assert len(engine.calls) == 1  # page 2 was never rendered nor recognized
    path.unlink()  # the PDF was closed: Windows would refuse to delete an open file


def test_iter_page_texts_is_unchanged(tmp_path: Path):
    path = make_blank_pdf(tmp_path / "d.pdf", 2)
    ctx = OcrContext(_pdf(path), FakeEngine(), OcrSettings(engine_name="fake"))
    texts = list(iter_page_texts(_pdf(path), ocr=ctx))
    assert [(t.page_number, t.source) for t in texts] == [
        (1, TextSource.LAYER), (1, TextSource.OCR), (2, TextSource.LAYER), (2, TextSource.OCR)]


# -- 012 T023: the number of pages, for the progress by page -------------------------------
def test_on_total_is_called_once_with_the_number_of_pages(tmp_path: Path):
    pdf = _pdf(make_text_pdf(tmp_path / "d.pdf", [["um"], ["dois"], ["três"]]))
    totals: list[int] = []
    with closing(iter_page_groups(pdf, on_total=totals.append)) as groups:
        assert totals == []  # nothing happens before the first page is asked for
        next(groups)
        assert totals == [3]  # as soon as the PDF is open, before the rest
        list(groups)
    assert totals == [3]


def test_without_on_total_nothing_changes(tmp_path: Path):
    pdf = _pdf(make_text_pdf(tmp_path / "e.pdf", [["um"], ["dois"]]))
    assert [[t.page_number for t in g] for g in iter_page_groups(pdf, on_total=None)] == [[1], [2]]
