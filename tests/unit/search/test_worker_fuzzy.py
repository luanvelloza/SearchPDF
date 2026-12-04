"""Exact before approximate, layer and OCR texts (003 FR-006, FR-008, research R9)."""

from pathlib import PurePath

from spdf.matching import build_fuzzy_matcher, build_matcher
from spdf.search.worker import _match_page, process_file
from spdf.shared import MatchKind, MatchMode, PageText, PdfFile, TextSource
from tests.pdf_factory import make_text_pdf

TERM = "maria jose da silva"
EXACT = build_matcher(MatchMode.NORMALIZED, TERM)
FUZZY = build_fuzzy_matcher(TERM, 85)


def layer(text):
    return PageText(1, text, TextSource.LAYER)


def ocr(text):
    return PageText(1, text, TextSource.OCR)


def test_exact_in_the_layer_wins():
    m = _match_page(EXACT, [layer("MARIA JOSÉ DA SILVA e MARlA JOSE DA SlLVA")], FUZZY)
    assert m.kind is MatchKind.EXACT and m.similarity == 100 and not m.via_ocr


def test_exact_in_the_ocr_text_wins_over_approximate_in_the_layer():
    m = _match_page(EXACT, [layer("MARlA JOSE DA SlLVA"), ocr("Maria José da Silva")], FUZZY)
    assert m.kind is MatchKind.EXACT and m.via_ocr


def test_best_approximate_between_layer_and_ocr():
    m = _match_page(EXACT, [layer("MARlA JOSE DA SlLVA"), ocr("Mraia Jose da Silva")], FUZZY)
    assert m.kind is MatchKind.APPROXIMATE and m.via_ocr and m.snippet == "Mraia Jose da Silva"
    m = _match_page(EXACT, [layer("Mraia Jose da Silva"), ocr("MARlA JOSE DA SlLVA")], FUZZY)
    assert m.kind is MatchKind.APPROXIMATE and not m.via_ocr


def test_without_fuzzy_no_approximate():
    assert _match_page(EXACT, [layer("MARlA JOSE DA SlLVA")], None) is None


def test_process_file_with_threshold(tmp_path):
    path = tmp_path / "folha.pdf"
    make_text_pdf(path, [["MARIA JOSÉ DA SILVA"], ["nada"], ["MARlA JOSE DA SlLVA"]])
    pdf = PdfFile(path, PurePath("folha.pdf"), path.stat().st_size)
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, None, 85)
    assert [(m.page_number, m.kind) for m in result.matches] == [
        (1, MatchKind.EXACT), (3, MatchKind.APPROXIMATE)]
    result = process_file(pdf, MatchMode.NORMALIZED, TERM, None, None)
    assert [m.page_number for m in result.matches] == [1]
