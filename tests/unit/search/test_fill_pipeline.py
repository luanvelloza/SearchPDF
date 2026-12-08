"""Pipeline of `spdf ocr fill` (specs/011-ocr-command, research R1 and R4-R8)."""

import dataclasses
import sqlite3
from datetime import timedelta
from pathlib import Path, PurePath

import pytest

import spdf.search.fill_pipeline as fp
import spdf.search.pipeline_common as common
import spdf.search.worker as worker
from spdf.extraction import OcrCache, default_cache_dir
from spdf.search.fill_pipeline import (
    DEFAULT_FILE_FACTOR,
    DEFAULT_PAGE_BYTES,
    FillCapacityError,
    FillUsageError,
    check_capacity,
    estimate_time,
    estimate_volume,
    run_fill,
    sample_tasks,
)
from spdf.shared import (
    FailureReason,
    FillFileResult,
    FillOptions,
    PdfFile,
    SurveyResult,
    Verbosity,
)
from tests.conftest import snapshot
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import filler, make_scanned_pdf, make_text_pdf, scanned_receipt


def _pdf(name: str) -> PdfFile:
    return PdfFile(Path(name), PurePath(name), 1)


# -- pure functions -------------------------------------------------------------------------
def test_estimate_volume_uses_the_cache_when_it_has_enough_pages():
    assert estimate_volume(10, (1000, 60), file_size=3000, text_bytes=2000,
                           cached_pages=60) == 15000
    assert estimate_volume(10, (1000, 49), file_size=3000, text_bytes=2000,
                           cached_pages=60) == int(10 * DEFAULT_PAGE_BYTES * 1.5)
    assert estimate_volume(10, (1000, 60), file_size=3000, text_bytes=2000,
                           cached_pages=49) == int(10 * 1000 * DEFAULT_FILE_FACTOR)
    assert estimate_volume(0, (0, 0), 0, 0, 0) == 0


def test_check_capacity_uses_90_percent_of_the_cap():
    assert check_capacity(901, limit=1000, usage=0) == (False, 0)
    assert check_capacity(900, limit=1000, usage=0) == (True, 0)
    assert check_capacity(500, limit=1000, usage=600) == (True, 200)
    assert check_capacity(500, limit=1000, usage=400) == (True, 0)


def test_sample_tasks_spreads_the_sample_over_pdfs():
    a = SurveyResult(_pdf("a.pdf"), 3, (1, 2, 3))
    b = SurveyResult(_pdf("b.pdf"), 2, (1, 2))
    empty = SurveyResult(_pdf("t.pdf"), 2, (), not_needed=2)
    sample, rest = sample_tasks([a, empty, b], workers=1)
    assert [(t.file.relative_path.name, t.pages) for t in sample] == [("a.pdf", (1,)),
                                                                      ("b.pdf", (1,))]
    assert [(t.file.relative_path.name, t.pages) for t in rest] == [("a.pdf", (2, 3)),
                                                                    ("b.pdf", (2,))]
    sample, rest = sample_tasks([a, b], workers=8)
    assert sum(len(t.pages) for t in sample) == 5 and rest == []
    big = SurveyResult(_pdf("c.pdf"), 40, tuple(range(1, 41)))
    sample, rest = sample_tasks([big], workers=20)
    assert sample[0].pages == tuple(range(1, 17)) and rest[0].pages == tuple(range(17, 41))


def test_estimate_time_is_the_average_times_the_rest_by_workers():
    results = [FillFileResult(_pdf("a.pdf"), pages_done=2, ocr_seconds=3.0),
               FillFileResult(_pdf("b.pdf"), pages_done=1, ocr_seconds=3.0)]
    assert estimate_time(results, remaining_pages=10, workers=2) == (2.0, 10.0)
    assert estimate_time([], remaining_pages=10, workers=2) == (None, None)


# -- run_fill with the fake engine ----------------------------------------------------------
@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setattr(worker, "_engine", lambda name: fake)
    monkeypatch.setattr(common, "validate_ocr", lambda options: options.workers)
    return fake


@pytest.fixture
def tree(tmp_path) -> Path:
    root = tmp_path / "RH"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 3)
    make_scanned_pdf(root / "sub" / "b.pdf", [scanned_receipt("JOÃO PEREIRA")] * 2)
    make_text_pdf(root / "t.pdf", [filler(1), filler(2)])
    return root


def _options(root: Path, **changes) -> FillOptions:
    base = FillOptions(input_dir=root, workers=1, ocr_engine="fake", ocr_rotate="none",
                       verbosity=Verbosity.QUIET)
    return dataclasses.replace(base, **changes)


def test_fill_reads_each_page_once_and_counts(tree, engine):
    report = run_fill(_options(tree))
    assert len(engine.calls) == 5                      # the sample is not read again
    est = report.estimate
    assert (est.files, est.pages_total, est.pages_to_read, est.pages_stored,
            est.pages_not_needed, est.pages_redo) == (3, 7, 5, 0, 2, 0)
    assert est.sample_pages == 2 and est.seconds_per_page is not None
    assert (report.pages_done, report.pages_stored, report.exit_code()) == (5, 0, 0)
    assert report.cache_after.pages == 5 and report.engine == "fake"
    again = run_fill(_options(tree))                   # SC-002: only the survey
    assert len(engine.calls) == 5
    assert again.estimate.pages_to_read == 0 and again.estimate.pages_stored == 5
    assert again.estimate.sample_pages == 0 and again.exit_code() == 0


def test_no_cache_reads_everything_again(tree, engine):
    run_fill(_options(tree))
    report = run_fill(_options(tree, use_cache=False))
    assert len(engine.calls) == 10
    assert (report.estimate.pages_to_read, report.estimate.pages_redo,
            report.estimate.pages_stored) == (5, 5, 0)
    assert report.pages_done == 5


def test_dry_run_reads_only_the_sample_and_keeps_it(tree, engine):
    report = run_fill(_options(tree, dry_run=True))
    assert report.dry_run and len(engine.calls) == 2 == report.pages_done
    assert report.estimate.seconds_estimated is not None and report.exit_code() == 0
    report = run_fill(_options(tree))
    assert len(engine.calls) == 5 and report.estimate.pages_stored == 2


def test_nothing_to_read_and_no_pdf(tmp_path, engine):
    root = tmp_path / "textos"
    make_text_pdf(root / "t.pdf", [filler(1)])
    report = run_fill(_options(root))
    assert report.estimate.pages_to_read == 0 and report.estimate.sample_pages == 0
    assert report.exit_code() == 0 and engine.calls == []
    (tmp_path / "vazia").mkdir()
    report = run_fill(_options(tmp_path / "vazia"))
    assert report.estimate is None and report.exit_code() == 1


def test_ocr_failure_is_exit_3(tree, monkeypatch):
    monkeypatch.setattr(worker, "_engine", lambda name: FakeEngine(fail=True))
    monkeypatch.setattr(common, "validate_ocr", lambda options: options.workers)
    report = run_fill(_options(tree))
    assert len(report.ocr_failures) == 5 and report.pages_done == 0
    assert report.exit_code() == 3


def test_refuses_above_the_cap_before_any_ocr(tree, engine, monkeypatch):
    monkeypatch.setattr(fp, "DEFAULT_PAGE_BYTES", 1 << 30)
    with pytest.raises(FillCapacityError) as caught:
        run_fill(_options(tree))
    message = str(caught.value)
    assert "90%" in message and "spdf config set ocr.cache_max" in message
    assert caught.value.estimate.fits is False and engine.calls == []


def test_ctrl_c_keeps_what_was_read_and_the_next_run_reads_the_rest(tree, engine, monkeypatch):
    calls = []
    real = fp.fill_file

    def interrupt_on_the_fourth(task, settings):
        calls.append(task)
        if len(calls) == 4:
            raise KeyboardInterrupt
        return real(task, settings)

    monkeypatch.setattr(fp, "fill_file", interrupt_on_the_fourth)
    report = run_fill(_options(tree))
    assert report.interrupted and report.exit_code() == 3
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED]
    done = len(engine.calls)
    assert report.pages_done == done == 4
    monkeypatch.setattr(fp, "fill_file", real)
    report = run_fill(_options(tree))
    assert len(engine.calls) == 5 and report.estimate.pages_to_read == 1    # SC-003


def test_ctrl_c_in_the_survey_reads_nothing(tree, engine, monkeypatch):
    calls = []
    real = fp.survey_file

    def interrupt_on_the_second(pdf_file, settings):
        calls.append(pdf_file)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(pdf_file, settings)

    monkeypatch.setattr(fp, "survey_file", interrupt_on_the_second)
    report = run_fill(_options(tree))
    assert report.interrupted and report.interrupted_in_survey and report.exit_code() == 3
    assert report.estimate.files == 1 and engine.calls == []


def test_pages_of_this_fill_evicted_at_the_end_are_reported(tree, engine, monkeypatch):
    monkeypatch.setattr(fp, "estimate_volume", lambda *args, **kwargs: 0)
    report = run_fill(_options(tree, ocr_cache_limit=1))
    assert report.evicted_from_run == 5


def test_nothing_is_written_outside_the_cache_and_the_log(tree, engine, tmp_path, monkeypatch):
    work = tmp_path / "trabalho"
    work.mkdir()
    monkeypatch.chdir(work)
    before = snapshot(tree)
    log_file = tmp_path / "logs" / "fill.log"
    run_fill(_options(tree, log_file=log_file))
    assert snapshot(tree) == before and list(work.iterdir()) == []
    text = log_file.read_text(encoding="utf-8")
    for line in ("start fill", "survey a.pdf pages=3 to_read=3 stored=0", "fill a.pdf done=",
                 "estimate pages_to_read=5", "end exit_code=0"):
        assert line in text, line


def test_an_unusable_cache_is_a_usage_error_before_the_survey(tree, engine, monkeypatch):
    def locked(self):
        raise sqlite3.OperationalError("database is locked")

    surveyed = []
    monkeypatch.setattr(OcrCache, "initialize", locked)
    monkeypatch.setattr(fp, "survey_file", lambda *args: surveyed.append(args))
    with pytest.raises(FillUsageError) as caught:
        run_fill(_options(tree))
    assert "O texto guardado não pode ser usado agora: database is locked" in str(caught.value)
    assert str(default_cache_dir()) in str(caught.value)
    assert surveyed == [] and engine.calls == []


def test_report_elapsed_is_a_timedelta(tree, engine):
    assert isinstance(run_fill(_options(tree)).elapsed, timedelta)
