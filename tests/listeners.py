"""A test listener (012): records the events and questions of a run, in order, with programmed
answers, an optional stop request and an optional failure."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable

from spdf.shared.events import RunControl, StopReason


class RecordingListener:
    """``answers``: {kind: bool} for questions (default True).

    ``cancel_on``: (kind, n) or a predicate on the item: asks ``control`` to stop with
    ``reason`` when the n-th item of that kind arrives (or the predicate is true, once).
    ``fail_on``: (kind, exception): raises it when an item of that kind arrives.
    ``delay``: seconds to wait on each item (a slow listener).
    """

    def __init__(self, *, answers: dict[str, bool] | None = None,
                 cancel_on: tuple[str, int] | Callable[[object], bool] | None = None,
                 control: RunControl | None = None, reason: StopReason = StopReason.CANCEL,
                 fail_on: tuple[str, BaseException] | None = None, delay: float = 0.0) -> None:
        self.items: list[object] = []
        self.answers = answers or {}
        self.cancel_on = cancel_on
        self.control = control
        self.reason = reason
        self.fail_on = fail_on
        self.delay = delay
        self.cancelled_at: float | None = None
        self._counts: Counter[str] = Counter()

    def _see(self, item) -> None:
        self.items.append(item)
        self._counts[item.kind] += 1
        if self.delay:
            time.sleep(self.delay)
        if self.cancel_on is not None and self.cancelled_at is None and self._wants_cancel(item):
            assert self.control is not None, "cancel_on precisa de control"
            self.cancelled_at = time.monotonic()
            self.control.cancel(self.reason)
        if self.fail_on is not None and item.kind == self.fail_on[0]:
            raise self.fail_on[1]

    def _wants_cancel(self, item) -> bool:
        if callable(self.cancel_on):
            return bool(self.cancel_on(item))
        kind, n = self.cancel_on
        return item.kind == kind and self._counts[kind] == n

    def notify(self, event) -> None:
        self._see(event)

    def ask(self, question) -> bool:
        self._see(question)
        return self.answers.get(question.kind, True)

    def kinds(self) -> list[str]:
        return [item.kind for item in self.items]

    def of(self, cls: type) -> list:
        return [item for item in self.items if isinstance(item, cls)]


class TeeListener(RecordingListener):
    """Records every event and question and passes it on to ``inner`` (the CLI's terminal):
    the output stays the same, and the test sees what the terminal saw (012 T021)."""

    def __init__(self, inner, **kwargs) -> None:
        super().__init__(**kwargs)
        self.inner = inner

    def notify(self, event) -> None:
        self._see(event)
        self.inner.notify(event)

    def ask(self, question) -> bool:
        self._see(question)
        return self.inner.ask(question)


def install_tee(monkeypatch) -> list[TeeListener]:
    """Every run of the CLI in this test gets a TeeListener around its ConsoleListener; the
    list grows with one per run, in order."""
    import importlib

    app_module = importlib.import_module("spdf.cli.app")  # spdf.cli.app is also the Typer app
    ocr_module = importlib.import_module("spdf.cli.ocr_cmd")

    tees: list[TeeListener] = []
    real = app_module.console_listener

    def tee(command, options):
        listener = TeeListener(real(command, options))
        tees.append(listener)
        return listener

    monkeypatch.setattr(app_module, "console_listener", tee)
    monkeypatch.setattr(ocr_module, "console_listener", tee)
    return tees


# -- the summary rebuilt from the events alone (012 SC-003) -------------------------------
_NOT_FROM_WORKERS = {"CLOUD_SKIPPED", "INTERRUPTED", "WRITE_ERROR"}


def _failed(results) -> set:
    return {r.file.relative_path for r in results
            if r.failure is not None and r.failure.reason.name not in _NOT_FROM_WORKERS}


def check_summary_from_events(items: list) -> None:
    """The numbers of the summary, counted from the events, match the final report."""
    from spdf.shared.events import (
        CloudFilesFound,
        FileFinished,
        FillFileFinished,
        FillFinished,
        Phase,
        ProcessingStarted,
        RunFinished,
        SurveyFinished,
    )

    finals = [i for i in items if isinstance(i, (RunFinished, FillFinished))]
    assert len(finals) == 1 and items[-1] is finals[0], "um aviso final, o último"
    report = finals[0].report
    assert finals[0].exit_code == report.exit_code()
    cloud = [i for i in items if isinstance(i, CloudFilesFound)]
    skipped = cloud[0].count if cloud and finals[0].skip_cloud else 0  # or answered "no"
    started = {i.phase: i.total for i in items if isinstance(i, ProcessingStarted)}

    if isinstance(finals[0], RunFinished):
        results = [i.result for i in items if isinstance(i, FileFinished)]
        ok = [r for r in results if r.failure is None]
        assert report.files_found == started[Phase.FILES] + skipped
        assert report.files_verified == len(ok)
        assert report.pages_verified == sum(r.pages_total for r in ok)
        assert len(report.matches) == sum(len(r.matches) for r in ok)
        assert len(report.ocr_failures) == sum(len(r.ocr_failures) for r in ok)
        failed = _failed(results)
    else:
        surveys = [i.result for i in items if isinstance(i, SurveyFinished)]
        fills = [i.result for i in items if isinstance(i, FillFileFinished)]
        assert report.files_found == started.get(Phase.SURVEY, 0) + skipped
        assert report.pages_done == sum(r.pages_done for r in fills)
        assert len(report.ocr_failures) == sum(len(r.ocr_failures) for r in fills)
        failed = _failed([*surveys, *fills])
    others = {f.relative_path for f in report.failures if f.reason.name not in _NOT_FROM_WORKERS}
    assert others == failed
