"""spdf.gui.app with the window replaced by a double (013 T028-T030, research R15, R16)."""

import json
import re
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import spdf.gui as gui
from spdf.gui import app, winsys
from spdf.gui.store import WindowPrefs, WindowStore


ROOT = Path(__file__).resolve().parents[3]


class _Event:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def fire(self):
        return [h() for h in self.handlers]


class _Handler:
    def __init__(self, callback, prevent_default=False):
        self.callback = callback
        self.prevent_default = prevent_default


class FakeWindow:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.events = SimpleNamespace(closing=_Event(), loaded=_Event(),
                                      before_show=_Event())
        self.native = SimpleNamespace(Handle=SimpleNamespace(ToInt32=lambda: 77))
        self.dom = SimpleNamespace(document=SimpleNamespace(events=SimpleNamespace(drop=_Event())))
        self.destroyed = threading.Event()
        self.scripts = []
        self.script_threads = []
        self.asked = threading.Event()
        self.dialogs = []
        self.chosen = None

    def create_file_dialog(self, dialog_type, directory="", **options):
        self.dialogs.append((dialog_type, directory, *options.values()))
        return self.chosen

    def destroy(self):
        self.destroyed.set()

    def evaluate_js(self, script):
        self.scripts.append(script)
        self.script_threads.append(threading.get_ident())
        self.asked.set()


class FakeWebview:
    """create_window + start; start plays the page: bootstrap(), then ready()."""

    FileDialog = SimpleNamespace(FOLDER=20, OPEN=10, SAVE=30)
    dom = SimpleNamespace(DOMEventHandler=_Handler)

    def __init__(self, page=True):
        self.window = None
        self.start_kwargs = None
        self.page = page

    def create_window(self, title, **kwargs):
        self.window = FakeWindow(title=title, **kwargs)
        return self.window

    def start(self, **kwargs):
        self.start_kwargs = kwargs
        if self.page:
            api = self.window.kwargs["js_api"]
            api.bootstrap()
            api.ready()
            self.window.destroyed.wait(30)


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture(autouse=True)
def screen(monkeypatch):
    monkeypatch.setattr(winsys, "work_area", lambda: (1920, 1040))
    monkeypatch.setattr(winsys, "system_dark", lambda: False)


# -- smoke mode -------------------------------------------------------------------------
def test_smoke_mode_writes_the_times_and_closes(store, tmp_path):
    fake = FakeWebview()
    out = tmp_path / "tempos.json"
    assert app.run(store, smoke=str(out), webview=fake) == 0
    times = json.loads(out.read_text(encoding="utf-8"))
    assert set(times) == {"window_created", "screen_ready", "search_loaded"}
    assert all(isinstance(v, float) for v in times.values())
    assert times["window_created"] <= times["screen_ready"] <= times["search_loaded"]
    assert fake.window.kwargs["hidden"] is True
    assert fake.window.destroyed.is_set()


def test_main_runs_the_smoke_mode(monkeypatch, tmp_path):
    out = tmp_path / "tempos.json"
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "janela"))
    monkeypatch.setenv("SPDF_GUI_SMOKE", str(out))
    monkeypatch.setattr(winsys, "webview2_version", lambda: "131.0.0.1")
    fake = FakeWebview()
    real_run = app.run
    monkeypatch.setattr(app, "run", lambda store, smoke=None: real_run(store, smoke=smoke,
                                                                        webview=fake))
    assert gui.main() == 0
    assert json.loads(out.read_text(encoding="utf-8"))["screen_ready"] is not None


# -- the window -------------------------------------------------------------------------
def test_window_options(store):
    fake = FakeWebview(page=False)
    assert app.run(store, webview=fake) == 0
    kwargs = fake.window.kwargs
    assert kwargs["title"] == "SearchPDF"
    assert kwargs["url"].startswith("file:///") and kwargs["url"].endswith("/web/index.html")
    assert (kwargs["width"], kwargs["height"]) == (1024, 680)
    assert kwargs["min_size"] == (760, 480)
    assert kwargs["background_color"] == "#F6F1F0" and kwargs["hidden"] is False
    assert fake.start_kwargs == {"gui": "edgechromium", "http_server": False,
                                 "private_mode": False,
                                 "storage_path": str(store.webview_dir),
                                 "icon": str(app.ICON)}
    # The same icon of the executable, inside the package (an install by Python has no other).
    source = ROOT / "packaging" / "icon" / "SearchPDF.ico"
    assert app.ICON.read_bytes() == source.read_bytes()


def test_the_taskbar_identity_is_not_python(store, monkeypatch):
    names = []
    monkeypatch.setattr(winsys, "set_app_id", names.append)
    app.run(store, webview=FakeWebview(page=False))
    monkeypatch.setattr("sys.frozen", True, raising=False)
    app.run(store, webview=FakeWebview(page=False))
    assert names == ["SearchPDF"]  # the executable already has its own


def test_no_other_identity_inside_the_package(store, monkeypatch):
    """The app of the Store has its package's: another would part the window from its icon in
    the Start menu (014 R10)."""
    names = []
    monkeypatch.setattr(winsys, "set_app_id", names.append)
    monkeypatch.setattr(app.places, "package_family", lambda: "SearchPDF.Teste_abc123")
    app.run(store, webview=FakeWebview(page=False))
    assert names == []


def test_the_title_bar_follows_the_theme(store, monkeypatch):
    painted = []
    monkeypatch.setattr(winsys, "title_bar", lambda *args: painted.append(args))
    store.update_prefs(tema="escuro")
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    fake.window.events.before_show.fire()  # before the window appears
    assert fake.window.kwargs["js_api"].title_bar(False) == {"ok": True}  # told by the page
    assert painted == [(77, True, *app.TITLE_BAR["escuro"]), (77, False, *app.TITLE_BAR["claro"])]


def test_the_colors_of_the_window_are_the_ones_of_the_page():
    tokens = (app.INDEX.parent / "css" / "tokens.css").read_text(encoding="utf-8")
    found = {name: re.findall(rf"^ *--{name}: (#\w+);", tokens, re.MULTILINE)
             for name in ("fundo", "superficie", "texto")}
    assert found == {"fundo": [app.BACKGROUND["claro"], app.BACKGROUND["escuro"]],
                     "superficie": [app.TITLE_BAR["claro"][0], app.TITLE_BAR["escuro"][0]],
                     "texto": [app.TITLE_BAR["claro"][1], app.TITLE_BAR["escuro"][1]]}


@pytest.mark.parametrize("area, size", [(None, (1024, 680)), ((1366, 728), (1024, 680)),
                                        ((911, 480), (911, 480)), ((700, 400), (760, 480))])
def test_window_size(area, size):
    assert app.window_size(area) == size


@pytest.mark.parametrize("tema, dark, expected", [("claro", True, "claro"),
                                                  ("escuro", False, "escuro"),
                                                  ("sistema", True, "escuro"),
                                                  ("sistema", False, "claro")])
def test_theme_before_the_page(monkeypatch, tema, dark, expected):
    monkeypatch.setattr(winsys, "system_dark", lambda: dark)
    assert app.theme(WindowPrefs(tema=tema)) == expected


def test_dark_background(store):
    store.update_prefs(tema="escuro")
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    assert fake.window.kwargs["background_color"] == "#171112"


def test_closing_without_a_run(store):
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    assert fake.window.events.closing.fire() == [True]
    assert fake.window.scripts == []


def test_closing_with_a_run_asks_the_page(store):
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    api = fake.window.kwargs["js_api"]
    gate = threading.Event()
    api._session.start("extract", lambda listener, control: gate.wait(5))
    try:
        assert fake.window.events.closing.fire() == [False]
        assert fake.window.asked.wait(5)
        assert fake.window.scripts == [
            "window.searchpdf && window.searchpdf.onCloseRequested()"]
        # evaluate_js waits for the thread of the window, the one of this event (R4).
        assert fake.window.script_threads != [threading.get_ident()]
        api._closing = True  # confirmed: the window closes even with the run still ending
        assert fake.window.events.closing.fire() == [True]
    finally:
        gate.set()
        api._session.join(5)


# -- dropping a folder and the folder box (T039, R16) ---------------------------------
def test_drop_gives_the_page_the_full_paths(store):
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    fake.window.events.loaded.fire()
    [handler] = fake.window.dom.document.events.drop.handlers
    assert handler.prevent_default is True
    handler.callback({"dataTransfer": {"files": [
        {"name": "2026", "pywebviewFullPath": "D:\\RH\\2026"},
        {"name": "sem caminho"}]}})
    assert fake.window.scripts == [
        'window.searchpdf && window.searchpdf.onDrop({"paths": ["D:\\\\RH\\\\2026"]})']


def test_drop_of_nothing_usable():
    assert app.dropped_paths({}) == []
    assert app.dropped_paths({"dataTransfer": {"files": [{"name": "x.txt"}]}}) == []


def test_choose_folder_uses_the_windows_box(store, tmp_path):
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    api = fake.window.kwargs["js_api"]
    fake.window.chosen = (str(tmp_path),)
    assert api.choose_folder("input_dir", str(tmp_path)) == {"path": str(tmp_path)}
    fake.window.chosen = None
    assert api.choose_folder("output_dir", None) == {"cancelled": True}
    assert fake.window.dialogs[0] == (20, str(tmp_path))


def test_the_list_boxes_show_only_lists(store, tmp_path):
    fake = FakeWebview(page=False)
    app.run(store, webview=fake)
    dialogs = fake.window.kwargs["js_api"]._dialogs
    fake.window.chosen = (str(tmp_path / "l.csv"),)
    assert dialogs.open_list(str(tmp_path)) == str(tmp_path / "l.csv")
    assert dialogs.save_list(str(tmp_path), "lista-maria.csv") == str(tmp_path / "l.csv")
    fake.window.chosen = None
    assert dialogs.save_list(str(tmp_path), "lista-maria.csv") is None
    only = ("Listas do SearchPDF (*.csv)",)
    assert fake.window.dialogs[:2] == [
        (10, str(tmp_path), only), (30, str(tmp_path), "lista-maria.csv", only)]


# -- "Apagar registros" and webview\ ----------------------------------------------------
def test_webview_folder_is_cleared_when_marked(store):
    (store.webview_dir / "EBWebView").mkdir(parents=True)
    store.update_prefs(apagar_webview=True)
    app.run(store, webview=FakeWebview(page=False))
    assert not (store.webview_dir / "EBWebView").exists()
    assert store.prefs().apagar_webview is False


def test_webview_folder_in_use_stays_marked(store, monkeypatch):
    (store.webview_dir / "EBWebView").mkdir(parents=True)
    store.update_prefs(apagar_webview=True)

    def busy(path):
        raise PermissionError("em uso")

    monkeypatch.setattr(app.shutil, "rmtree", busy)
    app.run(store, webview=FakeWebview(page=False))
    assert store.prefs().apagar_webview is True


# -- main() -----------------------------------------------------------------------------
def test_main_without_the_runtime(monkeypatch, tmp_path):
    shown = []
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "janela"))
    monkeypatch.setattr(winsys, "webview2_version", lambda: None)
    monkeypatch.setattr(winsys, "message_box", lambda title, text: shown.append((title, text)))
    assert gui.main() == 1
    title, text = shown[0]
    assert title == "SearchPDF" and "WebView2 Runtime" in text
    assert "microsoft" in text.lower() and "continua funcionando" in text


def test_main_when_the_window_fails(monkeypatch, tmp_path):
    shown = []
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "janela"))
    monkeypatch.delenv("SPDF_GUI_SMOKE", raising=False)
    monkeypatch.setattr(winsys, "webview2_version", lambda: "131.0.0.1")
    monkeypatch.setattr(winsys, "message_box", lambda title, text: shown.append(text))

    def broken(store, smoke=None):
        raise RuntimeError("falhou ao criar a janela")

    monkeypatch.setattr(app, "run", broken)
    assert gui.main() == 1
    errors = list((tmp_path / "janela" / "erros").iterdir())
    assert len(errors) == 1 and str(errors[0]) in shown[0]


def test_main_prunes_old_records(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "janela"))
    monkeypatch.setattr(winsys, "webview2_version", lambda: "131.0.0.1")
    monkeypatch.setattr("spdf.gui.records.Records.prune", lambda self: calls.append("prune"))
    monkeypatch.setattr(app, "run", lambda store, smoke=None: 0)
    assert gui.main() == 0 and calls == ["prune"]
