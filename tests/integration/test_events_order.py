"""The events of a run, in order (012 US2: contracts/events.md §2, T021 and T022).

The runs go through the CLI in this process, with ``-w 1`` (the fake OCR engine reaches the
code that runs) and a TeeListener around the terminal's ConsoleListener: the test sees the
events and the exit code of the same run.
"""

from __future__ import annotations

import dataclasses
import re
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

import spdf.discovery.scanner as scanner
import spdf.extraction.ocr.registry as registry
from spdf.cli import app
from spdf.search import run_extract, run_find
from spdf.shared import ExtractOptions, FindOptions, GuardViolation, Verbosity
from spdf.shared.events import (
    FileFinished,
    FillFileFinished,
    PageProgress,
    Phase,
    ProcessingStarted,
    RunFinished,
    event_from_json,
    event_to_json,
)
from tests.conftest import needs_windows_ocr
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.listeners import RecordingListener, check_summary_from_events, install_tee
from tests.pdf_factory import filler, make_scanned_pdf, make_text_pdf, maria, scanned_receipt

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

RUN = (r"run_started (cloud_files_found (confirm_cloud_download )?)?processing_started "
       r"((page_progress )*file_finished )*(page_progress )*(stopping )?"
       r"processing_finished run_finished")
STEP = r"processing_started ((page_progress )*fill_file_finished )*(page_progress )*processing_finished "
FILL = (r"run_started (cloud_files_found (confirm_cloud_download )?)?"
        r"(processing_started (survey_finished )*processing_finished "
        rf"(fill_estimated ({STEP}(time_estimated (confirm_ocr )?({STEP})?)?)?)?)?"
        r"(stopping )?fill_finished")


def _matches(pattern: str, kinds: list[str]) -> bool:
    return re.fullmatch(pattern, " ".join(kinds)) is not None


@pytest.fixture
def fake_ocr(monkeypatch):
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


@pytest.fixture
def scanned(tmp_path: Path) -> Path:
    """Scanned PDFs (OCR on every page) and a text PDF; the name is on every scanned page."""
    root = tmp_path / "RH"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 3)
    make_scanned_pdf(root / "sub" / "b.pdf", [scanned_receipt()] * 2)
    make_text_pdf(root / "t.pdf", [maria(1), filler(2)])
    return root


@pytest.fixture
def cli(monkeypatch):
    """Runs the CLI; returns (exit code, the events of that run)."""
    tees = install_tee(monkeypatch)
    runner = CliRunner()

    def _run(*args: str):
        before = len(tees)
        result = runner.invoke(app, [*args, "-w", "1"])
        if result.exception is not None and not isinstance(result.exception, SystemExit):
            raise result.exception
        return result.exit_code, (tees[-1].items if len(tees) > before else [])

    return _run


def _check_common(code: int, items: list) -> None:
    check_summary_from_events(items)
    assert items[-1].exit_code == code  # the final event says the code of the CLI
    for item in items:
        assert event_from_json(event_to_json(item)) == item


# -- T021: order, counts and codes ------------------------------------------------------------
def test_extract_order(cli, clean_tree, tmp_path):
    code, items = cli("extract", "-t", "maria jose", "-i", str(clean_tree.root),
                      "-o", str(tmp_path / "out"))
    assert _matches(RUN, [i.kind for i in items]), [i.kind for i in items]
    started = items[1]
    assert isinstance(started, ProcessingStarted) and started.phase is Phase.FILES
    assert len([i for i in items if isinstance(i, FileFinished)]) == started.total == 3
    assert items[0].command == "extract" and items[0].input_dir == clean_tree.root
    _check_common(code, items)
    assert code == 0


def test_find_order_without_result(cli, clean_tree):
    code, items = cli("find", "-t", "fulano de tal", "-i", str(clean_tree.root))
    assert _matches(RUN, [i.kind for i in items])
    assert items[0].command == "find"
    _check_common(code, items)
    assert code == 1


def test_no_pdf_at_all(cli, fake_ocr, tmp_path):
    empty = tmp_path / "vazia"
    empty.mkdir()
    code, items = cli("extract", "-t", "maria jose", "-i", str(empty), "-o", str(tmp_path / "o"))
    assert [i.kind for i in items] == ["run_started", "processing_started",
                                       "processing_finished", "run_finished"]
    assert items[1].total == 0
    _check_common(code, items)
    code, items = cli("ocr", "fill", "-i", str(empty), "--ocr-engine", "fake")
    assert [i.kind for i in items] == ["run_started", "fill_finished"]  # events.md §2


def test_files_only_in_the_cloud(cli, clean_tree, tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: True)
    code, items = cli("find", "-t", "maria jose", "-i", str(clean_tree.root), "--skip-cloud")
    assert [i.kind for i in items][:3] == ["run_started", "cloud_files_found",
                                           "processing_started"]
    assert items[1].count == 3 and items[1].skip is True and items[2].total == 0
    _check_common(code, items)
    assert code == 3


def test_extract_from_csv_order(cli, clean_tree, tmp_path):
    lista = tmp_path / "lista.csv"
    cli("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", str(lista))
    code, items = cli("extract", "--from-csv", str(lista), "-o", str(tmp_path / "out"))
    assert _matches(RUN, [i.kind for i in items]), [i.kind for i in items]
    assert items[0].command == "extract_list" and items[0].input_dir == tmp_path
    _check_common(code, items)
    assert code == 0


def test_fill_order(cli, fake_ocr, scanned):
    code, items = cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake")
    kinds = [i.kind for i in items]
    assert _matches(FILL, kinds), kinds
    phases = [i.phase for i in items if isinstance(i, ProcessingStarted)]
    assert phases == [Phase.SURVEY, Phase.SAMPLE, Phase.FILL]
    assert items[0].command == "fill"
    _check_common(code, items)
    assert code == 0


def test_fill_dry_run_stops_after_the_time(cli, fake_ocr, scanned):
    code, items = cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake", "--dry-run")
    assert _matches(FILL, [i.kind for i in items])
    assert [i.phase for i in items if isinstance(i, ProcessingStarted)] == [Phase.SURVEY,
                                                                          Phase.SAMPLE]
    _check_common(code, items)


def test_a_refused_run_sends_nothing(clean_tree, tmp_path):
    """--log inside the input: refused when the log opens, before run_started."""
    listener = RecordingListener()
    options = ExtractOptions(target="maria jose", input_dir=clean_tree.root,
                             output_dir=tmp_path / "out", started_at=datetime.now(), workers=1,
                             log_file=clean_tree.root / "run.log")
    with pytest.raises(GuardViolation):
        run_extract(options, listener)
    assert listener.items == []


def test_output_refused_after_discovery_has_no_final_event(clean_tree):
    """The output folder is checked after discovery, as in 0.9.0 (events.md §1)."""
    listener = RecordingListener()
    options = ExtractOptions(target="maria jose", input_dir=clean_tree.root,
                             output_dir=clean_tree.root / "saida", started_at=datetime.now(),
                             workers=1)
    with pytest.raises(GuardViolation):
        run_extract(options, listener)
    assert "run_finished" not in listener.kinds() and listener.kinds()[0] == "run_started"


def _find_options(root: Path, workers: int) -> FindOptions:
    return FindOptions(target="maria jose", input_dir=root, workers=workers,
                       verbosity=Verbosity.QUIET)


def test_a_slow_listener_loses_nothing(clean_tree):
    quick = RecordingListener()
    report = run_find(_find_options(clean_tree.root, 2), quick)
    slow = RecordingListener(delay=0.05)
    slow_report = run_find(_find_options(clean_tree.root, 2), slow)
    assert _matches(RUN, slow.kinds())
    assert len(slow.of(FileFinished)) == len(quick.of(FileFinished)) == 3
    assert slow_report.matches == report.matches
    assert slow_report.files_verified == report.files_verified
    check_summary_from_events(slow.items)


def test_without_a_listener_nothing_is_written(clean_tree, capsys):
    options = dataclasses.replace(_find_options(clean_tree.root, 1),
                                  verbosity=Verbosity.VERBOSE)  # it would say a lot
    report = run_find(options)
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""
    listener = RecordingListener()
    with_listener = run_find(options, listener)
    capsys.readouterr()
    assert with_listener.matches == report.matches and with_listener.exit_code() == 0
    assert listener.of(RunFinished)[0].report.matches == report.matches



# -- T022: progress by page ---------------------------------------------------------------
def _progress_checks(items: list, finished_cls: type) -> dict:
    """No page_progress after its file finished; 1 <= done <= total; the last one of each
    file says done == total. Returns {file: [PageProgress...]} of the whole run."""
    by_file: dict = {}
    finished: set = set()
    for item in items:
        if isinstance(item, PageProgress):
            assert item.relative_path not in finished, "andamento depois do fim do arquivo"
            assert 1 <= item.done <= item.total
            by_file.setdefault(item.relative_path, []).append(item)
        elif isinstance(item, finished_cls):
            rel = item.result.file.relative_path
            if rel in by_file:
                assert by_file[rel][-1].done == by_file[rel][-1].total
            finished.add(rel)
        elif isinstance(item, ProcessingStarted):
            finished.clear()  # a new step (the fill reads a file in the sample and the fill)
    return by_file


def test_no_page_progress_without_ocr(cli, clean_tree, tmp_path):
    code, items = cli("extract", "-t", "maria jose", "-i", str(clean_tree.root),
                      "-o", str(tmp_path / "out"))
    assert not [i for i in items if isinstance(i, PageProgress)]


def test_page_progress_with_ocr(cli, fake_ocr, scanned, tmp_path):
    code, items = cli("extract", "-t", "maria jose", "-i", str(scanned),
                      "-o", str(tmp_path / "out"), "--ocr", "--ocr-engine", "fake")
    by_file = _progress_checks(items, FileFinished)
    pages = {i.result.file.relative_path: i.result.pages_total
             for i in items if isinstance(i, FileFinished)}
    assert set(by_file) == set(pages)  # every PDF read with OCR, the text one included
    for rel, progress in by_file.items():
        assert {p.total for p in progress} == {pages[rel]}
    assert _matches(RUN, [i.kind for i in items])


def test_page_progress_of_a_list(cli, fake_ocr, scanned, tmp_path):
    lista = tmp_path / "lista.csv"
    _, found = cli("find", "-t", "maria jose", "-i", str(scanned), "--ocr", "--ocr-engine",
                   "fake", "--csv", str(lista))
    asked = {str(i.result.file.path): len(i.result.matches)
             for i in found if isinstance(i, FileFinished)}
    code, items = cli("extract", "--from-csv", str(lista), "-o", str(tmp_path / "out"))
    by_file = _progress_checks(items, FileFinished)
    assert by_file, "a lista tem páginas lidas com OCR"
    for rel, progress in by_file.items():
        assert {p.total for p in progress} == {asked[str(rel)]}  # pages the list asks for
    _check_common(code, items)


def test_page_progress_of_the_fill(cli, fake_ocr, scanned):
    code, items = cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake")
    _progress_checks(items, FillFileFinished)
    for index, item in enumerate(items):
        if isinstance(item, PageProgress):
            nxt = next(i for i in items[index:] if isinstance(i, FillFileFinished)
                       and i.result.file.relative_path == item.relative_path)
            assert item.total == nxt.pages  # the pages of the task
    assert [i for i in items if isinstance(i, PageProgress)]


@needs_windows_ocr
def test_page_progress_through_the_queue(scanned, tmp_path):
    """Real worker processes: the progress travels through the queue (research R7)."""
    listener = RecordingListener()
    options = ExtractOptions(target="maria jose", input_dir=scanned, output_dir=tmp_path / "o",
                             started_at=datetime.now(), workers=2, ocr=True,
                             ocr_engine="windows", verbosity=Verbosity.QUIET)
    run_extract(options, listener)
    by_file = _progress_checks(listener.items, FileFinished)
    assert by_file and _matches(RUN, listener.kinds())
