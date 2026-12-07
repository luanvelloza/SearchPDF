"""Contracts of extract --from-csv (specs/010-extract-from-csv data-model)."""

import pickle
from dataclasses import FrozenInstanceError, fields
from datetime import datetime
from pathlib import Path, PurePath

import pytest

from spdf.shared import (
    ExtractOptions,
    FileResult,
    ListedFile,
    ListedPage,
    ListIssue,
    ListIssueKind,
    MatchMode,
    PdfFile,
    RunReport,
    UnconfirmedPage,
    UnconfirmedReason,
)


@pytest.mark.parametrize("mode,name", [(MatchMode.NORMALIZED, "tolerante"),
                                       (MatchMode.EXACT, "exato"), (MatchMode.REGEX, "regex")])
def test_list_names_round_trip(mode, name):
    assert mode.list_name == name
    assert MatchMode.from_list_name(name) is mode


def test_list_names_are_read_leniently():
    assert MatchMode.from_list_name("Tolerante") is MatchMode.NORMALIZED
    assert MatchMode.from_list_name(" REGEX ") is MatchMode.REGEX
    assert MatchMode.from_list_name("Exato") is MatchMode.EXACT
    assert MatchMode.from_list_name("talvez") is None
    assert MatchMode.from_list_name("") is None


def _issue(kind):
    return ListIssue(kind, (3,), "D:\\RH\\a.pdf", "2", "motivo")


@pytest.mark.parametrize("kind,code", [(ListIssueKind.INVALID, 3), (ListIssueKind.UNCONFIRMED, 3),
                                       (ListIssueKind.DUPLICATE, 1), (ListIssueKind.IGNORED, 1)])
def test_exit_code_with_list_issues(kind, code):
    assert RunReport(list_issues=(_issue(kind),)).exit_code() == code


def test_extract_options_keep_the_defaults_without_a_list():
    options = ExtractOptions(target="x", input_dir=Path("."), output_dir=Path("o"),
                             started_at=datetime.now())
    assert options.from_csv is None and options.mode_source == "default"
    report = RunReport()
    assert (report.list_path, report.list_rows, report.list_mode, report.list_mode_source,
            report.pages_requested, report.list_issues) == (None, 0, None, None, 0, ())


def test_unconfirmed_reasons_have_portuguese_labels():
    assert UnconfirmedReason.NOT_FOUND.label == "o termo não está mais na página"
    assert UnconfirmedReason.NOT_IN_FILE.label == "o termo não está mais no PDF"
    assert "--ocr" in UnconfirmedReason.NO_TEXT.label
    assert "--no-ocr" in UnconfirmedReason.OCR_OFF.label
    assert "--no-fuzzy" in UnconfirmedReason.FUZZY_OFF.label


def test_list_contracts_are_frozen_and_picklable():
    pdf = PdfFile(Path("D:/RH/a.pdf"), PurePath("D:/RH/a.pdf"), 10)
    page = ListedPage(2, (3, 4), approximate=True, min_similarity=82, ocr_engine="rapidocr")
    listed = ListedFile(pdf, (page,))
    result = FileResult(pdf, unconfirmed=(UnconfirmedPage(2, (3,), UnconfirmedReason.NOT_FOUND),),
                        out_of_range=((page, 1),))
    for obj in (page, listed, _issue(ListIssueKind.INVALID), result):
        assert pickle.loads(pickle.dumps(obj)) == obj
        with pytest.raises(FrozenInstanceError):
            setattr(obj, fields(obj)[0].name, None)
    assert not listed.whole and listed.whole_lines == ()
