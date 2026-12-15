"""The run of one window: a thread, a queue of messages and the long wait (013 R4, R5).

RunSession knows nothing of the pipelines: GuiApi gives it a target(listener, control) that
calls run_extract / run_find / run_extract_list / run_fill and returns the report. The
GuiListener only queues (it never draws), so the 012 ListenerError cannot happen here. The
screen reads the queue with next_events(run_id, after): what is there comes back at once,
otherwise it waits up to WAIT_SECONDS for something (data-model RunSession, GuiMessage).
"""

from __future__ import annotations

import enum
import json
import threading
from collections.abc import Callable
from typing import Any

from spdf.gui.records import Records
from spdf.shared.events import (
    Event,
    PageProgress,
    Question,
    RunControl,
    StopReason,
    event_to_json,
)

WAIT_SECONDS = 0.25


class RunState(enum.Enum):
    """data-model RunState."""

    IDLE = "idle"
    RUNNING = "running"
    WAITING_ANSWER = "waiting_answer"
    STOPPING = "stopping"
    FINISHED = "finished"
    INTERRUPTED = "interrupted"
    REFUSED = "refused"
    FAILED = "failed"


_ENDED = (RunState.FINISHED, RunState.INTERRUPTED, RunState.REFUSED, RunState.FAILED)


class Busy(Exception):
    """A run is alive in this window (FR-015)."""


class RunRefused(Exception):
    """A known error before run_started; the screen shows the text of ``code``."""

    def __init__(self, code: str, *, field: str | None = None,
                 params: dict[str, Any] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.field = field
        self.params = params or {}


Target = Callable[["GuiListener", RunControl], Any]


class GuiListener:
    """The window as a 012 listener: queues every event and question of one run."""

    def __init__(self, session: RunSession, run_id: int,
                 on_event: Callable[[Event], None] | None = None) -> None:
        self._session = session
        self._run_id = run_id
        self._on_event = on_event

    def notify(self, event: Event) -> None:
        if self._on_event is not None:
            self._on_event(event)
        self._session._push(self._run_id, json.loads(event_to_json(event)))

    def ask(self, question: Question) -> bool:
        return self._session._ask(self._run_id, json.loads(event_to_json(question)))


class RunSession:
    """One per window; at most one run alive."""

    def __init__(self, records: Records | None = None, *, wait: float = WAIT_SECONDS) -> None:
        self._records = records
        self._wait = wait
        self._cond = threading.Condition()
        self.run_id = 0
        self.kind: str | None = None
        self.state = RunState.IDLE
        self.control = RunControl()
        self.thread: threading.Thread | None = None
        self.messages: list[dict] = []
        self.result: Any = None
        self._seq = 0
        self._question: dict | None = None  # {"id", "answer", "event"}
        self._question_ids = 0

    # -- starting -----------------------------------------------------------------------
    def start(self, kind: str, target: Target, *,
              on_event: Callable[[Event], None] | None = None,
              finish: Callable[[Any], dict] | None = None) -> int:
        """Start a run in its own thread and return its run_id. Raises Busy."""
        with self._cond:
            if self.alive:
                raise Busy()
            self.run_id += 1
            run_id = self.run_id
            self.kind = kind
            self.state = RunState.RUNNING
            self.control = RunControl()
            self.messages = []
            self.result = None
            self._seq = 0
            self._question = None
            listener = GuiListener(self, run_id, on_event)
            self.thread = threading.Thread(
                target=self._run, args=(run_id, kind, target, listener, finish),
                name=f"spdf-gui-run-{run_id}", daemon=True)
            self.thread.start()
        return run_id

    @property
    def alive(self) -> bool:
        """A run not yet ended (its thread may still be returning after the last message)."""
        return self.state in (RunState.RUNNING, RunState.WAITING_ANSWER, RunState.STOPPING)

    def _run(self, run_id: int, kind: str, target: Target, listener: GuiListener,
             finish: Callable[[Any], dict] | None) -> None:
        control = self.control
        try:
            result = target(listener, control)
        except RunRefused as exc:
            self._end(run_id, RunState.REFUSED, {"kind": "refused", "code": exc.code,
                                                 "field": exc.field, "params": exc.params})
            return
        except Exception as exc:
            details = self._records.error(kind, exc) if self._records is not None else None
            self._end(run_id, RunState.FAILED, {
                "kind": "failed", "details_file": str(details) if details else None})
            return
        interrupted = control.cancelled or bool(getattr(result, "interrupted", False))
        state = RunState.INTERRUPTED if interrupted else RunState.FINISHED
        extra: dict = {}
        with self._cond:
            self.result = result
        if finish is not None:
            try:
                extra = finish(result)
            except Exception as exc:
                details = self._records.error(f"{kind}:fim", exc) if self._records else None
                self._end(run_id, RunState.FAILED, {
                    "kind": "failed", "details_file": str(details) if details else None})
                return
        self._end(run_id, state, {"kind": "done", "state": state.value, **extra})

    def _end(self, run_id: int, state: RunState, message: dict) -> None:
        with self._cond:
            if run_id != self.run_id:
                return
            self.state = state
            self._append(message)

    # -- the queue ----------------------------------------------------------------------
    def _append(self, message: dict) -> None:
        self._seq += 1
        self.messages.append({"seq": self._seq, **message})
        self._cond.notify_all()

    def _push(self, run_id: int, message: dict) -> None:
        with self._cond:
            if run_id == self.run_id:
                self._append(message)

    def next_events(self, run_id: int, after: int, timeout: float | None = None) -> dict:
        """Messages with seq > after; waits up to ``timeout`` (0.25 s) when there are none."""
        wait = self._wait if timeout is None else timeout
        with self._cond:
            if run_id == self.run_id:
                self._cond.wait_for(
                    lambda: self._seq > after or self.state in _ENDED or run_id != self.run_id,
                    wait)
            if run_id != self.run_id:
                return {"run_id": self.run_id, "state": self.state.value, "messages": [],
                        "last": self._seq}
            fresh = [m for m in self.messages if m["seq"] > after]
            return {"run_id": run_id, "state": self.state.value,
                    "messages": _thin(fresh), "last": self._seq}

    # -- questions and stop ---------------------------------------------------------------
    def _ask(self, run_id: int, question: dict) -> bool:
        with self._cond:
            if run_id != self.run_id or self.control.cancelled:
                return False
            self._question_ids += 1
            pending = {"id": self._question_ids, "answer": False, "event": threading.Event()}
            self._question = pending
            previous = self.state
            self.state = RunState.WAITING_ANSWER
            self._append({"kind": "question", "question_id": pending["id"],
                          "question": question})
        pending["event"].wait()
        with self._cond:
            if self._question is pending:
                self._question = None
            if self.state is RunState.WAITING_ANSWER:
                self.state = previous
            return bool(pending["answer"])

    def answer(self, question_id: int, yes: bool) -> bool:
        """Answer the pending question; any other question_id is ignored."""
        with self._cond:
            pending = self._question
            if pending is None or pending["id"] != question_id:
                return False
            pending["answer"] = bool(yes)
            self._question = None
            self.state = RunState.RUNNING
            pending["event"].set()
            self._cond.notify_all()
            return True

    def stop(self, run_id: int, reason: StopReason = StopReason.CANCEL) -> bool:
        """Ask the run to stop (a pending question is answered "no"). False if not new."""
        with self._cond:
            if run_id != self.run_id or not self.alive:
                return False
            if not self.control.cancel(reason):
                return False
            self.state = RunState.STOPPING
            pending, self._question = self._question, None
            if pending is not None:
                pending["answer"] = False
                pending["event"].set()
            self._cond.notify_all()
            return True

    def close_and_wait(self, timeout: float) -> bool:
        """Stop the run alive, if any, and wait for its thread (FR-014). True when it ended."""
        self.stop(self.run_id)
        return self.join(timeout)

    def join(self, timeout: float | None = None) -> bool:
        """Wait for the run thread; True when no run is alive."""
        thread = self.thread
        if thread is not None:
            thread.join(timeout)
        return thread is None or not thread.is_alive()


def _thin(messages: list[dict]) -> list[dict]:
    """Of several page_progress of the same PDF, keep only the last one (R4)."""
    last: dict[str, int] = {}
    for i, m in enumerate(messages):
        if m.get("kind") == PageProgress.kind:
            last[m.get("relative_path")] = i
    return [m for i, m in enumerate(messages)
            if m.get("kind") != PageProgress.kind or last[m.get("relative_path")] == i]
