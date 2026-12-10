"""EventEmitter: how the pipelines call the listener (012 FR-003, FR-010c, FR-017;
data-model.md: EventEmitter; research R7, R8, R10)."""

import logging
from pathlib import PurePath

import pytest

from spdf.search.pipeline_common import EventEmitter
from spdf.shared import RunReport
from spdf.shared.events import (
    ConfirmOcr,
    ListenerError,
    PageProgress,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    RunControl,
    Stopping,
    StopReason,
)
from tests.listeners import RecordingListener

REL = PurePath("a.pdf")


def test_notify_passes_the_events_in_order():
    listener = RecordingListener()
    emitter = EventEmitter(listener, RunControl())
    emitter.notify(ProcessingFinished())
    emitter.page(REL, 1, 1, 2)
    assert listener.kinds() == ["processing_finished", "page_progress"]


def test_without_listener_or_control_it_still_works():
    emitter = EventEmitter(None, None)
    emitter.notify(ProcessingFinished())
    assert emitter.ask(ConfirmOcr(1, 1, None)) is True
    assert not emitter.control.cancelled


@pytest.fixture
def spdf_log(caplog):
    """The spdf logger does not propagate (only --log writes it): listen to it directly."""
    logger = logging.getLogger("spdf")
    logger.addHandler(caplog.handler)
    yield caplog
    logger.removeHandler(caplog.handler)


def test_a_listener_error_stops_the_run_and_is_kept(spdf_log):
    boom = RuntimeError("janela fechada")
    listener = RecordingListener(fail_on=("processing_finished", boom))
    control = RunControl()
    emitter = EventEmitter(listener, control)
    emitter.notify(ProcessingFinished())
    assert control.cancelled and control.reason is StopReason.LISTENER_ERROR
    assert emitter.error is boom
    assert "listener-error RuntimeError: janela fechada" in spdf_log.text
    emitter.notify(ProcessingFinished())  # not called again
    assert emitter.ask(ConfirmOcr(1, 1, None)) is True
    assert listener.kinds() == ["processing_finished"]
    with pytest.raises(ListenerError) as info:
        emitter.raise_if_failed(RunReport())
    assert info.value.original is boom and info.value.report == RunReport()


def test_an_error_in_ask_is_handled_the_same_way():
    listener = RecordingListener(fail_on=("confirm_ocr", ValueError("x")))
    emitter = EventEmitter(listener, RunControl())
    assert emitter.ask(ConfirmOcr(1, 1, None)) is True
    assert emitter.control.reason is StopReason.LISTENER_ERROR


def test_keyboard_interrupt_from_the_listener_is_not_swallowed():
    listener = RecordingListener(fail_on=("processing_finished", KeyboardInterrupt()))
    emitter = EventEmitter(listener, RunControl())
    with pytest.raises(KeyboardInterrupt):
        emitter.notify(ProcessingFinished())
    assert emitter.error is None


def test_stopping_is_sent_once_and_only_after_a_request():
    listener = RecordingListener()
    control = RunControl()
    emitter = EventEmitter(listener, control)
    emitter.stopping_once()
    assert listener.items == []
    control.cancel(StopReason.INTERRUPT)
    emitter.stopping_once()
    emitter.stopping_once()
    assert listener.of(Stopping) == [Stopping(StopReason.INTERRUPT)]


def test_late_page_progress_of_a_finished_file_is_dropped():
    listener = RecordingListener()
    emitter = EventEmitter(listener, RunControl())
    emitter.page(REL, 1, 1, 3)
    emitter.finished(REL)
    emitter.page(REL, 2, 2, 3)
    assert listener.of(PageProgress) == [PageProgress(REL, 1, 1, 3)]


def test_a_new_step_accepts_the_progress_of_a_file_again():
    """The fill reads a PDF in the survey, the sample and the fill (three steps)."""
    listener = RecordingListener()
    emitter = EventEmitter(listener, RunControl())
    emitter.finished(REL)
    emitter.notify(ProcessingStarted(Phase.FILL, 3))
    emitter.page(REL, 1, 1, 3)
    assert listener.of(PageProgress) == [PageProgress(REL, 1, 1, 3)]


def test_raise_if_failed_does_nothing_without_an_error():
    EventEmitter(RecordingListener(), RunControl()).raise_if_failed(RunReport())
