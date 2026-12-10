"""RunControl: the stop request of one run (012 FR-009, FR-012; data-model.md: RunControl)."""

import threading

from spdf.shared.events import NullListener, ProcessingFinished, RunControl, StopReason
from spdf.shared.events import ConfirmOcr


def test_starts_without_a_request():
    control = RunControl()
    assert not control.cancelled
    assert control.reason is None


def test_the_first_request_wins():
    control = RunControl()
    assert control.cancel(StopReason.INTERRUPT) is True
    assert control.cancel(StopReason.CANCEL) is False
    assert control.cancel(StopReason.LISTENER_ERROR) is False
    assert control.cancelled and control.reason is StopReason.INTERRUPT


def test_default_reason_is_the_button():
    control = RunControl()
    control.cancel()
    assert control.reason is StopReason.CANCEL


def test_a_request_from_another_thread_is_seen():
    control = RunControl()
    thread = threading.Thread(target=control.cancel)
    thread.start()
    thread.join()
    assert control.cancelled
    assert control.wait(0)


def test_null_listener_shows_nothing_and_says_yes(capsys):
    listener = NullListener()
    assert listener.notify(ProcessingFinished()) is None
    assert listener.ask(ConfirmOcr(1, 2, None)) is True
    assert capsys.readouterr() == ("", "")
