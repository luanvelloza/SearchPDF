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
import threading
from collections.abc import Callable
from types import ModuleType
from typing import Any

from spdf import __version__
from spdf.gui import winsys
from spdf.gui.records import Records
from spdf.gui.runs import RunSession
from spdf.gui.store import WindowStore
from spdf.shared.edition import current_edition

APP_NAME = "SearchPDF"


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
                 on_ready: Callable[[], None] | None = None) -> None:
        self._store = store if store is not None else WindowStore()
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
