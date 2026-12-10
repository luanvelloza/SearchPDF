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
