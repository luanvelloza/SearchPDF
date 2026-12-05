"""--files-only: stop each PDF at the first page found (007 FR-018, FR-019, research R3)."""

from pathlib import PurePath

import spdf.search.worker as worker
from spdf.extraction.ocr.context import OcrSettings
from spdf.search.worker import process_file
from spdf.shared import MatchKind, MatchMode, PdfFile
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import make_blank_pdf, make_text_pdf

TERM = "maria jose da silva"


def _pdf(path):
    return PdfFile(path, PurePath(path.name), path.stat().st_size)


def test_stops_at_the_first_page_and_does_not_ocr_the_rest(tmp_path, monkeypatch):
    engine = FakeEngine()  # recognizes "MARIA JOSE DA SILVA" on every page
    monkeypatch.setattr(worker, "_engine", lambda name: engine)
    pdf = _pdf(make_blank_pdf(tmp_path / "scan.pdf", 5))
    settings = OcrSettings(engine_name="fake", rotate="none")
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, settings, None, True)
    assert [m.page_number for m in result.matches] == [1]
    assert len(engine.calls) == 1
    full = FakeEngine()
    monkeypatch.setattr(worker, "_engine", lambda name: full)
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, settings, None)
    assert len(result.matches) == 5 and len(full.calls) == 5


def test_first_page_found_may_be_approximate(tmp_path):
    pdf = _pdf(make_text_pdf(tmp_path / "a.pdf", [["nada"], ["MARlA JOSE DA SlLVA"],
                                                   ["MARIA JOSÉ DA SILVA"]]))
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, None, 85, True)
    [match] = result.matches
    assert (match.page_number, match.kind) == (2, MatchKind.APPROXIMATE)


def test_without_a_match_the_whole_pdf_is_read(tmp_path):
    pdf = _pdf(make_text_pdf(tmp_path / "b.pdf", [["nada"], ["outra coisa"], ["fim"]]))
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, None, None, True)
    assert result.matches == () and result.pages_total == 3
