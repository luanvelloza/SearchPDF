"""Progress, stop, the cloud question and closing with a run alive, with the real pipelines
(013 US2 T044, contracts/bridge.md §3)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from spdf.discovery import scanner
from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from spdf.search import worker
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.integration.gui.test_input_untouched import finish, form
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

PAGES = 6


class SlowEngine(FakeEngine):
    """0.15 s per page; ``reading`` is set when the first page starts."""

    def __init__(self) -> None:
        super().__init__()
        self.reading = threading.Event()

    def recognize(self, image):
        self.reading.set()
        time.sleep(0.15)
        return super().recognize(image)


@pytest.fixture
def engine(write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    shared = SlowEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: shared)})
    worker._engine.cache_clear()
    yield shared
    worker._engine.cache_clear()


@pytest.fixture
def closed():
    return threading.Event()


@pytest.fixture
def api(tmp_path, engine, closed):
    result = GuiApi(WindowStore(tmp_path / "dados-janela"), close=closed.set)
    yield result
    result._session.stop(result._session.run_id)
    result._session.join(30)


@pytest.fixture
def scanned(tmp_path) -> Path:
    root = tmp_path / "RH"
    for name in ("a", "b", "c", "d"):
        (root / name).mkdir(parents=True)
        make_scanned_pdf(root / name / "ponto.pdf", [scanned_receipt()] * PAGES)
    return root


def _start(api, root, out, **changes) -> int:
    started = api.start_run("extract", {"form": form(root, out, **changes)})
    assert "run_id" in started, started
    return started["run_id"]


def _ocr(api, root, out) -> int:
    return _start(api, root, out, ocr=True, ocr_engine="fake")


def _until(api, run_id, kind: str) -> tuple[dict, list[dict]]:
    after, messages = 0, []
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        batch = api.next_events(run_id, after)
        after = batch["last"]
        messages += batch["messages"]
        found = [m for m in messages if m["kind"] == kind]
        if found:
            return found[0], messages
    raise AssertionError(f"{kind} não chegou: {[m['kind'] for m in messages]}")


def _report(messages) -> dict:
    return next(m["report"] for m in messages if m["kind"] == "run_finished")


# -- progress -----------------------------------------------------------------------------
def test_progress_arrives_in_order(api, scanned, tmp_path):
    messages = finish(api, _ocr(api, scanned, tmp_path / "saida"))
    kinds = [m["kind"] for m in messages]
    assert kinds.index("run_started") < kinds.index("processing_started") \
        < kinds.index("page_progress") < kinds.index("file_finished") \
        < kinds.index("processing_finished") < kinds.index("run_finished") < kinds.index("done")
    assert [m["seq"] for m in messages] == sorted({m["seq"] for m in messages})
    [started] = [m for m in messages if m["kind"] == "processing_started"]
    assert (started["phase"], started["total"]) == ("FILES", 4)
    progress = [m for m in messages if m["kind"] == "page_progress"]
    assert all(1 <= m["done"] <= m["total"] == PAGES for m in progress)
    assert kinds.count("file_finished") == 4


# -- stop ---------------------------------------------------------------------------------
def test_stop_with_ocr(api, scanned, tmp_path, engine):
    run_id = _ocr(api, scanned, tmp_path / "saida")
    _until(api, run_id, "file_finished")
    asked = time.monotonic()
    assert api.stop(run_id) == {"ok": True}
    assert api.next_events(run_id, 10**6)["state"] in ("stopping", "interrupted")
    assert api.stop(run_id) == {"ok": True}  # again: nothing changes
    messages = finish(api, run_id)
    assert time.monotonic() - asked < 5  # SC-004
    assert messages[-1]["kind"] == "done" and messages[-1]["state"] == "interrupted"
    report = _report(messages)
    assert report["interrupted"] is True
    assert {f["reason"] for f in report["failures"]} == {"INTERRUPTED"}
    # What finished is written; nothing is left half written.
    assert 1 <= len(report["exports"]) < 4
    run_dir = Path(messages[-1]["output_dir"])
    assert sorted(p.suffix for p in run_dir.iterdir()) == \
        sorted([".csv"] + [".pdf"] * len(report["exports"]))


# -- the cloud ----------------------------------------------------------------------------
@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: True)


def test_cloud_question_answered_no(api, clean_tree, tmp_path, cloud):
    run_id = _start(api, clean_tree.root, tmp_path / "saida")
    question, _ = _until(api, run_id, "question")
    assert question["question"]["kind"] == "confirm_cloud_download"
    assert question["question"]["count"] == 3 and question["question"]["bytes"] > 0
    assert api.next_events(run_id, 10**6)["state"] == "waiting_answer"
    assert api.answer(question["question_id"] + 1, True) == {"ok": True}  # not the pending one
    assert api.next_events(run_id, 10**6)["state"] == "waiting_answer"
    api.answer(question["question_id"], False)
    messages = finish(api, run_id)
    assert {f["reason"] for f in _report(messages)["failures"]} == {"CLOUD_SKIPPED"}
    assert api.answer(question["question_id"], True) == {"ok": True}  # too late: ignored


def test_cloud_question_answered_yes(api, clean_tree, tmp_path, cloud):
    run_id = _start(api, clean_tree.root, tmp_path / "saida")
    question, _ = _until(api, run_id, "question")
    api.answer(question["question_id"], True)
    assert len(_report(finish(api, run_id))["matches"]) == 3


# -- closing ------------------------------------------------------------------------------
def test_close_stops_the_run_and_waits(api, scanned, tmp_path, engine, closed):
    run_id = _ocr(api, scanned, tmp_path / "saida")
    assert engine.reading.wait(30)
    assert api.confirm_close() == {"ok": True}
    assert closed.is_set() and not api._session.alive
    assert finish(api, run_id)[-1]["state"] == "interrupted"


def test_close_during_a_question_answers_no(api, clean_tree, tmp_path, cloud, closed):
    run_id = _start(api, clean_tree.root, tmp_path / "saida")
    _until(api, run_id, "question")
    api.confirm_close()
    assert closed.is_set() and not api._session.alive
    assert finish(api, run_id)[-1]["state"] == "interrupted"


def test_close_without_a_run(api, closed):
    assert api.confirm_close() == {"ok": True}
    assert closed.is_set()


def test_close_does_not_wait_forever(api, closed, monkeypatch):
    """A run that takes longer than the limit: the window closes; the process waits for it."""
    monkeypatch.setattr("spdf.gui.api.CLOSE_TIMEOUT", 0.1)
    gate = threading.Event()
    api._session.start("extract", lambda listener, control: gate.wait(20))
    try:
        started = time.monotonic()
        api.confirm_close()
        assert time.monotonic() - started < 5 and closed.is_set()
        assert api._closing is True  # spdf.gui.app lets the window close
    finally:
        gate.set()
