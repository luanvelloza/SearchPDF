"""The SearchPDF window: the only module that imports webview (013 research R1, R4, R15, R16).

The page is loaded by file:// with no server and no port (R3), on WebView2 only (R2). The
window opens already in the color of the theme, so there is no white flash in dark mode
(R15). Two Windows events call the page: closing (FR-014) and dropping a folder (FR-005).

With SPDF_GUI_SMOKE=<file>, the window opens hidden, waits for the page to call ready() and
for the search to load, writes the times and the WebView2 options to the file and closes (R15,
the package test).

WebView2 is kept quiet (014 R9): no SmartScreen, no autofill, no saved passwords and no crash
reports. pywebview 6.2.1 has no option for this, so a class derived from its control creates the
environment and the settings change before the first page. If that fails, the window opens as
before and the package test fails.
"""

from __future__ import annotations

import json
import shutil
import sys
import threading
from pathlib import Path
from types import ModuleType

from spdf.gui import winsys
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowPrefs, WindowStore
from spdf.shared import places

TITLE = "SearchPDF"
INDEX = Path(__file__).with_name("web") / "index.html"
SIZE = (1024, 680)
MIN_SIZE = (760, 480)
BACKGROUND = {"claro": "#F6F1F0", "escuro": "#171112"}  # --fundo of tokens.css
TITLE_BAR = {"claro": ("#FFFFFF", "#2B1A1C"), "escuro": ("#221819", "#F6EDED")}  # --superficie
ICON = INDEX.with_name("img") / "SearchPDF.ico"
APP_ID = "SearchPDF"
SMOKE_TIMEOUT = 60.0
ASK_TO_CLOSE = "window.searchpdf && window.searchpdf.onCloseRequested()"
LISTS = "Listas do SearchPDF (*.csv)"
CLOSE_DELAY = 0.1
END_TIMEOUT = 60.0
QUIET_SETTINGS = {"IsReputationCheckingRequired": "smartscreen",
                  "IsGeneralAutofillEnabled": "autofill",
                  "IsPasswordAutosaveEnabled": "password_autosave"}
CRASH_FLAG = "--edge-webview-disable-crash-reporting=1"


def window_size(work_area: tuple[int, int] | None) -> tuple[int, int]:
    """1024 x 680, limited to the usable screen, never below the minimum size (R16)."""
    width, height = SIZE
    if work_area is not None:
        width = min(width, work_area[0])
        height = min(height, work_area[1])
    return max(width, MIN_SIZE[0]), max(height, MIN_SIZE[1])


def theme(prefs: WindowPrefs) -> str:
    if prefs.tema in ("claro", "escuro"):
        return prefs.tema
    return "escuro" if winsys.system_dark() else "claro"


def clear_webview_data(store: WindowStore) -> None:
    """ "Apagar registros" marked webview\\ for this opening; a folder in use stays marked."""
    if not store.prefs().apagar_webview:
        return
    try:
        if store.webview_dir.exists():
            shutil.rmtree(store.webview_dir)
    except OSError:
        return  # another window is open: try again next time
    store.update_prefs(apagar_webview=False)


class _Dialogs:
    """The Windows boxes of the window (gui.api.Dialogs, R16)."""

    def __init__(self, webview: ModuleType, window) -> None:
        self._webview = webview
        self._window = window

    def choose_folder(self, start: str | None) -> str | None:
        first = start or str(winsys.documents_dir() or "")
        return self._ask(self._webview.FileDialog.FOLDER, directory=first)

    def open_list(self, start: str) -> str | None:
        return self._ask(self._webview.FileDialog.OPEN, directory=start, file_types=(LISTS,))

    def save_list(self, start: str, name: str) -> str | None:
        return self._ask(self._webview.FileDialog.SAVE, directory=start, save_filename=name,
                         file_types=(LISTS,))

    def _ask(self, kind, **options) -> str | None:
        chosen = self._window.create_file_dialog(kind, **options)
        if not chosen:
            return None
        return chosen if isinstance(chosen, str) else str(chosen[0])


def dropped_paths(event: dict) -> list[str]:
    """The full paths of what was dropped; WebView2 gives them as pywebviewFullPath (R16)."""
    files = (event.get("dataTransfer") or {}).get("files") or []
    return [f["pywebviewFullPath"] for f in files
            if isinstance(f, dict) and f.get("pywebviewFullPath")]


def _on_drop(window):
    """The page knows which area it was dropped on; Python only gives the paths (FR-005)."""

    def handler(event: dict) -> None:
        data = json.dumps({"paths": dropped_paths(event)}, ensure_ascii=False)
        window.evaluate_js(f"window.searchpdf && window.searchpdf.onDrop({data})")

    return handler


class _Quiet:
    """The WebView2 options of 014 R9, and what was seen of them (for the measurement mode)."""

    def __init__(self) -> None:
        self.environment = "default"
        self.settings: dict[str, bool | None] = dict.fromkeys(QUIET_SETTINGS.values())
        self.browser_pid: int | None = None
        self.errors: list[str] = []

    def install(self) -> bool:
        """Patch pywebview's WebView2; any failure leaves it as it was."""
        try:
            import webview.platforms.edgechromium as chromium  # noqa: PLC0415 - like webview

            self._install(chromium)
        except Exception as error:  # noqa: BLE001 - the window opens as before (R9)
            self.errors.append(f"install: {error}"[:300])
            return False
        return True

    def _install(self, chromium: ModuleType) -> None:
        from Microsoft.Web.WebView2.Core import (  # noqa: PLC0415 - loaded by pywebview
            CoreWebView2Environment,
            CoreWebView2EnvironmentOptions,
        )
        from System import Action  # noqa: PLC0415
        from System.Threading.Tasks import Task, TaskScheduler  # noqa: PLC0415

        quiet = self
        base = chromium.WebView2
        original_ready = chromium.EdgeChrome.on_webview_ready

        class QuietWebView2(base):  # type: ignore[misc, valid-type] - a .NET class
            __namespace__ = "SearchPDF.Window"

            def EnsureCoreWebView2Async(self, environment):  # noqa: N802 - .NET name
                """The environment with crash reports of our own, that is: none (R9)."""
                if environment is not None:
                    return base.EnsureCoreWebView2Async(self, environment)
                if getattr(self, "_spdf_asked", False):
                    return None  # pywebview asks again while ours is being created
                self._spdf_asked = True
                try:
                    props = self.CreationProperties
                    options = CoreWebView2EnvironmentOptions(
                        props.AdditionalBrowserArguments, None, None, False, None)
                    options.IsCustomCrashReportingEnabled = True
                    task = CoreWebView2Environment.CreateAsync(
                        props.BrowserExecutableFolder, props.UserDataFolder, options)
                except Exception as error:  # noqa: BLE001
                    quiet.errors.append(f"environment: {error}"[:300])
                    return base.EnsureCoreWebView2Async(self, None)

                def created(done) -> None:
                    try:
                        made = done.Result
                        quiet.environment = "custom"
                    except Exception as error:  # noqa: BLE001
                        quiet.errors.append(f"environment: {error}"[:300])
                        made = None
                    base.EnsureCoreWebView2Async(self, made)

                task.ContinueWith(Action[Task[CoreWebView2Environment]](created),
                                  TaskScheduler.FromCurrentSynchronizationContext())
                return task

        def on_webview_ready(chrome, sender, args) -> None:
            """Before pywebview loads the first page."""
            if args.IsSuccess:
                quiet.settle(sender.CoreWebView2)
            original_ready(chrome, sender, args)

        chromium.WebView2 = QuietWebView2
        chromium.EdgeChrome.on_webview_ready = on_webview_ready

    def settle(self, core) -> None:
        try:
            settings = core.Settings
            for name, key in QUIET_SETTINGS.items():
                setattr(settings, name, False)
                self.settings[key] = bool(getattr(settings, name))
            self.browser_pid = int(core.BrowserProcessId)
        except Exception as error:  # noqa: BLE001 - the window still opens
            self.errors.append(f"settings: {error}"[:300])

    def report(self) -> dict:
        """What the package test checks: the three settings and the flag of the processes."""
        started = winsys.command_line(self.browser_pid) if self.browser_pid else None
        return {**self.settings, "environment": self.environment,
                "crash_reporting_off": None if started is None else CRASH_FLAG in started,
                "errors": self.errors}


_QUIET: list[_Quiet] = []


def quiet_webview() -> _Quiet:
    """Once per process: pywebview keeps the patched class."""
    if not _QUIET:
        quiet = _Quiet()
        quiet.install()
        _QUIET.append(quiet)
    return _QUIET[0]


class _Smoke:
    """The opening measurement: times in seconds since the process started."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.times: dict[str, float | None] = {"window_created": None, "screen_ready": None,
                                              "search_loaded": None}
        self.window = None
        self.quiet: _Quiet | None = None

    def mark(self, name: str) -> None:
        self.times[name] = winsys.process_age()

    def on_ready(self, api: GuiApi) -> None:
        self.mark("screen_ready")
        threading.Thread(target=self._finish, args=(api,), daemon=True).start()

    def _finish(self, api: GuiApi) -> None:
        if api._loaded.wait(SMOKE_TIMEOUT) and api._search_loaded():
            self.mark("search_loaded")
        try:
            found = dict(self.times)
            if self.quiet is not None:
                found["webview2"] = self.quiet.report()
            self.path.write_text(json.dumps(found, indent=2), encoding="utf-8")
        finally:
            if self.window is not None:
                self.window.destroy()


def run(store: WindowStore | None = None, *, smoke: str | None = None,
        webview: ModuleType | None = None) -> int:
    """Open the window and return when it closes."""
    quiet = None
    if webview is None:
        import webview  # noqa: PLC0415 - imported only here (R4), as late as possible (R15)

        quiet = quiet_webview()
    store = store if store is not None else WindowStore()
    clear_webview_data(store)
    measure = _Smoke(Path(smoke)) if smoke else None
    if measure is not None:
        measure.quiet = quiet

    api_box: dict[str, GuiApi] = {}

    def on_ready() -> None:
        if measure is not None:
            measure.on_ready(api_box["api"])
        else:  # the first page shows fast: the preview process is already open (SC-013)
            threading.Thread(target=api_box["api"]._viewer.open, daemon=True).start()

    # spdf-gui.exe already has its own identity and icon, and the app of the Store its package's:
    # another one would part the window from its icon in the Start menu (014 R10).
    if not getattr(sys, "frozen", False) and places.package_family() is None:
        winsys.set_app_id(APP_ID)
    api = GuiApi(store, on_ready=on_ready)
    api_box["api"] = api
    width, height = window_size(winsys.work_area())
    window = webview.create_window(
        TITLE, url=INDEX.as_uri(), js_api=api, width=width, height=height,
        min_size=MIN_SIZE, background_color=BACKGROUND[theme(store.prefs())],
        hidden=measure is not None)
    if measure is not None:
        measure.window = window
        measure.mark("window_created")

    def on_closing() -> bool:
        """With a run alive, the page asks first (FR-014); otherwise the window closes.

        This event runs in the thread of the window, and evaluate_js waits for that same
        thread: asked from here, the window would freeze. So another thread asks.
        """
        if api._session.alive and not api._closing:
            threading.Thread(target=window.evaluate_js, args=(ASK_TO_CLOSE,),
                             name="spdf-gui-close", daemon=True).start()
            return False
        return True

    window.events.closing += on_closing

    def paint_title_bar(dark: bool) -> None:
        winsys.title_bar(window.native.Handle.ToInt32(), dark,
                         *TITLE_BAR["escuro" if dark else "claro"])

    api._title_bar = paint_title_bar
    # Already in the color of the theme when the window appears; then the page tells the changes.
    window.events.before_show += lambda: paint_title_bar(theme(store.prefs()) == "escuro")

    def on_loaded() -> None:
        """The drop of the whole page; each load of the page registers it again."""
        handler = webview.dom.DOMEventHandler(_on_drop(window), prevent_default=True)
        window.dom.document.events.drop += handler

    if measure is None:
        window.events.loaded += on_loaded
    api._dialogs = _Dialogs(webview, window)
    # After confirm_close() has answered the page, which goes away with the window.
    api._close = lambda: threading.Timer(CLOSE_DELAY, window.destroy).start()
    store.webview_dir.mkdir(parents=True, exist_ok=True)
    webview.start(gui="edgechromium", http_server=False, private_mode=False,
                  storage_path=str(store.webview_dir), icon=str(ICON))
    # A run slower than the limit of confirm_close: the window is gone, but the PDF being
    # written is finished before the process ends.
    api._viewer.close()
    api._session.close_and_wait(END_TIMEOUT)
    return 0
