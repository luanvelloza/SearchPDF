"""GuiApi: extract, open_path and choose_folder (013 US1, contracts/bridge.md §3, §5, §6)."""

import hashlib
import time
from pathlib import Path

import pytest

from spdf.gui import winsys
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore


class FakeDialogs:
    def __init__(self, answer):
        self.answer = answer
        self.starts = []

    def choose_folder(self, start):
        self.starts.append(start)
        return self.answer


@pytest.fixture(autouse=True)
def one_worker(write_config, monkeypatch, tmp_path):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(winsys, "documents_dir", lambda: tmp_path / "Docs")


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def opened():
    return []


@pytest.fixture
def api(store, opened):
    return GuiApi(store, startfile=opened.append, dialogs=FakeDialogs(None))


def _form(source, destination, **changes):
    form = {"term": "maria jose", "input_dir": str(source), "output_dir": str(destination),
            "mode": "normalized", "ocr": False, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "windows", "ocr_rotate": "auto", "write_report": True,
            "per_page": False}
    form.update(changes)
    return form


def _wait(api, run_id, timeout=120):
    after, messages = 0, []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        batch = api.next_events(run_id, after)
        messages += batch["messages"]
        after = batch["last"]
        if any(m["kind"] in ("done", "refused", "failed") for m in messages):
            return batch, messages
    raise AssertionError("the run did not finish")


# -- extract ----------------------------------------------------------------------------
def test_extract_end_to_end(api, clean_tree, tmp_path, store):
    out = tmp_path / "saida"
    started = api.start_run("extract", {"form": _form(clean_tree.root, out)})
    batch, messages = _wait(api, started["run_id"])
    kinds = [m["kind"] for m in messages]
    assert kinds[0] == "run_started" and "run_finished" in kinds and kinds[-1] == "done"
    finished = next(m for m in messages if m["kind"] == "run_finished")
    assert finished["exit_code"] == 0 and len(finished["report"]["matches"]) == 3
    done = messages[-1]
    assert done["state"] == "finished" and batch["state"] == "finished"
    run_dir = Path(done["output_dir"])
    assert run_dir.parent == out and run_dir.is_dir()
    assert done["report_file"] == str(run_dir / "relatorio.csv")
    assert Path(done["report_file"]).is_file()


def test_no_report(api, clean_tree, tmp_path):
    started = api.start_run("extract", {"form": _form(clean_tree.root, tmp_path / "saida",
                                                      write_report=False)})
    _, messages = _wait(api, started["run_id"])
    assert messages[-1]["report_file"] is None and messages[-1]["output_dir"]


@pytest.mark.parametrize("changes, code, field", [
    ({"term": ""}, "term_empty", "term"),
    ({"input_dir": "Z:\\não\\existe"}, "input_missing", "input_dir"),
    ({"mode": "regex", "term": "("}, "regex_invalid", "term"),
])
def test_form_errors_like_validate(api, clean_tree, tmp_path, store, changes, code, field):
    form = _form(clean_tree.root, tmp_path / "saida", **changes)
    error = api.start_run("extract", {"form": form})["error"]
    assert (error["code"], error["field"]) == (code, field)
    assert api.validate(form)["error"]["code"] == code
    assert store.history().termos == ()  # a refused run writes no history


def test_output_inside_input(api, clean_tree):
    form = _form(clean_tree.root, clean_tree.root / "saida")
    error = api.start_run("extract", {"form": form})["error"]
    assert (error["code"], error["field"]) == ("output_inside_input", "output_dir")


def test_engine_missing(api, clean_tree, tmp_path, monkeypatch):
    import spdf.search

    def refuse(options):
        raise ValueError("O motor de OCR 'windows' não está instalado")

    monkeypatch.setattr(spdf.search, "validate_ocr", refuse)
    error = api.start_run("extract", {"form": _form(clean_tree.root, tmp_path / "s",
                                                    ocr=True)})["error"]
    assert (error["code"], error["field"], error["params"]["engine"]) == (
        "engine_missing", "ocr", "windows")


def test_history_is_written_after_run_started(api, clean_tree, tmp_path, store):
    out = tmp_path / "saida"
    assert store.history().termos == ()
    started = api.start_run("extract", {"form": _form(clean_tree.root, out)})
    _wait(api, started["run_id"])
    history = store.history()
    assert history.termos == ("maria jose",)
    assert history.pastas_pdf == (str(clean_tree.root),)
    assert history.pastas_destino == (str(out),)


def test_busy(api, clean_tree, tmp_path):
    import threading

    gate = threading.Event()
    api._session.start("extract", lambda listener, control: gate.wait(5))
    try:
        error = api.start_run("extract", {"form": _form(clean_tree.root, tmp_path / "s")})
        assert error == {"error": {"code": "busy", "field": None, "params": {}}}
    finally:
        gate.set()
        api._session.join(5)


def test_more_options_do_not_change_the_config(api, clean_tree, tmp_path, isolated_config):
    config = isolated_config / "config.toml"
    before = hashlib.sha256(config.read_bytes()).hexdigest()
    form = _form(clean_tree.root, tmp_path / "saida", mode="exact", term="MARIA JOSÉ",
                 recursive=False, per_page=True, write_report=False, fuzzy=False)
    _wait(api, api.start_run("extract", {"form": form})["run_id"])
    assert hashlib.sha256(config.read_bytes()).hexdigest() == before


def test_unknown_run_kind_is_unexpected(api):
    assert api.start_run("dançar", {})["error"]["code"] == "unexpected"


# -- open_path --------------------------------------------------------------------------
def test_open_path(api, opened, clean_tree, tmp_path, store):
    report = tmp_path / "relatorio.csv"
    report.write_text("x", encoding="utf-8")
    pdf = next(clean_tree.root.rglob("*.pdf"))
    assert api.open_path("folder", str(clean_tree.root)) == {"ok": True}
    assert api.open_path("report", str(report)) == {"ok": True}
    assert api.open_path("pdf", str(pdf)) == {"ok": True}
    details = api._records.error("x", RuntimeError("y"))
    assert api.open_path("details", str(details)) == {"ok": True}
    assert opened == [str(clean_tree.root), str(report), str(pdf), str(details)]


def test_open_path_that_disappeared(api, opened, tmp_path):
    error = api.open_path("folder", str(tmp_path / "sumiu"))["error"]
    assert error["code"] == "missing" and opened == []


def test_open_path_refuses_the_wrong_kind(api, opened, tmp_path):
    other = tmp_path / "programa.exe"
    other.write_bytes(b"MZ")
    assert api.open_path("pdf", str(other))["error"]["code"] == "unexpected"
    assert api.open_path("details", str(other))["error"]["code"] == "unexpected"
    assert opened == []


# -- choose_folder ----------------------------------------------------------------------
def test_choose_folder(store, tmp_path):
    dialogs = FakeDialogs(str(tmp_path / "escolhida"))
    api = GuiApi(store, dialogs=dialogs)
    assert api.choose_folder("input_dir", str(tmp_path)) == {"path": str(tmp_path / "escolhida")}
    assert dialogs.starts == [str(tmp_path)]
    api.choose_folder("output_dir", str(tmp_path / "não existe"))
    assert dialogs.starts[-1] is None


def test_choose_folder_cancelled(api, tmp_path):
    assert api.choose_folder("input_dir", None) == {"cancelled": True}
