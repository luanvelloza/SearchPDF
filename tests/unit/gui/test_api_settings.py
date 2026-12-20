"""GuiApi: preferences, history and technical records (013 US6 T076, contracts/bridge.md §8)."""

import pytest

from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from spdf.search import default_workers, list_settings
from tests.fake_ocr import FakeEngine, FakeEntryPoint


@pytest.fixture(autouse=True)
def engines(monkeypatch):
    found = {"windows": FakeEntryPoint("windows", FakeEngine),
             "fake": FakeEntryPoint("fake", lambda: FakeEngine(ready=False))}
    monkeypatch.setattr(registry, "discover_engines", lambda: found)


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def api(store):
    return GuiApi(store)


@pytest.fixture
def config(isolated_config):
    return isolated_config / "config.toml"


def _setting(payload, name):
    return next(s for s in payload["settings"] if s["name"] == name)


# -- the settings of spdf config ----------------------------------------------------------
def test_settings_are_the_ones_of_spdf_config(api, write_config):
    write_config("[ocr]\ndpi = 400\n")
    shown = api.settings()
    listing = list_settings()
    assert [(s["name"], s["value"], s["default"], s["source"], s["description"])
            for s in shown["settings"]] == [
        (v.key.name, v.value, v.key.default, v.source.value, v.key.description)
        for v in listing.settings]
    dpi = _setting(shown, "ocr.dpi")
    assert dpi["value"] == 400 and dpi["changed"] and (dpi["min"], dpi["max"]) == (72, 600)
    assert not _setting(shown, "ocr.enabled")["changed"]
    assert shown["problem"] is None and shown["warnings"] == []
    assert {e["name"]: e["ready"] for e in shown["engines"]} == {"windows": True, "fake": False}
    assert shown["cache_bytes"] == 0


@pytest.mark.parametrize("name, raw, value", [
    ("ocr.enabled", "true", True), ("ocr.dpi", "200", 200), ("ocr.rotate", "cw", "cw"),
    ("ocr.cache_max", "2GB", 2 << 30), ("ocr.engine", "fake", "fake"),
    ("fuzzy.threshold", "90", 90), ("run.workers", "2", 2)])
def test_update_writes_the_same_file(api, run_spdf, name, raw, value):
    payload = api.update_setting(name, raw)
    assert _setting(payload, name)["value"] == value
    assert _setting(payload, name)["changed"]
    view = next(v for v in list_settings().settings if v.key.name == name)
    assert view.value == value  # what the command line reads, at once (SC-009)
    assert view.display in run_spdf("config").stdout
    payload = api.reset_setting(name)
    assert not _setting(payload, name)["changed"]


@pytest.mark.parametrize("name, raw, params", [
    ("ocr.dpi", "9999", {"min": 72, "max": 600, "choices": []}),
    ("ocr.dpi", "muito", {"min": 72, "max": 600, "choices": []}),
    ("ocr.min_chars", "-1", {"min": 0, "max": None, "choices": []}),
    ("ocr.rotate", "torto", {"min": None, "max": None,
                             "choices": ["auto", "cw", "ccw", "180", "none"]}),
    ("ocr.engine", "outro", {"min": None, "max": None, "choices": []}),
    ("run.workers", "0", {"min": 1, "max": None, "choices": []}),
])
def test_an_invalid_value_is_refused(api, config, name, raw, params):
    error = api.update_setting(name, raw)["error"]
    assert (error["code"], error["field"]) == ("invalid_value", name)
    assert error["params"] == params
    assert not config.exists()


def test_workers_auto_and_a_number(api):
    api.update_setting("run.workers", "3")
    assert default_workers() == 3
    payload = api.update_setting("run.workers", "auto")
    assert _setting(payload, "run.workers")["value"] == "auto"


# -- a file with problems -------------------------------------------------------------------
def test_an_unreadable_file_uses_the_defaults(api, write_config, config):
    write_config("isto não é = [toml")
    shown = api.settings()
    assert shown["problem"] == "unreadable"
    assert not any(s["changed"] for s in shown["settings"])
    assert api.options()["config_problem"] == "unreadable"
    assert api.update_setting("ocr.dpi", "200")["error"]["code"] == "config_unreadable"
    assert api.reset_setting("ocr.dpi")["error"]["code"] == "config_unreadable"
    assert config.read_text(encoding="utf-8") == "isto não é = [toml"

    assert api.reset_settings()["problem"] is None  # starts again; the old file is kept
    assert list(config.parent.glob("*.bak"))
    assert _setting(api.update_setting("ocr.dpi", "200"), "ocr.dpi")["value"] == 200


def test_invalid_and_unknown_keys_are_named(api, write_config):
    write_config("[ocr]\ndpi = 9999\ncor = 1\n")
    shown = api.settings()
    assert shown["problem"] == "values"
    assert [(w["kind"], w["key"]) for w in shown["warnings"]] == [
        ("invalid_value", "ocr.dpi"), ("unknown_key", "ocr.cor")]
    assert api.options()["config_problem"] == "values"


def test_a_file_that_cannot_be_written(api, monkeypatch):
    import spdf.search.config_admin as admin

    def denied(values):
        raise PermissionError(13, "Acesso negado")

    monkeypatch.setattr(admin, "save", denied)
    assert api.update_setting("ocr.dpi", "200")["error"]["code"] == "config_not_saved"


# -- the window's own preferences --------------------------------------------------------------
def test_window_prefs(api, store):
    assert api.window_prefs({"tema": "escuro", "log_completo": True}) == {
        "tema": "escuro", "lembrar_termos": True, "log_completo": True,
        "previa_largura": 0}
    assert store.prefs().tema == "escuro"
    assert WindowStore(store.directory).prefs().log_completo
    assert api.window_prefs({"apagar_webview": True})["error"]["code"] == "unexpected"
    assert api.window_prefs({"tema": "azul"})["error"]["code"] == "unexpected"
    assert api.window_prefs({"previa_largura": 41.5})["previa_largura"] == 41.5
    assert api.window_prefs({"previa_largura": 60})["error"]["code"] == "unexpected"
    assert WindowStore(store.directory).prefs().previa_largura == 41.5


def test_not_remembering_erases_the_terms_and_keeps_the_folders(api, store, tmp_path):
    store.remember_run(str(tmp_path), None, "Maria")
    api.window_prefs({"lembrar_termos": False})
    assert store.history().termos == () and store.history().pastas_pdf == (str(tmp_path),)
    store.remember_run(str(tmp_path), None, "José")
    assert store.history().termos == ()


def test_clear_history(api, store, tmp_path):
    store.remember_run(str(tmp_path), str(tmp_path), "Maria")
    assert api.clear_history() == {"ok": True}
    assert store.history().termos == () and store.history().pastas_pdf == ()


# -- technical records ------------------------------------------------------------------------
def test_records(api, store):
    assert api.records() == {"bytes": 0, "files": 0}
    api._records.error("teste", RuntimeError("falhou"))
    api._records.new_log().write_text("registro", encoding="utf-8")
    shown = api.records()
    assert shown["files"] == 2 and shown["bytes"] > 0
    assert api.clear_records() == {"bytes": 0, "files": 0}
    assert store.prefs().apagar_webview


# -- 014: keep the text read? (T025) ----------------------------------------------------------
def test_the_choice_starts_unanswered(api):
    options = api.options()
    assert (options["keep_text"], options["kept_pages"]) == ("ask", 0)
    assert _setting(api.settings(), "ocr.keep_text")["choices"] == ["ask", "yes", "no"]


@pytest.mark.parametrize("value", ["yes", "no", "ask"])
def test_set_keep_text_is_spdf_config_set(api, config, value):
    answer = api.set_keep_text(value)
    assert answer["keep_text"] == value and _setting(answer, "ocr.keep_text")["value"] == value
    assert api.options()["keep_text"] == value
    written = config.read_text(encoding="utf-8") if config.exists() else ""
    assert ("keep_text" in written) is (value != "ask")  # ask is the default: not written


def test_set_keep_text_refuses_another_value(api, config):
    assert api.set_keep_text("talvez")["error"]["code"] == "unexpected"
    assert not config.exists()
