"""GuiApi: the state of the OCR, deleting the text kept and preparing a folder (013 US5 T072,
contracts/bridge.md §7)."""

import time

import pytest

from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, make_text_pdf, scanned_receipt


@pytest.fixture(autouse=True)
def engine(write_config, monkeypatch):
    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\n')
    fake = FakeEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: fake)})
    return fake


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def api(store):
    return GuiApi(store)


@pytest.fixture(scope="module")
def scanned(tmp_path_factory):
    """Two scanned PDFs, 12 pages each (more than the time sample), and one with text."""
    root = tmp_path_factory.mktemp("escaneados") / "Ponto"
    for name in ("janeiro", "fevereiro"):
        make_scanned_pdf(root / f"{name}.pdf",
                         [scanned_receipt(f"Nome {name} {n}") for n in range(12)])
    make_text_pdf(root / "folha.pdf", [["Uma página com texto bastante para não passar no OCR",
                                        "Verba 01  Salário base   R$ 3.100,00"]])
    return root


def _form(root, **changes):
    return {"input_dir": str(root), "recursive": True, "include": "", "exclude": "",
            "skip_cloud": False, **changes}


def _finish(api, run_id, answer=True, on_message=None, timeout=120):
    after, messages = 0, []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        batch = api.next_events(run_id, after)
        after = batch["last"]
        for message in batch["messages"]:
            messages.append(message)
            if message["kind"] == "question":
                if answer is None:
                    api.stop(run_id)
                else:
                    api.answer(message["question_id"], answer)
            if on_message:
                on_message(message)
        if any(m["kind"] in ("done", "refused", "failed") for m in messages):
            return messages
    raise AssertionError("the run did not finish")


def _fill(api, root, **kwargs):
    messages = _finish(api, api.start_run("fill", _form(root))["run_id"], **kwargs)
    report = next((m["report"] for m in messages if m["kind"] == "fill_finished"), None)
    return messages, report


# -- state ------------------------------------------------------------------------------
def test_status_is_the_one_of_search(api, scanned):
    from spdf.search import ocr_status

    _fill(api, scanned)
    statuses, stats = ocr_status("fake")
    shown = api.ocr_status()
    assert shown["engine"] == "fake"
    assert shown["engines"] == [{"name": s.name, "ready": s.ready, "is_default": s.is_default}
                                for s in statuses]
    assert (shown["size_bytes"], shown["limit_bytes"], shown["pages"]) == (
        stats.size_bytes, stats.limit_bytes, 24)
    assert shown["usage"] == [{"engine": "fake", "pages": 24,
                               "approx_bytes": stats.engines[0].approx_bytes}]


def test_status_with_nothing_kept(api):
    shown = api.ocr_status()
    assert shown["pages"] == 0 and shown["usage"] == []


# -- deleting -----------------------------------------------------------------------------
@pytest.mark.parametrize("engine_name", ["fake", None])
def test_clear(api, scanned, engine_name):
    _fill(api, scanned)
    result = api.clear_ocr(engine_name)
    assert result["pages"] == 24 and result["compacted"] is True
    assert result["freed_bytes"] >= 0
    assert api.ocr_status()["pages"] == 0


def test_clear_in_use(api, monkeypatch):
    import spdf.search

    def locked(engine):
        raise spdf.search.CacheInUseError("database is locked")

    monkeypatch.setattr(spdf.search, "clear_ocr_cache", locked)
    assert api.clear_ocr(None)["error"]["code"] == "cache_in_use"


# -- preparing a folder -------------------------------------------------------------------
def test_fill_asks_with_the_estimate_and_reads_the_rest(api, scanned, engine, store):
    messages, report = _fill(api, scanned)
    kinds = [m["kind"] for m in messages]
    assert kinds[0] == "run_started" and kinds[-1] == "done"
    assert kinds.index("fill_estimated") < kinds.index("time_estimated") < kinds.index("question")
    question = next(m for m in messages if m["kind"] == "question")["question"]
    assert question["kind"] == "confirm_ocr" and question["pages"] > 0
    assert question["seconds"] is not None
    assert report["pages_done"] == 24 and not report["declined"]
    assert messages[-1]["state"] == "finished"
    assert store.history().pastas_pdf == (str(scanned),)


def test_not_now_is_a_dry_run(api, scanned, engine):
    messages, report = _fill(api, scanned, answer=False)
    assert report["declined"] and report["dry_run"]
    assert 0 < report["pages_done"] < 24  # only the time sample, which stays
    assert messages[-1]["state"] == "finished"


def test_stop_and_prepare_again_reads_only_the_rest(api, scanned, engine):
    messages, report = _fill(api, scanned, answer=None)  # Parar during the question
    assert messages[-1]["state"] == "interrupted" and report["interrupted"]
    first = report["pages_done"]
    assert 0 < first < 24
    messages, report = _fill(api, scanned)
    assert report["pages_done"] == 24 - first
    estimate = next(m for m in messages if m["kind"] == "fill_estimated")["estimate"]
    assert estimate["pages_stored"] == first

    calls = len(engine.calls)
    messages, report = _fill(api, scanned)  # nothing left: no question
    assert report["pages_done"] == 0 and len(engine.calls) == calls
    assert "question" not in [m["kind"] for m in messages]


@pytest.mark.parametrize("folder, code", [("", "input_empty"), ("Z:\\não\\existe",
                                                                "input_missing")])
def test_folder_errors(api, folder, code):
    error = api.start_run("fill", _form(folder))["error"]
    assert (error["code"], error["field"]) == (code, "input_dir")


def test_engine_not_ready(api, scanned, engine):
    engine.ready = False
    error = api.start_run("fill", _form(scanned))["error"]
    assert (error["code"], error["params"]["engine"]) == ("fill_engine_missing", "fake")


def test_above_the_cap_is_refused(api, scanned, monkeypatch, engine):
    import spdf.search.fill_pipeline as fp

    monkeypatch.setattr(fp, "DEFAULT_PAGE_BYTES", 1 << 30)
    messages, _ = _fill(api, scanned)
    assert messages[-1]["kind"] == "refused" and messages[-1]["code"] == "fill_too_big"
    assert messages[-1]["params"]["suggested_gb"] > 1
    assert messages[-1]["params"]["bytes"] > messages[-1]["params"]["limit_bytes"]
    assert not engine.calls


def test_unusable_cache_is_refused(api, scanned, monkeypatch):
    import spdf.search.fill_pipeline as fp

    def broken(options, guard):
        raise OSError("sem permissão")

    monkeypatch.setattr(fp, "ocr_settings", broken)
    messages, _ = _fill(api, scanned)
    assert (messages[-1]["kind"], messages[-1]["code"]) == ("refused", "cache_unusable")


def test_the_complete_log(api, scanned, store):
    store.update_prefs(log_completo=True)
    _fill(api, scanned)
    logs = list(store.logs_dir.glob("log-*.txt"))
    assert len(logs) == 1 and "start fill" in logs[0].read_text(encoding="utf-8")


def test_busy(api, scanned):
    run_id = api.start_run("fill", _form(scanned))["run_id"]
    assert api.start_run("fill", _form(scanned))["error"]["code"] == "busy"
    _finish(api, run_id)


def test_a_second_search_in_the_window_uses_the_text_kept(api, scanned, engine, tmp_path):
    """Each run has its own thread: with one process, the cache of the first run must not stay
    tied to it (it would be read again, and slowly, every time)."""
    form = {"term": "maria jose", "input_dir": str(scanned), "output_dir": str(tmp_path / "s"),
            "mode": "normalized", "ocr": True, "ocr_engine": "fake"}
    cached, calls = [], []
    for _ in range(2):
        messages = _finish(api, api.start_run("extract", {"form": form})["run_id"])
        report = next(m["report"] for m in messages if m["kind"] == "run_finished")
        cached.append((report["pages_ocr"], report["pages_ocr_cached"]))
        calls.append(len(engine.calls))
    assert cached == [(24, 0), (24, 24)] and calls[0] == calls[1]
