"""Checking the listed pages again (specs/010-extract-from-csv, research R7-R9)."""

import dataclasses
from pathlib import Path, PurePath

import pytest

import spdf.search.worker as worker
from spdf.extraction.ocr.context import OcrSettings
from spdf.search.worker import ListCheck, process_file, process_listed
from spdf.shared import (
    FailureReason,
    ListedFile,
    ListedPage,
    MatchKind,
    MatchMode,
    PdfFile,
    UnconfirmedReason,
)
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import make_blank_pdf, make_encrypted_pdf, make_text_pdf

TERM = "maria jose da silva"
LONG = "Recibo de pagamento com texto suficiente para não precisar de OCR nenhum aqui"


def _pdf(path: Path) -> PdfFile:
    return PdfFile(path, PurePath(path), path.stat().st_size)


def _listed(path, *pages, **flags) -> ListedFile:
    return ListedFile(_pdf(path), tuple(ListedPage(p, (i + 2,), **flags)
                                        for i, p in enumerate(pages)))


@pytest.fixture
def folha(tmp_path):
    return make_text_pdf(tmp_path / "folha.pdf", [
        ["MARIA JOSÉ DA SILVA"], ["outra pessoa"], ["MARlA JOSE DA SlLVA"], [LONG],
        ["Maria José da Silva, página 5"]])


@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine()  # recognizes "MARIA JOSE DA SILVA"
    monkeypatch.setattr(worker, "_engine", lambda name: fake)
    return fake


SETTINGS = OcrSettings(engine_name="fake", rotate="none")


# -- T012: happy path (US1) --------------------------------------------------------------
def test_only_listed_pages_with_the_same_matches_as_extract(folha):
    result = process_listed(_listed(folha, 5, 1), MatchMode.NORMALIZED, TERM)
    full = process_file(_pdf(folha), MatchMode.NORMALIZED, TERM)
    assert result.matches == tuple(m for m in full.matches if m.page_number in (1, 5))
    assert result.pages_total == 2 and result.unconfirmed == () and result.out_of_range == ()


def test_a_listed_page_without_the_term_is_not_a_match(folha):
    result = process_listed(_listed(folha, 2), MatchMode.NORMALIZED, TERM)
    assert result.matches == ()
    [page] = result.unconfirmed
    assert (page.page_number, page.lines, page.reason) == (2, (2,), UnconfirmedReason.NOT_FOUND)


def test_bad_pdf_is_a_failure(tmp_path):
    path = make_encrypted_pdf(tmp_path / "senha.pdf")
    result = process_listed(_listed(path, 1), MatchMode.NORMALIZED, TERM)
    assert result.failure.reason is FailureReason.PASSWORD


# -- T019: reasons, OCR and fuzzy per row (US2) -----------------------------------------
def test_page_without_text_and_without_ocr(tmp_path):
    path = make_blank_pdf(tmp_path / "scan.pdf", 2)
    [page] = process_listed(_listed(path, 2), MatchMode.NORMALIZED, TERM).unconfirmed
    assert page.reason is UnconfirmedReason.NO_TEXT


def test_via_ocr_pages_are_ocr_ed_even_without_ocr_on(tmp_path, engine):
    path = make_blank_pdf(tmp_path / "scan.pdf", 4)
    listed = ListedFile(_pdf(path), (ListedPage(1, (2,)), ListedPage(3, (3,), ocr_engine="fake")))
    result = process_listed(listed, MatchMode.NORMALIZED, TERM, SETTINGS, ListCheck())
    assert len(engine.calls) == 1
    [match] = result.matches
    assert (match.page_number, match.via_ocr, match.ocr_engine) == (3, True, "fake")
    [page] = result.unconfirmed
    assert (page.page_number, page.reason) == (1, UnconfirmedReason.NO_TEXT)


def test_automatic_ocr_reads_the_other_pages_too(tmp_path, engine):
    path = make_blank_pdf(tmp_path / "scan.pdf", 4)
    result = process_listed(_listed(path, 1, 2), MatchMode.NORMALIZED, TERM, SETTINGS,
                            ListCheck(ocr_auto=True))
    assert len(engine.calls) == 2 and len(result.matches) == 2


def test_no_ocr_wins_over_the_list(tmp_path, engine):
    path = make_blank_pdf(tmp_path / "scan.pdf", 1)
    result = process_listed(_listed(path, 1, ocr_engine="fake"), MatchMode.NORMALIZED, TERM, SETTINGS,
                            ListCheck(ocr_off=True))
    assert engine.calls == []
    assert result.unconfirmed[0].reason is UnconfirmedReason.OCR_OFF


def test_approximate_rows_use_the_lower_threshold(tmp_path):
    path = make_text_pdf(tmp_path / "a.pdf", [["Funcionário: Mraia Jose da Silva"]])
    check = ListCheck(fuzzy_listed=95)
    strict = process_listed(_listed(path, 1, approximate=True), MatchMode.NORMALIZED, TERM,
                            None, check)
    assert strict.matches == ()
    loose = process_listed(_listed(path, 1, approximate=True, min_similarity=80),
                           MatchMode.NORMALIZED, TERM, None, check)
    [match] = loose.matches
    assert match.kind is MatchKind.APPROXIMATE and match.similarity < 95
    exact_row = process_listed(_listed(path, 1), MatchMode.NORMALIZED, TERM, None, check)
    assert exact_row.matches == ()  # fuzzy only for rows marked aproximado


def test_approximate_row_that_is_now_exact(folha):
    result = process_listed(_listed(folha, 1, approximate=True, min_similarity=88),
                            MatchMode.NORMALIZED, TERM, None, ListCheck(fuzzy_listed=85))
    assert result.matches[0].kind is MatchKind.EXACT


def test_fuzzy_turned_on_for_every_row(folha):
    result = process_listed(_listed(folha, 3), MatchMode.NORMALIZED, TERM, None,
                            ListCheck(fuzzy_all=85, fuzzy_listed=85))
    assert result.matches[0].kind is MatchKind.APPROXIMATE


def test_no_fuzzy_wins_over_the_list(folha):
    result = process_listed(_listed(folha, 3, approximate=True), MatchMode.NORMALIZED, TERM,
                            None, ListCheck(fuzzy_off=True))
    assert result.unconfirmed[0].reason is UnconfirmedReason.FUZZY_OFF


def test_threshold_rules():
    check = ListCheck(fuzzy_all=90, fuzzy_listed=90)
    assert check.threshold(True, 82) == 82 and check.threshold(True, None) == 90
    assert check.threshold(False, 82) == 90
    assert ListCheck(fuzzy_listed=85).threshold(False, None) is None
    assert ListCheck().threshold(True, 80) is None  # fuzzy not possible (--no-fuzzy, short term)


# -- T030: pages beyond the end (US3) -----------------------------------------------------
def test_pages_beyond_the_end(folha):
    listed = ListedFile(_pdf(folha), (ListedPage(1, (2,)), ListedPage(999, (3, 4))))
    result = process_listed(listed, MatchMode.NORMALIZED, TERM)
    assert len(result.matches) == 1
    [(page, total)] = result.out_of_range
    assert (page.page_number, page.lines, total) == (999, (3, 4), 5)


# -- T036: whole PDF (US4) ---------------------------------------------------------------
def test_whole_pdf_is_searched_like_extract(folha):
    listed = ListedFile(_pdf(folha), whole=True, whole_lines=(2,))
    result = process_listed(listed, MatchMode.NORMALIZED, TERM)
    assert [m.page_number for m in result.matches] == [1, 5] and result.pages_total == 5
    approx = ListedFile(_pdf(folha), whole=True, whole_lines=(2,), whole_approximate=True)
    result = process_listed(approx, MatchMode.NORMALIZED, TERM, None, ListCheck(fuzzy_listed=85))
    assert [m.page_number for m in result.matches] == [1, 3, 5]


def test_whole_pdf_without_the_term_does_not_match(tmp_path):
    path = make_text_pdf(tmp_path / "x.pdf", [["ninguém"], ["nada"]])
    result = process_listed(ListedFile(_pdf(path), whole=True, whole_lines=(7,)),
                            MatchMode.NORMALIZED, TERM)
    [page] = result.unconfirmed
    assert (page.page_number, page.lines, page.reason) == (0, (7,),
                                                           UnconfirmedReason.NOT_IN_FILE)


@pytest.mark.parametrize("target,mode,applies", [
    (TERM, MatchMode.NORMALIZED, True), ("jo", MatchMode.NORMALIZED, False),
    ("123.456.789-09", MatchMode.NORMALIZED, False), ("MARIA", MatchMode.EXACT, False)])
def test_fuzzy_only_where_the_003_rules_allow(tmp_path, target, mode, applies):
    """Short or number-only terms, and the exact and regex modes, have no fuzzy search."""
    from datetime import datetime

    from spdf.search.list_pipeline import _check
    from spdf.shared import ExtractOptions

    options = ExtractOptions(target=target, input_dir=tmp_path, output_dir=tmp_path / "o",
                             started_at=datetime(2026, 12, 5), mode=mode)
    check = _check(options, auto_ocr=False)
    assert (check.fuzzy_listed is not None) is applies and check.fuzzy_all is None
    assert _check(dataclasses.replace(options, no_fuzzy=True), False).fuzzy_listed is None


# -- the engine named by the list (Session 2026-12-07) -------------------------------------
@pytest.fixture
def two_engines(monkeypatch):
    fakes = {"windows": FakeEngine(), "rapidocr": FakeEngine()}
    monkeypatch.setattr(worker, "_engine", lambda name: fakes[name])
    return fakes


WINDOWS = OcrSettings(engine_name="windows", rotate="none")


def test_each_page_is_read_by_the_engine_of_its_row(tmp_path, two_engines):
    path = make_blank_pdf(tmp_path / "scan.pdf", 3)
    listed = ListedFile(_pdf(path), (ListedPage(1, (2,), ocr_engine="rapidocr"),
                                     ListedPage(2, (3,), ocr_engine="windows"),
                                     ListedPage(3, (4,), ocr_engine="rapidocr")))
    result = process_listed(listed, MatchMode.NORMALIZED, TERM, WINDOWS, ListCheck())
    assert len(two_engines["rapidocr"].calls) == 2 and len(two_engines["windows"].calls) == 1
    assert [m.ocr_engine for m in result.matches] == ["rapidocr", "windows", "rapidocr"]
    assert result.pages_ocr == 3


def test_typed_engine_wins_over_the_list(tmp_path, two_engines):
    path = make_blank_pdf(tmp_path / "scan.pdf", 1)
    result = process_listed(_listed(path, 1, ocr_engine="rapidocr"), MatchMode.NORMALIZED, TERM,
                            WINDOWS, ListCheck(engine_override="windows"))
    assert two_engines["rapidocr"].calls == [] and len(two_engines["windows"].calls) == 1
    assert result.matches[0].ocr_engine == "windows"


def test_a_page_read_by_another_engine_says_so(tmp_path, two_engines):
    two_engines["windows"].text = "RECIBO DE PAGAMENTO Funcionário: MARlA J0SE DA SlLVA"
    path = make_blank_pdf(tmp_path / "scan.pdf", 1)
    result = process_listed(_listed(path, 1, ocr_engine="rapidocr"), MatchMode.NORMALIZED, TERM,
                            WINDOWS, ListCheck(engine_override="windows"))
    [page] = result.unconfirmed
    assert page.reason is UnconfirmedReason.ENGINE_CHANGED
    assert page.text == "lida com rapidocr na lista; reconferida com windows"


def test_whole_pdf_uses_the_engine_of_its_row(tmp_path, two_engines):
    path = make_blank_pdf(tmp_path / "scan.pdf", 2)
    listed = ListedFile(_pdf(path), whole=True, whole_lines=(2,), whole_ocr_engine="rapidocr")
    result = process_listed(listed, MatchMode.NORMALIZED, TERM, WINDOWS, ListCheck())
    assert two_engines["windows"].calls == [] and len(two_engines["rapidocr"].calls) == 2
    assert {m.ocr_engine for m in result.matches} == {"rapidocr"}


def test_extract_records_the_engine_of_each_ocr_match(tmp_path, engine):
    path = make_blank_pdf(tmp_path / "scan.pdf", 1)
    [match] = process_file(_pdf(path), MatchMode.NORMALIZED, TERM, SETTINGS).matches
    assert (match.via_ocr, match.ocr_engine) == (True, "fake")
