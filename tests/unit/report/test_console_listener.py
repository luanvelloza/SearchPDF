"""ConsoleListener: each event becomes the console call of 0.9.0 (012 FR-002, FR-006, FR-014;
research R3, R4)."""

from datetime import timedelta
from pathlib import Path, PurePath

import pytest

from spdf.report.console import ConsoleUI
from spdf.report.console_listener import ConsoleListener
from spdf.report.fill_console import FillConsole
from spdf.shared import (
    CacheStats,
    FileResult,
    FillEstimate,
    FillFileResult,
    FillReport,
    PdfFile,
    RunReport,
    SurveyResult,
    Verbosity,
)
from spdf.shared.events import (
    CloudFilesFound,
    ConfirmCloudDownload,
    ConfirmOcr,
    FileFinished,
    FillEstimated,
    FillFileFinished,
    FillFinished,
    PageProgress,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    RunFinished,
    RunStarted,
    Stopping,
    StopReason,
    SurveyFinished,
    TimeEstimated,
)

PDF = PdfFile(Path("C:/RH/a.pdf"), PurePath("a.pdf"), 1)
ESTIMATE = FillEstimate(1, 2, 2, 0, 0, 0, 10, 100, 0, True, 0)
REPORT = RunReport(files_found=1)
FILL_REPORT = FillReport(ESTIMATE, 1, timedelta(), CacheStats(Path("c"), 0, 0, 1))


class Calls:
    """Stands for ConsoleUI/FillConsole: records the method calls."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return record


def _listener(command="extract", **kwargs) -> tuple[ConsoleListener, Calls]:
    listener = ConsoleListener(command, Verbosity.NORMAL, **kwargs)
    calls = Calls()
    listener.ui = calls
    return listener, calls


def test_the_console_of_each_command():
    assert type(ConsoleListener("extract", Verbosity.NORMAL).ui) is ConsoleUI
    assert type(ConsoleListener("extract_list", Verbosity.QUIET).ui) is ConsoleUI
    assert type(ConsoleListener("fill", Verbosity.NORMAL).ui) is FillConsole
    find = ConsoleListener("find", Verbosity.NORMAL, term="x", input_dir=Path("C:/RH"),
                           files_only=True).ui
    assert find.show_found and find.files_only
    assert not ConsoleListener("extract", Verbosity.NORMAL).ui.show_found


@pytest.mark.parametrize("event", [
    RunStarted("extract", Path("C:/RH")),
    PageProgress(PurePath("a.pdf"), 1, 1, 2),
    Stopping(StopReason.CANCEL),
], ids=lambda e: e.kind)
def test_events_the_terminal_ignores(event):
    listener, calls = _listener()
    listener.notify(event)
    assert calls.calls == []


@pytest.mark.parametrize("event, expected", [
    (CloudFilesFound(3, 100, False), ("cloud_warning", (3, 100, False), {})),
    (ProcessingStarted(Phase.FILES, 7), ("start", (7,), {})),
    (ProcessingStarted(Phase.SURVEY, 4), ("start", (4,), {})),
    (ProcessingStarted(Phase.SAMPLE, 5), ("start_pages", (5, "Medindo o tempo (amostra)"), {})),
    (ProcessingStarted(Phase.FILL, 9), ("start_pages", (9, "Passando o OCR"), {})),
    (FileFinished(FileResult(PDF)), ("advance", (FileResult(PDF),), {})),
    (SurveyFinished(SurveyResult(PDF)), ("survey_advance", (SurveyResult(PDF),), {})),
    (FillFileFinished(FillFileResult(PDF), 3), ("pages_advance", (FillFileResult(PDF), 3), {})),
    (ProcessingFinished(), ("finish", (), {})),
    (FillEstimated(ESTIMATE, "windows", True), ("estimate_lines", (ESTIMATE, "windows", True), {})),
    (TimeEstimated(ESTIMATE), ("time_line", (ESTIMATE,), {})),
    (FillFinished(FILL_REPORT, 0, True), ("fill_summary", (FILL_REPORT,), {"skip_cloud": True})),
], ids=lambda v: getattr(v, "kind", ""))
def test_one_event_one_call(event, expected):
    listener, calls = _listener("fill")
    listener.notify(event)
    assert calls.calls == [expected]


def test_run_finished_of_extract():
    listener, calls = _listener("extract")
    listener.notify(RunFinished(REPORT, 1, True, False))
    assert calls.calls == [("summary", (REPORT,), {"skip_cloud": True, "dry_run": False})]


def test_run_finished_of_extract_dry_run_shows_the_table_first():
    listener, calls = _listener("extract_list")
    listener.notify(RunFinished(REPORT, 1, False, True))
    assert calls.calls == [("dry_run_table", (REPORT,), {}),
                           ("summary", (REPORT,), {"skip_cloud": False, "dry_run": True})]


def test_run_finished_of_find():
    listener, calls = _listener("find", term="maria jose", input_dir=Path("C:/RH"))
    listener.notify(RunFinished(REPORT, 1, True, False))
    assert calls.calls == [("find_table", (REPORT, "maria jose", Path("C:/RH")), {}),
                           ("find_summary", (REPORT,), {"skip_cloud": True})]


@pytest.mark.parametrize("question", [ConfirmCloudDownload(3, 100), ConfirmOcr(9, 10, 1.5)],
                         ids=lambda q: q.kind)
def test_questions_are_answered_yes_without_writing(question, capsys):
    listener, calls = _listener("fill")
    assert listener.ask(question) is True
    assert calls.calls == []
    assert capsys.readouterr() == ("", "")


def test_a_pdf_stopped_in_the_middle_is_only_in_the_summary():
    """As after Ctrl+C in 0.9.0 (FR-011): no line nor progress for it, only the summary."""
    from spdf.shared import FailureReason, FileFailure

    stopped = FileFailure(PDF.relative_path, FailureReason.INTERRUPTED)
    listener, calls = _listener()
    listener.notify(FileFinished(FileResult(PDF, failure=stopped, stopped_at=(3, 6))))
    fill, fill_calls = _listener("fill")
    fill.notify(FillFileFinished(FillFileResult(PDF, pages_done=3, failure=stopped), 6))
    assert calls.calls == [] and fill_calls.calls == []
    other = FileFailure(PDF.relative_path, FailureReason.CORRUPT)
    listener.notify(FileFinished(FileResult(PDF, failure=other)))
    assert [c[0] for c in calls.calls] == ["advance"]
