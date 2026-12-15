"""The bridge between the screen and Python (013 contracts/bridge.md, research R4).

Each public method of GuiApi becomes window.pywebview.api.<method>(...) on the page, so only
bridge methods are public; the state is private and guarded by a lock (pywebview runs each
call in its own thread). bootstrap() answers without importing spdf.search (R15): the search
is loaded in the background after ready(), and the calls that need it wait for that load.

Errors never reach the page as text: a known one becomes {"error": {"code", "field",
"params"}}, an unexpected one writes a record (spdf.gui.records) and becomes
{"error": {"code": "unexpected", "details_file"}} (FR-028).
"""

from __future__ import annotations

import functools
import importlib
import os
import threading
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any, Protocol

from spdf import __version__
from spdf.gui import winsys
from spdf.gui.records import Records
from spdf.gui.runs import Busy, RunRefused, RunSession
from spdf.gui.store import WindowStore
from spdf.shared.edition import current_edition
from spdf.shared.guard import GuardViolation

APP_NAME = "SearchPDF"
CLOSE_TIMEOUT = 8.0  # seconds; a run with OCR stops in up to 5 s (SC-004)
REPORT_NAME = "relatorio.csv"  # spdf.report.csv_report.REPORT_NAME (the window never imports report)


class Dialogs(Protocol):
    """The Windows boxes, given by spdf.gui.app (which owns the webview window)."""

    def choose_folder(self, start: str | None) -> str | None: ...


class BridgeError(Exception):
    """A known error for the page: a code, maybe the form field, and parameters."""

    def __init__(self, code: str, *, field: str | None = None,
                 params: dict[str, Any] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.field = field
        self.params = params or {}

    def to_json(self) -> dict:
        return {"code": self.code, "field": self.field, "params": self.params}


def bridge(operation: str):
    """The error envelope of a bridge method (contracts/bridge.md §1)."""

    def decorate(method):
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            try:
                return method(self, *args, **kwargs)
            except BridgeError as exc:
                return {"error": exc.to_json()}
            except Exception as exc:
                details = self._records.error(operation, exc)
                return {"error": {"code": "unexpected",
                                  "details_file": str(details) if details else None}}

        return wrapper

    return decorate


def _load_search() -> ModuleType:
    return importlib.import_module("spdf.search")


def _edition() -> str:
    try:
        edition = current_edition()
    except RuntimeError:
        return "desconhecida"
    return edition.name if edition is not None else "instalação Python"


_DETAIL_CODES = ("regex_invalid", "term_invalid")


class GuiApi:
    """js_api of the window."""

    def __init__(self, store: WindowStore | None = None, *,
                 loader: Callable[[], ModuleType] = _load_search,
                 on_ready: Callable[[], None] | None = None,
                 dialogs: Dialogs | None = None,
                 startfile: Callable[[str], None] | None = None,
                 close: Callable[[], None] | None = None) -> None:
        self._store = store if store is not None else WindowStore()
        self._dialogs = dialogs
        self._close = close
        self._closing = False  # confirmed by the person: the window may close
        self._startfile = startfile if startfile is not None else getattr(os, "startfile", None)
        self._records = Records(self._store)
        self._session = RunSession(self._records)
        self._lock = threading.RLock()
        self._loader = loader
        self._on_ready = on_ready
        self._ready_seen = False
        self._load_started = False
        self._loaded = threading.Event()
        self._search: ModuleType | None = None
        self._load_error: BaseException | None = None

    # -- opening ------------------------------------------------------------------------
    @bridge("bootstrap")
    def bootstrap(self) -> dict:
        prefs = self._store.prefs()
        history = self._store.history_view()
        last_output = history["pastas_destino"][0]["path"] if history["pastas_destino"] \
            else str(winsys.first_output_dir())
        last_input = history["pastas_pdf"][0]["path"] if history["pastas_pdf"] else None
        return {
            "app": APP_NAME,
            "version": __version__,
            "edition": _edition(),
            "prefs": {"tema": prefs.tema, "lembrar_termos": prefs.lembrar_termos,
                      "log_completo": prefs.log_completo},
            "system": {"dark": winsys.system_dark(), "text_scale": winsys.text_scale(),
                       "cpu_count": winsys.cpu_count()},
            "defaults": {"output_dir": last_output, "input_dir": last_input},
            "history": history,
        }

    @bridge("ready")
    def ready(self) -> dict:
        with self._lock:
            first = not self._ready_seen
            self._ready_seen = True
        if first:
            self._start_loading()
            if self._on_ready is not None:
                self._on_ready()
        return {"ok": True}

    def _start_loading(self) -> None:
        with self._lock:
            if self._load_started:
                return
            self._load_started = True
        threading.Thread(target=self._load, name="spdf-gui-load", daemon=True).start()

    def _load(self) -> None:
        try:
            self._search = self._loader()
        except BaseException as exc:  # reported by the next call that needs the search
            self._load_error = exc
        finally:
            self._loaded.set()

    def _search_module(self) -> ModuleType:
        """spdf.search, waiting for the background load (started now if ready() was not)."""
        self._start_loading()
        self._loaded.wait()
        if self._search is None:
            raise RuntimeError("a busca não pôde ser carregada") from self._load_error
        return self._search

    def _search_loaded(self) -> bool:
        return self._loaded.is_set() and self._search is not None

    # -- form ---------------------------------------------------------------------------
    def _settings(self) -> tuple[dict[str, Any], list[str]]:
        listing = self._search_module().list_settings()
        values = {view.key.name: view.value for view in listing.settings}
        return values, [w.message for w in listing.warnings]

    @bridge("options")
    def options(self) -> dict:
        search = self._search_module()
        values, warnings = self._settings()
        engines = search.engine_list(str(values["ocr.engine"]))
        return {
            "mode": "normalized",
            "ocr": bool(values["ocr.enabled"]),
            "ocr_engine": values["ocr.engine"],
            "ocr_dpi": values["ocr.dpi"],
            "ocr_rotate": values["ocr.rotate"],
            "ocr_min_chars": values["ocr.min_chars"],
            "fuzzy": bool(values["fuzzy.enabled"]),
            "fuzzy_threshold": values["fuzzy.threshold"],
            "workers": values["run.workers"],
            "engines": [{"name": e.name, "ready": e.ready, "is_default": e.is_default}
                        for e in engines],
            "warnings": warnings,
        }

    def _form_defaults(self):
        from spdf.gui.form import FormDefaults

        values, _ = self._settings()
        return FormDefaults(
            ocr=bool(values["ocr.enabled"]), ocr_engine=str(values["ocr.engine"]),
            ocr_rotate=str(values["ocr.rotate"]), fuzzy=bool(values["fuzzy.enabled"]),
            fuzzy_threshold=int(values["fuzzy.threshold"]),
            log_completo=self._store.prefs().log_completo)

    def _prepare(self, form: dict, kind: str, records: Records | None = None):
        """SearchForm -> SearchRequest -> prepare_extract / prepare_find, as BridgeError."""
        search = self._search_module()
        from spdf.gui.form import form_to_request

        try:
            request = form_to_request(form, self._form_defaults(), records,
                                      need_output=kind == "extract")
            prepare = search.prepare_extract if kind == "extract" else search.prepare_find
            prepared = prepare(request)
        except search.SearchUsageError as exc:
            params = {"detail": exc.message} if exc.code in _DETAIL_CODES else {}
            raise BridgeError(exc.code, field=exc.field, params=params) from exc
        options = prepared.options
        if getattr(options, "ocr", False):
            try:
                search.validate_ocr(options)
            except ValueError as exc:
                raise BridgeError("engine_missing", field="ocr",
                                  params={"engine": search.engine_name(options)}) from exc
        return prepared

    @bridge("validate")
    def validate(self, form: dict, kind: str = "extract") -> dict:
        if kind not in ("extract", "review"):
            raise ValueError(f"tipo de conferência desconhecido: {kind!r}")
        self._prepare(form, kind)
        return {"ok": True}

    # -- runs ---------------------------------------------------------------------------
    @bridge("start_run")
    def start_run(self, kind: str, payload: dict) -> dict:
        if kind == "extract":
            return self._start_extract(payload["form"])
        raise ValueError(f"execução desconhecida: {kind!r}")

    def _start_extract(self, form: dict) -> dict:
        search = self._search_module()
        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            prepared = self._prepare(form, "extract", self._records)
            options = prepared.options
            history = (str(options.input_dir), str(options.output_dir), options.target)

            def target(listener, control):
                try:
                    return search.run_extract(options, listener, control)
                except GuardViolation as exc:  # a last-moment refusal, before anything is written
                    raise RunRefused("input_protected", field="output_dir") from exc

            def finish(report) -> dict:
                return self._paths_of(report, options.write_report)

            try:
                run_id = self._session.start("extract", target,
                                             on_event=self._remember_on_start(*history),
                                             finish=finish)
            except Busy as exc:
                raise BridgeError("busy") from exc
        return {"run_id": run_id}

    def _remember_on_start(self, input_dir: str, output_dir: str | None, term: str):
        """The history is written when the run really starts (run_started), not before."""

        def on_event(event) -> None:
            if event.kind == "run_started":
                self._store.remember_run(input_dir, output_dir, term)

        return on_event

    @staticmethod
    def _paths_of(report, write_report: bool) -> dict:
        run_dir = getattr(report, "output_run_dir", None)
        report_file = None
        if run_dir is not None and write_report and (Path(run_dir) / REPORT_NAME).is_file():
            report_file = str(Path(run_dir) / REPORT_NAME)
        return {"output_dir": str(run_dir) if run_dir is not None else None,
                "report_file": report_file}

    @bridge("next_events")
    def next_events(self, run_id: int, after: int) -> dict:
        return self._session.next_events(int(run_id), int(after))

    @bridge("answer")
    def answer(self, question_id: int, yes: bool) -> dict:
        """The pending question; an answer to one that is no longer pending is ignored."""
        self._session.answer(int(question_id), bool(yes))
        return {"ok": True}

    @bridge("stop")
    def stop(self, run_id: int) -> dict:
        """control.cancel(StopReason.CANCEL); asking again changes nothing (012 FR-012)."""
        self._session.stop(int(run_id))
        return {"ok": True}

    @bridge("confirm_close")
    def confirm_close(self) -> dict:
        """ "Parar e fechar": stop the run, wait for it and close the window (FR-014)."""
        self._session.close_and_wait(CLOSE_TIMEOUT)
        self._closing = True
        if self._close is not None:
            self._close()
        return {"ok": True}

    # -- window data --------------------------------------------------------------------
    @bridge("clear_history")
    def clear_history(self) -> dict:
        self._store.clear_history()
        return {"ok": True}

    # -- Windows ------------------------------------------------------------------------
    def _openable(self, kind: str, path: Path) -> bool:
        if kind == "folder":
            return path.is_dir()
        if kind == "report":
            return path.is_file() and path.suffix.lower() == ".csv"
        if kind == "pdf":
            return path.is_file() and path.suffix.lower() == ".pdf"
        if kind == "details":
            folders = (self._store.errors_dir.resolve(), self._store.logs_dir.resolve())
            return path.is_file() and path.resolve().parent in folders
        raise ValueError(f"tipo de caminho desconhecido: {kind!r}")

    @bridge("open_path")
    def open_path(self, kind: str, path: str) -> dict:
        """Open with the Windows default program (Explorer, Excel, the PDF reader, Notepad)."""
        target = Path(path)
        if not self._openable(kind, target):
            if target.exists():
                raise ValueError(f"{kind} não pode abrir {path!r}")
            raise BridgeError("missing")
        if self._startfile is None:
            raise RuntimeError("abrir arquivos só existe no Windows")
        self._startfile(str(target))
        return {"ok": True}

    @bridge("choose_folder")
    def choose_folder(self, field: str, start: str | None = None) -> dict:
        if field not in ("input_dir", "output_dir", "fill_dir"):
            raise ValueError(f"campo desconhecido: {field!r}")
        if self._dialogs is None:
            raise RuntimeError("a janela ainda não está pronta para a caixa de pastas")
        folder = start if start and os.path.isdir(start) else None
        chosen = self._dialogs.choose_folder(folder)
        return {"path": chosen} if chosen else {"cancelled": True}
