"""The terminal as a listener (012 research R4): each event becomes the ConsoleUI / FillConsole
call that the pipelines made in 0.9.0, so the output stays identical (FR-006).

Only the CLI creates it. The questions are answered "yes" at once, without writing anything
(FR-014): on the command line the download from the cloud and the OCR go on as always.
"""

from __future__ import annotations

from pathlib import Path

from spdf.report.console import ConsoleUI
from spdf.report.fill_console import FillConsole
from spdf.shared import FailureReason, Verbosity
from spdf.shared.events import (
    CloudFilesFound,
    Event,
    FileFinished,
    FillEstimated,
    FillFileFinished,
    FillFinished,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    Question,
    RunFinished,
    SurveyFinished,
    TimeEstimated,
)

SAMPLE_LABEL = "Medindo o tempo (amostra)"
FILL_LABEL = "Passando o OCR"


def _stopped(result) -> bool:
    """A PDF stopped in the middle by a stop request: the terminal shows it only in the
    summary, among the interrupted ones, as after a Ctrl+C in 0.9.0 (FR-011)."""
    return result.failure is not None and result.failure.reason is FailureReason.INTERRUPTED


class ConsoleListener:
    """``command``: extract, extract_list, find or fill. ``term``, ``input_dir`` and
    ``files_only`` are the find table's (the options of the run)."""

    def __init__(self, command: str, verbosity: Verbosity, *, term: str | None = None,
                 input_dir: Path | None = None, files_only: bool = False) -> None:
        self.command = command
        self.term = term
        self.input_dir = input_dir
        self.ui: ConsoleUI = FillConsole(verbosity) if command == "fill" else ConsoleUI(verbosity)
        if command == "find":
            self.ui.show_found = True  # live count of what was found (007 FR-006a)
            self.ui.files_only = files_only

    def notify(self, event: Event) -> None:  # noqa: C901 - one branch per event, on purpose
        ui = self.ui
        if isinstance(event, CloudFilesFound):
            ui.cloud_warning(event.count, event.bytes, event.skip)
        elif isinstance(event, ProcessingStarted):
            if event.phase is Phase.SAMPLE:
                ui.start_pages(event.total, SAMPLE_LABEL)
            elif event.phase is Phase.FILL:
                ui.start_pages(event.total, FILL_LABEL)
            else:
                ui.start(event.total)
        elif isinstance(event, FileFinished):
            if not _stopped(event.result):
                ui.advance(event.result)
        elif isinstance(event, SurveyFinished):
            ui.survey_advance(event.result)
        elif isinstance(event, FillFileFinished):
            if not _stopped(event.result):
                ui.pages_advance(event.result, event.pages)
        elif isinstance(event, ProcessingFinished):
            ui.finish()
        elif isinstance(event, FillEstimated):
            ui.estimate_lines(event.estimate, event.engine, event.no_cache)
        elif isinstance(event, TimeEstimated):
            ui.time_line(event.estimate)
        elif isinstance(event, RunFinished):
            self._run_finished(event)
        elif isinstance(event, FillFinished):
            ui.fill_summary(event.report, skip_cloud=event.skip_cloud)
        # run_started, page_progress and stopping: nothing new on the terminal (FR-010c)

    def _run_finished(self, event: RunFinished) -> None:
        if self.command == "find":
            self.ui.find_table(event.report, self.term, self.input_dir)
            self.ui.find_summary(event.report, skip_cloud=event.skip_cloud)
            return
        if event.dry_run:
            self.ui.dry_run_table(event.report)
        self.ui.summary(event.report, skip_cloud=event.skip_cloud, dry_run=event.dry_run)

    def ask(self, question: Question) -> bool:
        return True


__all__ = ["FILL_LABEL", "SAMPLE_LABEL", "ConsoleListener"]
