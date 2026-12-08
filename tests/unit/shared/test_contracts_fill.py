"""Contracts of spdf ocr (011 data-model): FillOptions, FillReport, cache results."""

import pickle
from dataclasses import MISSING, FrozenInstanceError, fields
from datetime import timedelta
from pathlib import Path, PurePath

import pytest

from spdf.shared import (
    CacheStats,
    ClearResult,
    EngineUsage,
    ExtractOptions,
    FailureReason,
    FileFailure,
    FillEstimate,
    FillFileResult,
    FillOptions,
    FillReport,
    FillTask,
    OcrPageFailure,
    PdfFile,
    SurveyResult,
)


def _defaults(cls):
    return {f.name: (f.default if f.default is not MISSING else MISSING) for f in fields(cls)}


def test_fill_options_share_names_and_defaults_with_extract():
    extract, fill = _defaults(ExtractOptions), _defaults(FillOptions)
    common = set(extract) & set(fill)
    assert {"input_dir", "recursive", "include", "exclude", "skip_cloud", "workers", "verbosity",
            "log_file", "ocr_engine", "ocr_min_chars", "ocr_dpi", "ocr_force", "use_cache",
            "ocr_rotate", "ocr_engine_source", "ocr_cache_limit", "config_warnings",
            "dry_run"} <= common
    differ = {name for name in common if fill[name] != extract[name]}
    assert differ == {"ocr", "ocr_source"}  # always on in fill; "fill" only for the log
    assert fill["ocr"] is True and fill["ocr_source"] == "fill" and fill["dry_run"] is False


def test_fill_options_have_no_term_or_output_fields():
    names = {f.name for f in fields(FillOptions)}
    assert not names & {"target", "mode", "output_dir", "fuzzy", "per_page", "csv_path"}


def _report(**kw) -> FillReport:
    base = dict(estimate=None, files_found=2, elapsed=timedelta(seconds=1),
                cache_after=CacheStats(Path("c.sqlite3"), 0, 0, 1 << 30))
    base.update(kw)
    return FillReport(**base)


def test_fill_report_exit_codes():
    assert _report().exit_code() == 0
    assert _report(files_found=0).exit_code() == 1
    failure = FileFailure(PurePath("a.pdf"), FailureReason.PASSWORD)
    assert _report(failures=(failure,)).exit_code() == 3
    ocr = OcrPageFailure(PurePath("a.pdf"), 2, "erro")
    assert _report(ocr_failures=(ocr,)).exit_code() == 3
    assert _report(interrupted=True).exit_code() == 3


def test_cache_stats_engines_default_empty():
    assert CacheStats(Path("c"), 0, 0, 1).engines == ()


def test_new_contracts_are_frozen_and_picklable(tmp_path: Path):
    pdf = PdfFile(tmp_path / "a.pdf", PurePath("a.pdf"), 10)
    values = [
        EngineUsage("windows", 3, 300, 450),
        ClearResult("rapidocr", 4, 1000, True),
        SurveyResult(pdf, 5, (1, 3), 1, 2),
        FillTask(pdf, (1, 3)),
        FillFileResult(pdf, pages_done=2, ocr_seconds=0.5, text_bytes=40),
        FillEstimate(files=1, pages_total=5, pages_to_read=2, pages_stored=1, pages_redo=0,
                     pages_not_needed=2, bytes_estimated=100, limit_bytes=1000, usage_bytes=0,
                     fits=True, bytes_to_evict=0),
    ]
    for value in values:
        assert pickle.loads(pickle.dumps(value)) == value
        with pytest.raises(FrozenInstanceError):
            setattr(value, fields(value)[0].name, None)
