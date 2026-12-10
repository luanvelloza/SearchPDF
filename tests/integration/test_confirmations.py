"""Questions before the long steps (012 US4: research R9, contracts/events.md §4).

"No" to the cloud question counts as --skip-cloud; "no" to the OCR question of the fill counts
as --dry-run. The CLI always answers "yes" without writing anything (covered by the golden
test).
"""

from __future__ import annotations

import dataclasses
from datetime import datetime
from pathlib import Path

import pytest

import spdf.discovery.listing as listing
import spdf.discovery.scanner as scanner
import spdf.extraction.ocr.registry as registry
import spdf.search.worker as worker
from spdf.search import build_list_plan, read_list, run_extract, run_extract_list, run_fill, run_find
from spdf.shared import (
    ExtractOptions,
    FailureReason,
    FillOptions,
    FindOptions,
    ListenerError,
    Verbosity,
)
from spdf.shared.events import (
    CloudFilesFound,
    ConfirmCloudDownload,
    ConfirmOcr,
    FillFinished,
    Phase,
    ProcessingStarted,
    RunControl,
    RunFinished,
)
from tests.conftest import run_dirs
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.listeners import RecordingListener, check_summary_from_events
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

STARTED = datetime(2026, 12, 9, 9, 30)
NO_CLOUD = {"confirm_cloud_download": False}
NO_OCR = {"confirm_ocr": False}


@pytest.fixture
def cloud(monkeypatch):
    """Every PDF is only in the cloud (OneDrive)."""
    monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: True)
    monkeypatch.setattr(listing, "is_cloud_only", lambda attributes: True)


@pytest.fixture
def engine(monkeypatch):
    shared = FakeEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: shared)})
    worker._engine.cache_clear()
    yield shared
    worker._engine.cache_clear()


@pytest.fixture
def scanned(tmp_path: Path) -> Path:
    root = tmp_path / "RH"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 4)
    make_scanned_pdf(root / "b.pdf", [scanned_receipt()] * 3)
    return root


def _extract(root: Path, out: Path, **kwargs) -> ExtractOptions:
    return ExtractOptions(target="maria jose", input_dir=root, output_dir=out,
                          started_at=STARTED, workers=1, verbosity=Verbosity.QUIET, **kwargs)


def _same_as_skip_cloud(declined, skipped) -> None:
    assert declined.exit_code() == skipped.exit_code() == 3
    assert declined.failures == skipped.failures
    assert {f.reason for f in declined.failures} == {FailureReason.CLOUD_SKIPPED}
    assert declined.files_verified == skipped.files_verified == 0


def _cloud_question(listener: RecordingListener, count: int) -> None:
    kinds = listener.kinds()
    at = kinds.index("cloud_files_found")
    assert kinds[at + 1] == "confirm_cloud_download"  # right after the warning
    [question] = listener.of(ConfirmCloudDownload)
    [found] = listener.of(CloudFilesFound)
    assert question.count == found.count == count and question.bytes == found.bytes > 0


# -- the cloud question (SC-006) ----------------------------------------------------------------
def test_extract_no_to_the_cloud_is_skip_cloud(cloud, clean_tree, tmp_path):
    listener = RecordingListener(answers=NO_CLOUD)
    declined = run_extract(_extract(clean_tree.root, tmp_path / "a"), listener)
    skipped = run_extract(_extract(clean_tree.root, tmp_path / "b", skip_cloud=True))
    _same_as_skip_cloud(declined, skipped)
    _cloud_question(listener, 3)
    assert listener.of(RunFinished)[0].skip_cloud is True
    files_a = sorted(p.name for run in run_dirs(tmp_path / "a") for p in run.iterdir())
    files_b = sorted(p.name for run in run_dirs(tmp_path / "b") for p in run.iterdir())
    assert files_a == files_b
    check_summary_from_events(listener.items)


def test_find_no_to_the_cloud_is_skip_cloud(cloud, clean_tree):
    options = FindOptions(target="maria jose", input_dir=clean_tree.root, workers=1,
                          verbosity=Verbosity.QUIET)
    listener = RecordingListener(answers=NO_CLOUD)
    declined = run_find(options, listener)
    skipped = run_find(dataclasses.replace(options, skip_cloud=True))
    _same_as_skip_cloud(declined, skipped)
    _cloud_question(listener, 3)
    assert listener.of(RunFinished)[0].skip_cloud is True


def test_list_no_to_the_cloud_is_skip_cloud(clean_tree, tmp_path, monkeypatch, run_spdf):
    lista = tmp_path / "lista.csv"
    run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", str(lista))
    monkeypatch.setattr(listing, "is_cloud_only", lambda attributes: True)
    plan = build_list_plan(read_list(lista))
    options = _extract(tmp_path, tmp_path / "a", from_csv=lista, mode_source="list")
    listener = RecordingListener(answers=NO_CLOUD)
    declined = run_extract_list(options, plan, listener)
    skipped = run_extract_list(dataclasses.replace(options, output_dir=tmp_path / "b",
                                                   skip_cloud=True), plan)
    _same_as_skip_cloud(declined, skipped)
    _cloud_question(listener, 2)
    assert listener.of(RunFinished)[0].skip_cloud is True


def test_fill_no_to_the_cloud_is_skip_cloud(cloud, engine, scanned):
    options = FillOptions(input_dir=scanned, ocr_engine="fake", workers=1,
                          verbosity=Verbosity.QUIET)
    listener = RecordingListener(answers=NO_CLOUD)
    declined = run_fill(options, listener)
    skipped = run_fill(dataclasses.replace(options, skip_cloud=True))
    assert declined.exit_code() == skipped.exit_code()
    assert declined.failures == skipped.failures
    _cloud_question(listener, 2)
    assert listener.of(FillFinished)[0].skip_cloud is True
    assert not engine.calls


def test_no_cloud_question_with_skip_cloud_or_without_cloud(cloud, clean_tree, tmp_path,
                                                            monkeypatch):
    listener = RecordingListener()
    run_extract(_extract(clean_tree.root, tmp_path / "a", skip_cloud=True), listener)
    assert listener.of(CloudFilesFound) and not listener.of(ConfirmCloudDownload)
    monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: False)
    listener = RecordingListener()
    run_extract(_extract(clean_tree.root, tmp_path / "b"), listener)
    assert not listener.of(CloudFilesFound) and not listener.of(ConfirmCloudDownload)


def test_yes_to_the_cloud_downloads(cloud, clean_tree, tmp_path):
    listener = RecordingListener()  # answers True
    report = run_extract(_extract(clean_tree.root, tmp_path / "a"), listener)
    assert report.exit_code() == 0 and report.files_verified == 3
    assert listener.of(RunFinished)[0].skip_cloud is False


def test_cancel_during_the_cloud_question(cloud, clean_tree, tmp_path):
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=("confirm_cloud_download", 1))
    report = run_extract(_extract(clean_tree.root, tmp_path / "a"), listener, control)
    assert report.interrupted and report.exit_code() == 3
    assert [f.reason for f in report.failures] == [FailureReason.INTERRUPTED] * 3
    assert "file_finished" not in listener.kinds()


# -- the OCR question of the fill ---------------------------------------------------------------
def _fill(root: Path, **kwargs) -> FillOptions:
    return FillOptions(input_dir=root, ocr_engine="fake", workers=1, verbosity=Verbosity.QUIET,
                       **kwargs)


def test_fill_no_to_the_ocr_is_dry_run(engine, scanned, isolated_ocr_cache):
    listener = RecordingListener(answers=NO_OCR)
    declined = run_fill(_fill(scanned), listener)
    sample_calls = len(engine.calls)
    assert sample_calls == 2  # the sample (2 pages with one process) was read and kept
    assert declined.dry_run and declined.declined
    kinds = listener.kinds()
    assert kinds[kinds.index("time_estimated") + 1] == "confirm_ocr"
    assert [i.phase for i in listener.of(ProcessingStarted)] == [Phase.SURVEY, Phase.SAMPLE]
    [question] = listener.of(ConfirmOcr)
    assert question.pages == 5  # 7 pages to read, 2 in the sample
    assert question.bytes == declined.estimate.bytes_estimated > 0
    assert question.seconds == declined.estimate.seconds_estimated
    check_summary_from_events(listener.items)


def test_declined_fill_matches_dry_run(engine, tmp_path):
    """The same run with --dry-run gives the same report (apart from declined)."""
    def tree(name: str) -> Path:
        root = tmp_path / name
        make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 4)
        return root

    declined = run_fill(_fill(tree("x")), RecordingListener(answers=NO_OCR))
    dry = run_fill(_fill(tree("y"), dry_run=True))
    assert declined.exit_code() == dry.exit_code() == 0
    assert declined.pages_done == dry.pages_done == 2
    # measured times, and the cache size (the first run kept its sample in the same cache)
    varies = {"seconds_per_page": None, "seconds_estimated": None, "usage_bytes": 0}
    assert (dataclasses.replace(declined.estimate, **varies)
            == dataclasses.replace(dry.estimate, **varies))
    assert declined.declined and not dry.declined and dry.dry_run


def test_no_ocr_question_with_dry_run_or_nothing_left(engine, tmp_path):
    root = tmp_path / "um"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 2)  # all in the sample
    listener = RecordingListener()
    run_fill(_fill(root), listener)
    assert not listener.of(ConfirmOcr)
    root = tmp_path / "dois"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 5)
    listener = RecordingListener()
    run_fill(_fill(root, dry_run=True), listener)
    assert not listener.of(ConfirmOcr)


def test_yes_to_the_ocr_reads_the_rest(engine, scanned):
    listener = RecordingListener()
    report = run_fill(_fill(scanned), listener)
    assert len(engine.calls) == 7 and report.pages_done == 7
    assert not report.dry_run and not report.declined


def test_cancel_during_the_ocr_question(engine, scanned):
    control = RunControl()
    listener = RecordingListener(control=control, cancel_on=("confirm_ocr", 1))
    report = run_fill(_fill(scanned), listener, control)
    assert len(engine.calls) == 2  # only the sample
    assert report.interrupted and report.exit_code() == 3
    assert {f.reason for f in report.failures} == {FailureReason.INTERRUPTED}
    kinds = listener.kinds()
    assert kinds[-2:] == ["stopping", "fill_finished"]
    assert [i.phase for i in listener.of(ProcessingStarted)] == [Phase.SURVEY, Phase.SAMPLE]


# -- a listener that fails in the question (T029) -------------------------------------------
def test_a_failure_in_ask_stops_the_run(cloud, clean_tree, tmp_path):
    listener = RecordingListener(fail_on=("confirm_cloud_download", RuntimeError("x")))
    with pytest.raises(ListenerError) as caught:
        run_extract(_extract(clean_tree.root, tmp_path / "a"), listener)
    assert caught.value.report.interrupted
    assert "file_finished" not in listener.kinds()
