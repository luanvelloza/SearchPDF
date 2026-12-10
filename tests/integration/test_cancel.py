"""Stopping a run without Ctrl+C (012 US3: contracts/events.md §5, T027 and T028).

A stop request (``RunControl.cancel``) has the effect of Ctrl+C at the same point: with OCR,
the PDF being read stops after the current page, without matches (no partial PDF), and the next
run finds the pages read so far in the OCR cache; without OCR, the current file finishes.
"""

from __future__ import annotations

import dataclasses
import multiprocessing
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest

import spdf.extraction.ocr.registry as registry
import spdf.search.pipeline_common as pipeline
import spdf.search.worker as worker
from spdf.search import run_extract, run_fill
from spdf.shared import ExtractOptions, FailureReason, FillOptions, Verbosity
from spdf.shared.events import (
    FileFinished,
    PageProgress,
    ProcessingFinished,
    ProcessingStarted,
    RunControl,
    RunFinished,
    Stopping,
    StopReason,
)
from tests.conftest import run_dirs
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.listeners import RecordingListener, check_summary_from_events
from tests.pdf_factory import filler, make_scanned_pdf, make_text_pdf, maria, scanned_receipt

STARTED = datetime(2026, 12, 9, 9, 30)


@pytest.fixture
def engine(monkeypatch):
    """One fake engine for every run of the test, to count its calls; every page message
    goes out (no 0.25 s spacing), so the test can stop at a given page."""
    shared = FakeEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: shared)})
    monkeypatch.setattr(worker, "PROGRESS_EVERY", 0)
    worker._engine.cache_clear()
    yield shared
    worker._engine.cache_clear()


@pytest.fixture
def six_pages(tmp_path: Path) -> Path:
    root = tmp_path / "RH"
    make_scanned_pdf(root / "seis.pdf", [scanned_receipt()] * 6)
    return root


def _extract(root: Path, out: Path, **kwargs) -> ExtractOptions:
    return ExtractOptions(target="maria jose", input_dir=root, output_dir=out,
                          started_at=STARTED, workers=1, verbosity=Verbosity.QUIET, **kwargs)


def _at_page(n: int):
    return lambda item: isinstance(item, PageProgress) and item.page == n


def _stopping_once_before_the_end(listener: RecordingListener) -> None:
    kinds = listener.kinds()
    assert kinds.count("stopping") == 1
    assert kinds.index("stopping") < len(kinds) - 1 - kinds[::-1].index("processing_finished")


# -- T027: one process ----------------------------------------------------------------------
def test_cancel_in_the_middle_of_a_pdf_with_ocr(engine, six_pages, tmp_path):
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=_at_page(3))
    report = run_extract(_extract(six_pages, tmp_path / "out", ocr=True, ocr_engine="fake"),
                         listener, control)
    assert len(engine.calls) == 3  # pages 4 to 6 were never read
    [failure] = report.failures
    assert failure.reason is FailureReason.INTERRUPTED and failure.detail == ""
    assert report.interrupted and report.exit_code() == 3 and not report.matches
    assert not list((tmp_path / "out").rglob("*.pdf"))  # no partial PDF
    _stopping_once_before_the_end(listener)
    assert listener.of(Stopping)[0].reason is StopReason.CANCEL
    check_summary_from_events(listener.items)

    # SC-005b: the next run reads only what was missing
    again = run_extract(_extract(six_pages, tmp_path / "out2", ocr=True, ocr_engine="fake"))
    assert len(engine.calls) == 6
    assert again.exit_code() == 0 and len(again.matches) == 6


def test_cancel_in_the_middle_of_a_fill(engine, six_pages):
    """The sample reads pages 1-2; the fill stops after page 3; the next fill reads 4-6."""
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=_at_page(3))
    options = FillOptions(input_dir=six_pages, ocr_engine="fake", workers=1,
                          verbosity=Verbosity.QUIET)
    report = run_fill(options, listener, control)
    assert len(engine.calls) == 3
    assert report.interrupted and report.exit_code() == 3 and report.pages_done == 3
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED]
    _stopping_once_before_the_end(listener)
    check_summary_from_events(listener.items)

    again = run_fill(options)
    assert len(engine.calls) == 6 and again.exit_code() == 0 and again.pages_done == 3


def test_without_ocr_the_current_file_finishes(clean_tree, tmp_path):
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=("file_finished", 1))
    report = run_extract(_extract(clean_tree.root, tmp_path / "out"), listener, control)
    assert len(listener.of(FileFinished)) == 1  # no other file started
    assert report.files_verified == 1
    assert len([f for f in report.failures if f.reason is FailureReason.INTERRUPTED]) == 2
    assert report.exit_code() == 3
    _stopping_once_before_the_end(listener)


class _Insistent(RecordingListener):
    """Asks to stop three times, then Ctrl+C arrives on the next event."""

    def __init__(self, control: RunControl) -> None:
        super().__init__()
        self.control = control
        self.raised = False

    def notify(self, event) -> None:
        super().notify(event)
        if isinstance(event, FileFinished):
            for _ in range(3):
                self.control.cancel()
        elif self.control.cancelled and not self.raised:
            self.raised = True
            raise KeyboardInterrupt


def test_repeated_requests_and_ctrl_c_give_one_summary(clean_tree, tmp_path):
    control = RunControl()
    listener = _Insistent(control)
    report = run_extract(_extract(clean_tree.root, tmp_path / "out"), listener, control)
    assert listener.raised
    assert len(listener.of(RunFinished)) == 1 and listener.items[-1].kind == "run_finished"
    assert control.reason is StopReason.CANCEL  # the first request is the one that counts
    assert report.interrupted and report.exit_code() == 3


def test_cancel_before_any_pdf_starts(clean_tree, tmp_path):
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=("processing_started", 1))
    report = run_extract(_extract(clean_tree.root, tmp_path / "out"), listener, control)
    assert not listener.of(FileFinished)
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED] * 3
    assert report.exit_code() == 3
    assert listener.kinds()[-3:] == ["stopping", "processing_finished", "run_finished"]


def test_cancel_during_discovery(clean_tree, tmp_path, monkeypatch):
    control = RunControl()
    real = pipeline.discover

    def slow_discover(*args, **kwargs):
        for count, pdf_file in enumerate(real(*args, **kwargs), 1):
            yield pdf_file
            if count == 2:
                control.cancel()  # the button, while the folders are still being read

    monkeypatch.setattr(pipeline, "discover", slow_discover)
    report = run_extract(_extract(clean_tree.root, tmp_path / "out"), RecordingListener(),
                         control)
    assert report.files_found == 2
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED] * 2
    assert report.exit_code() == 3


def test_cancel_after_the_end_does_nothing(clean_tree, tmp_path):
    control = RunControl()
    report = run_extract(_extract(clean_tree.root, tmp_path / "out"), RecordingListener(),
                         control)
    control.cancel()
    assert not report.interrupted and report.exit_code() == 0


def test_same_result_as_ctrl_c_at_the_same_point(clean_tree, tmp_path, monkeypatch):
    """SC-005: the same files, report lines and exit code as Ctrl+C after the first PDF."""
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=("file_finished", 1))
    cancelled = run_extract(_extract(clean_tree.root, tmp_path / "a"), listener, control)

    real = pipeline.process_file
    calls = {"n": 0}

    def ctrl_c_on_second(*args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(*args)

    monkeypatch.setattr(pipeline, "process_file", ctrl_c_on_second)
    interrupted = run_extract(_extract(clean_tree.root, tmp_path / "b"))

    assert cancelled.exit_code() == interrupted.exit_code() == 3
    assert cancelled.failures == interrupted.failures
    [run_a], [run_b] = run_dirs(tmp_path / "a"), run_dirs(tmp_path / "b")
    files = sorted(p.name for p in run_a.iterdir())
    assert files == sorted(p.name for p in run_b.iterdir())
    csv_a = (run_a / "relatorio.csv").read_text(encoding="utf-8-sig")
    csv_b = (run_b / "relatorio.csv").read_text(encoding="utf-8-sig")
    assert csv_a.replace(str(tmp_path / "a"), "") == csv_b.replace(str(tmp_path / "b"), "")


# -- T028: several processes ----------------------------------------------------------------
@pytest.fixture
def many_pdfs(tmp_path: Path) -> Path:
    """60 PDFs of 40 text pages: long enough for a stop in the middle of the batch."""
    root = tmp_path / "lote"
    first = make_text_pdf(root / "doc-00.pdf", [maria(1)] + [filler(n) for n in range(2, 41)])
    for n in range(1, 60):
        shutil.copyfile(first, root / f"doc-{n:02d}.pdf")
    return root


class _TimedListener(RecordingListener):
    """Asks to stop from another thread, shortly after the first PDF finishes."""

    def __init__(self, control: RunControl) -> None:
        super().__init__()
        self.control = control
        self.requested_at: float | None = None
        self.stopping_at: float | None = None

    def _cancel(self) -> None:
        self.requested_at = time.monotonic()
        self.control.cancel()

    def notify(self, event) -> None:
        super().notify(event)
        if isinstance(event, FileFinished) and self.requested_at is None and not hasattr(
                self, "_timer"):
            self._timer = threading.Timer(0.05, self._cancel)
            self._timer.start()
        if isinstance(event, Stopping):
            self.stopping_at = time.monotonic()


def test_cancel_from_another_thread_with_several_processes(many_pdfs, tmp_path):
    control = RunControl()
    listener = _TimedListener(control)
    options = ExtractOptions(target="maria jose", input_dir=many_pdfs,
                             output_dir=tmp_path / "out", started_at=STARTED, workers=2,
                             verbosity=Verbosity.QUIET)
    report = run_extract(options, listener, control)
    returned_at = time.monotonic()
    assert listener.requested_at is not None
    assert report.interrupted and report.exit_code() == 3
    assert any(f.reason is FailureReason.INTERRUPTED for f in report.failures)
    assert listener.stopping_at is not None
    assert listener.stopping_at - listener.requested_at <= 1.0
    assert returned_at - listener.requested_at <= 5.0
    assert multiprocessing.active_children() == []
    kinds = listener.kinds()
    assert kinds[-1] == "run_finished" and kinds.count("stopping") == 1
    assert isinstance(listener.items[1], ProcessingStarted)
    assert isinstance(listener.items[-2], ProcessingFinished)
    check_summary_from_events(listener.items)


def test_a_worker_killed_by_ctrl_c_does_not_crash_the_run(clean_tree, tmp_path, monkeypatch):
    """Windows sends Ctrl+C to every process of the console: a worker still starting dies of
    it. After the stop request, that is part of the stop (no BrokenProcessPool traceback)."""
    from tests.worker_helpers import die_after

    monkeypatch.setattr(pipeline, "process_file", die_after)
    control = RunControl()
    threading.Timer(0.05, lambda: control.cancel(StopReason.INTERRUPT)).start()
    options = dataclasses.replace(_extract(clean_tree.root, tmp_path / "out"), workers=2)
    report = run_extract(options, RecordingListener(), control)
    assert report.interrupted and report.exit_code() == 3
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED] * 3
    assert multiprocessing.active_children() == []


def test_a_worker_that_dies_without_a_request_is_still_an_error(clean_tree, tmp_path,
                                                                 monkeypatch):
    from concurrent.futures.process import BrokenProcessPool

    from tests.worker_helpers import die_after

    monkeypatch.setattr(pipeline, "process_file", die_after)
    options = dataclasses.replace(_extract(clean_tree.root, tmp_path / "out"), workers=2)
    with pytest.raises(BrokenProcessPool):
        run_extract(options, RecordingListener())
