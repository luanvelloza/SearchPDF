"""RunSession and GuiListener (013 research R4, R5; data-model RunSession, GuiMessage)."""

import json
import threading
import time
from pathlib import Path, PurePath

import pytest

from spdf.gui.records import Records
from spdf.gui.runs import Busy, RunRefused, RunSession, RunState
from spdf.gui.store import WindowStore
from spdf.shared.contracts import RunReport
from spdf.shared.events import (
    ConfirmCloudDownload,
    PageProgress,
    Phase,
    ProcessingStarted,
    RunFinished,
    RunStarted,
    StopReason,
    event_to_json,
)


@pytest.fixture
def records(tmp_path):
    return Records(WindowStore(tmp_path / "janela"))


@pytest.fixture
def session(records):
    return RunSession(records)


def _finish(session, run_id, timeout=5):
    """Collect every message until the run reaches an end state."""
    after, messages = 0, []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        batch = session.next_events(run_id, after)
        messages += batch["messages"]
        after = batch["last"]
        if batch["state"] in ("finished", "interrupted", "refused", "failed") and \
                any(m["kind"] in ("done", "refused", "failed") for m in messages):
            return batch, messages
    raise AssertionError("the run did not finish")


def _report(**kw):
    return RunReport(output_run_dir=Path("C:/saida/run"), **kw)


def _simple(listener, control):
    listener.notify(RunStarted("extract", Path("C:/pdfs")))
    listener.notify(ProcessingStarted(Phase.FILES, 2))
    return _report()


# -- queue and batches ------------------------------------------------------------------
def test_events_carry_seq_and_the_012_json(session):
    run_id = session.start("extract", _simple)
    batch, messages = _finish(session, run_id)
    assert [m["seq"] for m in messages] == list(range(1, len(messages) + 1))
    expected = json.loads(event_to_json(ProcessingStarted(Phase.FILES, 2)))
    assert {k: v for k, v in messages[1].items() if k != "seq"} == expected
    assert batch["run_id"] == run_id and batch["last"] == messages[-1]["seq"]


def test_done_message(session):
    def finish(result):
        return {"output_dir": str(result.output_run_dir),
                "report_file": str(result.output_run_dir / "relatorio.csv")}

    run_id = session.start("extract", _simple, finish=finish)
    batch, messages = _finish(session, run_id)
    done = messages[-1]
    assert done["kind"] == "done" and done["state"] == "finished"
    assert done["output_dir"] == str(Path("C:/saida/run"))
    assert done["report_file"].endswith("relatorio.csv")
    assert batch["state"] == "finished"
    assert session.result == _report()


def test_waits_up_to_a_quarter_second(session):
    gate = threading.Event()

    def slow(listener, control):
        gate.wait(5)
        return _report()

    run_id = session.start("extract", slow)
    start = time.monotonic()
    batch = session.next_events(run_id, 0)
    elapsed = time.monotonic() - start
    assert batch["messages"] == [] and batch["state"] == "running"
    assert 0.2 <= elapsed < 1.0
    gate.set()
    _finish(session, run_id)


def test_answers_at_once_when_there_are_messages(session):
    gate = threading.Event()

    def pipeline(listener, control):
        listener.notify(RunStarted("extract", Path("C:/pdfs")))
        gate.wait(5)
        return _report()

    run_id = session.start("extract", pipeline)
    time.sleep(0.05)
    start = time.monotonic()
    batch = session.next_events(run_id, 0)
    assert time.monotonic() - start < 0.1 and batch["messages"][0]["kind"] == "run_started"
    gate.set()
    _finish(session, run_id)


def test_page_progress_is_thinned_per_pdf(session):
    gate = threading.Event()

    def pipeline(listener, control):
        a, b = PurePath("a.pdf"), PurePath("b.pdf")
        listener.notify(RunStarted("extract", Path("C:/pdfs")))
        for page in range(1, 6):
            listener.notify(PageProgress(a, page, page, 5))
            listener.notify(PageProgress(b, page, page, 5))
        listener.notify(ProcessingStarted(Phase.FILES, 1))
        gate.set()
        return _report()

    run_id = session.start("extract", pipeline)
    gate.wait(5)
    time.sleep(0.05)
    batch = session.next_events(run_id, 0)
    kinds = [(m["kind"], m.get("relative_path"), m.get("page")) for m in batch["messages"]]
    assert kinds[:4] == [("run_started", None, None), ("page_progress", "a.pdf", 5),
                         ("page_progress", "b.pdf", 5), ("processing_started", None, None)]
    assert batch["last"] >= 12  # the thinned messages still count
    _finish(session, run_id)


def test_old_run_id_gets_an_empty_batch(session):
    first = session.start("extract", _simple)
    _finish(session, first)
    second = session.start("extract", _simple)
    _finish(session, second)
    batch = session.next_events(first, 0)
    assert batch["run_id"] == second and batch["messages"] == []
    assert batch["state"] == "finished"


def test_messages_are_cleared_by_the_next_run(session):
    first = session.start("extract", _simple)
    _finish(session, first)
    second = session.start("extract", _simple)
    _, messages = _finish(session, second)
    assert messages[0]["seq"] == 1 and messages[0]["kind"] == "run_started"


# -- one run at a time ------------------------------------------------------------------
def test_busy(session):
    gate = threading.Event()
    run_id = session.start("extract", lambda listener, control: gate.wait(5) and _report())
    with pytest.raises(Busy):
        session.start("review", _simple)
    gate.set()
    _finish(session, run_id)
    session.start("review", _simple)


# -- states -----------------------------------------------------------------------------
def test_states_idle_running_finished(session):
    assert session.state is RunState.IDLE
    gate = threading.Event()
    run_id = session.start("extract", lambda listener, control: gate.wait(5) and _report())
    assert session.state is RunState.RUNNING
    gate.set()
    _finish(session, run_id)
    assert session.state is RunState.FINISHED


def test_stop_gives_stopping_then_interrupted(session):
    started = threading.Event()

    def pipeline(listener, control):
        started.set()
        control.wait(5)
        return _report(interrupted=True)

    run_id = session.start("extract", pipeline)
    started.wait(5)
    assert session.stop(run_id) is True
    assert session.state is RunState.STOPPING
    assert session.stop(run_id) is False  # repeating changes nothing (012 FR-012)
    batch, messages = _finish(session, run_id)
    assert batch["state"] == "interrupted" and messages[-1]["state"] == "interrupted"
    assert session.control.reason is StopReason.CANCEL


def test_stop_of_an_old_run_does_nothing(session):
    first = session.start("extract", _simple)
    _finish(session, first)
    assert session.stop(first + 1) is False


def test_refused_before_run_started(session):
    def pipeline(listener, control):
        raise RunRefused("output_inside_input", field="output_dir", params={"path": "C:\\x"})

    run_id = session.start("extract", pipeline)
    batch, messages = _finish(session, run_id)
    assert batch["state"] == "refused"
    assert messages[-1] == {"seq": 1, "kind": "refused", "code": "output_inside_input",
                            "field": "output_dir", "params": {"path": "C:\\x"}}


def test_failed_writes_the_details(session, records):
    def pipeline(listener, control):
        listener.notify(RunStarted("extract", Path("C:/pdfs")))
        raise ZeroDivisionError("boom")

    run_id = session.start("extract", pipeline)
    batch, messages = _finish(session, run_id)
    assert batch["state"] == "failed"
    failed = messages[-1]
    assert failed["kind"] == "failed"
    text = Path(failed["details_file"]).read_text(encoding="utf-8")
    assert "ZeroDivisionError: boom" in text and "Operação: extract" in text


def test_failed_without_details(tmp_path):
    store = WindowStore(tmp_path / "janela")
    store.directory.mkdir(parents=True)
    store.errors_dir.write_text("arquivo no lugar da pasta", encoding="utf-8")
    session = RunSession(Records(store))
    run_id = session.start("extract", lambda listener, control: 1 / 0)
    _, messages = _finish(session, run_id)
    assert messages[-1] == {"seq": 1, "kind": "failed", "details_file": None}


def test_a_new_run_returns_to_running(session):
    run_id = session.start("extract", lambda listener, control: 1 / 0)
    _finish(session, run_id)
    assert session.state is RunState.FAILED
    gate = threading.Event()
    run_id = session.start("extract", lambda listener, control: gate.wait(5) and _report())
    assert session.state is RunState.RUNNING
    gate.set()
    _finish(session, run_id)


# -- questions --------------------------------------------------------------------------
def test_question_waits_for_the_answer(session):
    answers = []

    def pipeline(listener, control):
        answers.append(listener.ask(ConfirmCloudDownload(3, 1024)))
        return _report()

    run_id = session.start("extract", pipeline)
    deadline = time.monotonic() + 5
    question = None
    while question is None and time.monotonic() < deadline:
        batch = session.next_events(run_id, 0)
        question = next((m for m in batch["messages"] if m["kind"] == "question"), None)
    assert batch["state"] == "waiting_answer"
    assert question["question"] == {"kind": "confirm_cloud_download", "count": 3, "bytes": 1024}
    session.answer(question["question_id"] + 99, True)  # not pending: ignored
    assert session.state is RunState.WAITING_ANSWER
    session.answer(question["question_id"], False)
    batch, _ = _finish(session, run_id)
    assert answers == [False] and batch["state"] == "finished"


def test_stop_during_a_question_answers_no(session):
    answers = []
    asked = threading.Event()


    def pipeline(listener, control):
        asked.set()
        answers.append(listener.ask(ConfirmCloudDownload(1, 1)))
        return _report(interrupted=control.cancelled)

    run_id = session.start("extract", pipeline)
    asked.wait(5)
    time.sleep(0.05)
    session.stop(run_id)
    batch, _ = _finish(session, run_id)
    assert answers == [False] and batch["state"] == "interrupted"


# -- the end event of the 012 ------------------------------------------------------------
def test_on_event_hook_sees_every_event(session):
    seen = []
    run_id = session.start("extract", _simple, on_event=lambda e: seen.append(e.kind))
    _finish(session, run_id)
    assert seen == ["run_started", "processing_started"]


def test_run_finished_is_passed_through(session):
    def pipeline(listener, control):
        report = _report()
        listener.notify(RunFinished(report, 0, False, False))
        return report

    run_id = session.start("extract", pipeline)
    _, messages = _finish(session, run_id)
    assert [m["kind"] for m in messages] == ["run_finished", "done"]
