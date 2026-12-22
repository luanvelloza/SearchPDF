"""GuiApi: opening, options, validate and the error envelope (013 contracts/bridge.md §1-§3)."""

import json
import subprocess
import sys
import threading
import time

import pytest

from spdf import __version__
from spdf.gui import winsys
from spdf.gui.api import BridgeError, GuiApi, bridge
from spdf.gui.store import WindowStore


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def system(monkeypatch, tmp_path):
    monkeypatch.setattr(winsys, "system_dark", lambda: True)
    monkeypatch.setattr(winsys, "text_scale", lambda: 1.25)
    monkeypatch.setattr(winsys, "documents_dir", lambda: tmp_path / "Docs")
    return tmp_path


@pytest.fixture
def api(store, system):
    return GuiApi(store)


@pytest.fixture
def pdfs(tmp_path):
    folder = tmp_path / "pdfs"
    folder.mkdir()
    return folder


def _form(pdfs, tmp_path, **changes):
    form = {"term": "Maria", "input_dir": str(pdfs), "output_dir": str(tmp_path / "saida"),
            "mode": "normalized", "ocr": False, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "windows", "ocr_rotate": "auto", "write_report": True,
            "per_page": False}
    form.update(changes)
    return form


# -- bootstrap --------------------------------------------------------------------------
def test_bootstrap_the_first_time(api, system):
    data = api.bootstrap()
    assert data["app"] == "SearchPDF" and data["version"] == __version__
    assert isinstance(data["edition"], str) and data["edition"]
    assert data["prefs"] == {"tema": "sistema", "lembrar_termos": True, "log_completo": False,
                             "previa_largura": 0}
    assert data["system"] == {"dark": True, "text_scale": 1.25,
                              "cpu_count": winsys.cpu_count()}
    assert data["defaults"] == {"output_dir": str(system / "Docs" / "SearchPDF"),
                                "input_dir": None,
                                "first_output_dir": str(system / "Docs" / "SearchPDF")}
    assert data["history"] == {"pastas_pdf": [], "pastas_destino": [], "termos": []}
    json.dumps(data)  # everything goes through the bridge as JSON


def test_bootstrap_after_a_run(api, store, system, pdfs, tmp_path):
    store.remember_run(str(pdfs), str(tmp_path / "saida"), "Maria")
    data = api.bootstrap()
    assert data["defaults"] == {"output_dir": str(tmp_path / "saida"), "input_dir": str(pdfs),
                                "first_output_dir": str(system / "Docs" / "SearchPDF")}
    assert data["history"]["termos"] == ["Maria"]
    assert data["history"]["pastas_pdf"] == [{"path": str(pdfs), "available": True}]


def test_bootstrap_does_not_import_the_search(tmp_path):
    code = (
        "import sys, json\n"
        "from spdf.gui.api import GuiApi\n"
        "from spdf.gui.store import WindowStore\n"
        f"GuiApi(WindowStore({str(tmp_path / 'j')!r})).bootstrap()\n"
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith('spdf.search'))))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         check=True)
    assert json.loads(out.stdout) == []


# -- ready and the background load ------------------------------------------------------
def test_ready_starts_loading_and_calls_wait_for_it(store, system):
    gate = threading.Event()
    loads = []

    def loader():
        loads.append(time.monotonic())
        gate.wait(5)
        import spdf.search

        return spdf.search

    api = GuiApi(store, loader=loader)
    assert api.ready() == {"ok": True}
    assert api.ready() == {"ok": True}  # once is enough
    result = {}
    thread = threading.Thread(target=lambda: result.update(api.options()))
    thread.start()
    time.sleep(0.1)
    assert thread.is_alive()  # options() waits for the load
    gate.set()
    thread.join(5)
    assert "engines" in result and len(loads) == 1


def test_a_call_without_ready_loads_the_search(api):
    assert "engines" in api.options()


def test_ready_hook(store, system):
    seen = []
    api = GuiApi(store, on_ready=lambda: seen.append("ready"))
    api.ready()
    api.ready()
    assert seen == ["ready"]


def test_a_failed_load_becomes_unexpected(store, system):
    def loader():
        raise ImportError("faltou um pedaço")

    api = GuiApi(store, loader=loader)
    api.ready()
    error = api.options()["error"]
    assert error["code"] == "unexpected" and error["details_file"]


# -- options ----------------------------------------------------------------------------
def test_options_are_the_effective_preferences(api, write_config):
    write_config("[ocr]\nenabled = true\ndpi = 200\n[fuzzy]\nthreshold = 90\n"
                 "[run]\nworkers = 2\n")
    data = api.options()
    assert data["mode"] == "normalized"
    assert data["ocr"] is True and data["ocr_dpi"] == 200 and data["ocr_engine"] == "windows"
    assert data["ocr_rotate"] == "auto" and data["ocr_min_chars"] == 50
    assert data["fuzzy"] is False and data["fuzzy_threshold"] == 90
    assert data["workers"] == 2
    assert all({"name", "ready", "is_default"} <= set(e) for e in data["engines"])
    json.dumps(data)


def test_options_with_an_unreadable_config(api, write_config):
    write_config("isto não é toml [")
    data = api.options()
    assert data["ocr"] is False and data["config_problem"] == "unreadable"


# -- validate ---------------------------------------------------------------------------
def test_validate_ok(api, pdfs, tmp_path):
    assert api.validate(_form(pdfs, tmp_path)) == {"ok": True}
    assert api.validate(_form(pdfs, tmp_path, output_dir=""), "review") == {"ok": True}
    assert not (tmp_path / "saida").exists()  # only checks


@pytest.mark.parametrize("changes, code, field", [
    ({"term": "  "}, "term_empty", "term"),
    ({"input_dir": ""}, "input_empty", "input_dir"),
    ({"input_dir": "Z:\\não\\existe"}, "input_missing", "input_dir"),
    ({"output_dir": ""}, "output_empty", "output_dir"),
    ({"mode": "regex", "term": "("}, "regex_invalid", "term"),
    ({"fuzzy": True, "fuzzy_threshold": 101}, "threshold_range", "fuzzy_threshold"),
    ({"fuzzy": True, "fuzzy_threshold": "x"}, "threshold_range", "fuzzy_threshold"),
])
def test_validate_errors(api, pdfs, tmp_path, changes, code, field):
    error = api.validate(_form(pdfs, tmp_path, **changes))["error"]
    assert (error["code"], error["field"]) == (code, field)
    assert isinstance(error["params"], dict)


def test_validate_output_inside_input(api, pdfs, tmp_path):
    error = api.validate(_form(pdfs, tmp_path, output_dir=str(pdfs / "saida")))["error"]
    assert (error["code"], error["field"]) == ("output_inside_input", "output_dir")


def test_validate_input_not_a_folder(api, pdfs, tmp_path):
    file = tmp_path / "um.pdf"
    file.write_bytes(b"%PDF")
    error = api.validate(_form(pdfs, tmp_path, input_dir=str(file)))["error"]
    assert (error["code"], error["field"]) == ("input_not_folder", "input_dir")


def test_regex_detail(api, pdfs, tmp_path):
    error = api.validate(_form(pdfs, tmp_path, mode="regex", term="("))["error"]
    assert error["params"]["detail"]


def test_validate_engine_missing(api, pdfs, tmp_path, monkeypatch):
    import spdf.search

    def refuse(options):
        raise ValueError("O motor de OCR 'windows' não está pronto")

    monkeypatch.setattr(spdf.search, "validate_ocr", refuse)
    error = api.validate(_form(pdfs, tmp_path, ocr=True))["error"]
    assert (error["code"], error["field"]) == ("engine_missing", "ocr")
    assert error["params"]["engine"] == "windows"


# -- the error envelope -----------------------------------------------------------------
class _Probe:
    def __init__(self, records):
        self._records = records

    @bridge("probe")
    def known(self):
        raise BridgeError("busy")

    @bridge("probe")
    def unexpected(self):
        raise KeyError("segredo técnico")


def test_known_error_envelope(api):
    assert _Probe(api._records).known() == {"error": {"code": "busy", "field": None,
                                                      "params": {}}}


def test_unexpected_error_envelope(api, store):
    error = _Probe(api._records).unexpected()["error"]
    assert error["code"] == "unexpected"
    assert set(error) == {"code", "details_file"}
    text = open(error["details_file"], encoding="utf-8").read()
    assert "KeyError" in text and "Operação: probe" in text


def test_unexpected_without_details(tmp_path, system):
    store = WindowStore(tmp_path / "j")
    store.directory.mkdir()
    store.errors_dir.write_text("arquivo no lugar da pasta", encoding="utf-8")
    api = GuiApi(store)
    assert _Probe(api._records).unexpected() == {"error": {"code": "unexpected",
                                                           "details_file": None}}


def test_only_bridge_methods_are_public(api):
    """pywebview exposes every public attribute to the page: only methods may be public."""
    public = {n for n in dir(api) if not n.startswith("_")}
    assert {"bootstrap", "ready", "options", "validate"} <= public
    assert all(callable(getattr(api, n)) for n in public)


# -- the readable text of older versions (014, contracts/janela.md §4) ------------------------
def test_the_window_says_once_that_the_old_text_was_deleted(store, system, isolated_ocr_cache):
    from tests.unit.extraction.ocr.test_legacy import leftovers, make_old_cache

    make_old_cache(isolated_ocr_cache, 7)
    api = GuiApi(store)
    assert api.options()["legacy_pages"] == 7
    assert leftovers(isolated_ocr_cache) == []
    assert GuiApi(store).options()["legacy_pages"] == 0


def test_a_failure_of_the_cleanup_never_stops_the_window(store, system, monkeypatch):
    import spdf.search

    def fail():
        raise RuntimeError("inesperado")

    monkeypatch.setattr(spdf.search, "clean_legacy_data", fail)
    options = GuiApi(store).options()
    assert options["legacy_pages"] == 0 and "engines" in options


# -- public links (014 FR-019, contracts/janela.md §2, §5) ------------------------------------
@pytest.mark.parametrize("name", ["privacy", "project"])
def test_open_link_opens_the_public_address(store, system, name):
    from spdf.shared import links

    opened = []
    api = GuiApi(store, startfile=opened.append)
    address = links.PUBLIC[name]
    assert api.open_link(name) == {"opened": True, "address": address}
    assert opened == [address]


@pytest.mark.parametrize("name", ["", "file", "C:\\Windows\\notepad.exe",
                                  "https://exemplo.com", None, 3])
def test_open_link_refuses_any_other_name(store, system, name):
    opened = []
    api = GuiApi(store, startfile=opened.append)
    assert api.open_link(name) == {"error": {"code": "unknown_link", "field": None,
                                             "params": {}}}
    assert opened == []


def test_a_link_that_does_not_open_gives_the_address(store, system):
    from spdf.shared import links

    def fails(_address):
        raise OSError("sem navegador")

    api = GuiApi(store, startfile=fails)
    assert api.open_link("privacy") == {"opened": False, "address": links.PRIVACY_POLICY}
    assert not store.errors_dir.exists()  # not an unexpected error: the page shows the address


def test_without_startfile_the_address_is_given(store, system):
    from spdf.shared import links

    api = GuiApi(store)
    api._startfile = None
    assert api.open_link("project") == {"opened": False, "address": links.PROJECT_PAGE}
