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

import dataclasses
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
from spdf.gui.lists import FoundList, list_error_detail, list_notice, page_rows
from spdf.gui.pages import MAX_WIDTH, MIN_WIDTH, PageViewer
from spdf.gui.records import Records
from spdf.gui.runs import Busy, RunRefused, RunSession
from spdf.gui.store import WindowStore
from spdf.shared import (
    KEEP_TEXT_CHOICES,
    InputGuard,
    MatchMode,
    clean_user_path,
    links,
    resolve,
    strip_extended,
)
from spdf.shared.edition import current_edition
from spdf.shared.guard import GuardViolation

APP_NAME = "SearchPDF"
CLOSE_TIMEOUT = 8.0  # seconds; a run with OCR stops in up to 5 s (SC-004)
REPORT_NAME = "relatorio.csv"  # spdf.report.csv_report.REPORT_NAME (the window never imports report)


class Dialogs(Protocol):
    """The Windows boxes, given by spdf.gui.app (which owns the webview window)."""

    def choose_folder(self, start: str | None) -> str | None: ...

    def open_list(self, start: str) -> str | None: ...

    def save_list(self, start: str, name: str) -> str | None: ...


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


def _key(path: str | os.PathLike[str]) -> str:
    return os.path.normcase(strip_extended(path))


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
        self._title_bar: Callable[[bool], None] | None = None
        self._closing = False  # confirmed by the person: the window may close
        self._startfile = startfile if startfile is not None else getattr(os, "startfile", None)
        self._records = Records(self._store)
        self._session = RunSession(self._records)
        self._lock = threading.RLock()
        self._list: FoundList | None = None  # the last list shown
        self._viewer = PageViewer()
        self._shown: dict[str, set[int]] = {}  # PDFs of the lists of this window: pages via OCR
        self._list_dir: str | None = None  # where the last list was opened or saved
        self._loader = loader
        self._on_ready = on_ready
        self._ready_seen = False
        self._load_started = False
        self._loaded = threading.Event()
        self._search: ModuleType | None = None
        self._load_error: BaseException | None = None
        self._legacy_pages = 0  # readable text of an older version, deleted at this opening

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
            "prefs": self._window_prefs(prefs),
            "system": {"dark": winsys.system_dark(), "text_scale": winsys.text_scale(),
                       "cpu_count": winsys.cpu_count()},
            "defaults": {"output_dir": last_output, "input_dir": last_input,
                         "first_output_dir": str(winsys.first_output_dir())},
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
            self._clean_legacy_data(self._search)
        except BaseException as exc:  # reported by the next call that needs the search
            self._load_error = exc
        finally:
            self._loaded.set()

    def _clean_legacy_data(self, search: ModuleType) -> None:
        """What older versions left readable (014 FR-012); a problem never stops the window."""
        try:
            self._legacy_pages = search.clean_legacy_data()
        except Exception as exc:
            self._records.error("clean_legacy_data", exc)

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
    def _settings(self) -> dict[str, Any]:
        return {view.key.name: view.value
                for view in self._search_module().list_settings().settings}

    @staticmethod
    def _config_problem(listing) -> str | None:
        """ "unreadable": only the defaults are in effect; "values": some of the file is ignored."""
        kinds = {w.kind.value for w in listing.warnings}
        return None if not kinds else "unreadable" if "unreadable" in kinds else "values"

    @bridge("options")
    def options(self) -> dict:
        search = self._search_module()
        listing = search.list_settings()
        values = {view.key.name: view.value for view in listing.settings}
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
            "config_problem": self._config_problem(listing),
            "legacy_pages": self._legacy_pages,
            "keep_text": values["ocr.keep_text"],
            "kept_pages": search.kept_pages(),
        }

    def _form_defaults(self):
        from spdf.gui.form import FormDefaults

        values = self._settings()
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

    @staticmethod
    def _keep_answered(prepared, uses_ocr: bool, *, needs_keep: bool = False) -> None:
        """Nothing that reads scanned pages starts before "keep the text?" has an answer (014
        contracts/janela.md §5); the fill only runs keeping it (§3)."""
        choice = prepared.settings.keep_text
        if uses_ocr and choice == "ask":
            raise BridgeError("keep_text_needed")
        if needs_keep and choice != "yes":
            raise BridgeError("keep_text_no")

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
        if kind == "review":
            return self._start_review(payload["form"])
        if kind == "extract_marked":
            return self._start_marked(payload)
        if kind == "check_list":
            return self._start_check(payload["path"])
        if kind == "fill":
            return self._start_fill(payload)
        raise ValueError(f"execução desconhecida: {kind!r}")

    def _start_extract(self, form: dict) -> dict:
        search = self._search_module()
        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            prepared = self._prepare(form, "extract", self._records)
            options = prepared.options
            self._keep_answered(prepared, options.ocr)
            history = (str(options.input_dir), str(options.output_dir), options.target)

            def finish(report) -> dict:
                return {**self._paths_of(report, options.write_report),
                        **self._show(report, options)}

            return self._start("extract", functools.partial(search.run_extract, options),
                               self._remember_on_start(*history), finish)

    def _start(self, kind: str, run: Callable, on_event, finish: Callable[[Any], dict]) -> dict:
        """Start ``run(listener, control)``, one of the pipelines with its options."""

        def target(listener, control):
            try:
                return run(listener, control)
            except GuardViolation as exc:  # a last-moment refusal, before anything is written
                raise RunRefused("input_protected", field="output_dir") from exc

        try:
            return {"run_id": self._session.start(kind, target, on_event=on_event,
                                                  finish=finish)}
        except Busy as exc:
            raise BridgeError("busy") from exc

    # -- the list: review, marked pages and saved lists (research R7) ----------------------
    def _start_review(self, form: dict) -> dict:
        """ "Revisar antes de extrair": run_find; the list comes with ``done``."""
        search = self._search_module()
        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            prepared = self._prepare(form, "review", self._records)
            options = prepared.options
            self._keep_answered(prepared, options.ocr)
            output_dir = self._usable_output(form)

            def finish(report) -> dict:
                return self._keep_list(report, options, (options.input_dir,), options.input_dir,
                                       options.ocr_rotate if options.ocr else None)

            return self._start("review", functools.partial(search.run_find, options),
                               self._remember_on_start(str(options.input_dir), output_dir,
                                                       options.target), finish)

    def _usable_output(self, form: dict) -> str | None:
        """The destination of a review, to remember as the folder of the PDFs is (FR-025).

        The review does not need it: an empty or refused one is only not remembered.
        """
        try:
            return str(self._prepare(form, "extract").options.output_dir)
        except BridgeError:
            return None

    def _keep_list(self, report, options, folders: tuple[Path, ...], list_dir: Path,
                   ocr_rotate: str | None = None) -> dict:
        self._list = FoundList(self._session.run_id, report, options.target, options.mode,
                               folders, list_dir, ocr_rotate)
        return {"list_rows": page_rows(report), "notice": list_notice(report),
                **self._show(report, options)}

    def _show(self, report, options) -> dict:
        """The pages of this report may be seen (render_page), and the rule that found them."""
        for pdf, match in report.matches:
            pages = self._shown.setdefault(_key(pdf.path), set())
            if match.via_ocr:
                pages.add(match.page_number)
        return {"rule": {"term": options.target, "mode": options.mode.value,
                         "threshold": options.fuzzy_threshold}}

    def _found_list(self, run_id: int) -> FoundList:
        found = self._list
        if found is None or found.run_id != int(run_id):
            raise BridgeError("not_listed")
        return found

    def _list_run(self, plan, guard: InputGuard, ocr_rotate: str | None = None, **choices):
        """The run_extract_list of a plan, prepared as ``extract --from-csv`` prepares it."""
        search = self._search_module()
        log = self._records.new_log() if self._store.prefs().log_completo else None
        request = search.SearchRequest(
            term=plan.term, input_dir=str(plan.path.parent), exact=plan.mode is MatchMode.EXACT,
            regex=plan.mode is MatchMode.REGEX, from_list=True,
            log_file=str(log) if log else None, **choices)
        try:
            prepared = search.prepare_extract(request, guard=guard, list_path=plan.path)
        except search.SearchUsageError as exc:
            params = {"detail": exc.message} if exc.code in _DETAIL_CODES else {}
            raise BridgeError(exc.code, field=exc.field, params=params) from exc
        options = dataclasses.replace(prepared.options, from_csv=plan.path,
                                      mode_source=plan.mode_source,
                                      ocr_rotate=ocr_rotate or prepared.options.ocr_rotate)
        engines = search.list_engines(options, plan)
        for engine in engines:
            try:
                search.validate_ocr(dataclasses.replace(options, ocr=True, ocr_engine=engine))
            except ValueError as exc:
                raise BridgeError("list_engine_missing", params={"engine": engine}) from exc
        self._keep_answered(prepared, options.ocr or bool(engines))
        return options, functools.partial(search.run_extract_list, options, plan)

    def _start_marked(self, payload: dict) -> dict:
        """ "Extrair as marcadas": extract --from-csv with a list of only these pages, in memory."""
        search = self._search_module()
        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            found = self._found_list(payload["run_id"])
            if not payload["ids"]:
                raise ValueError("nenhuma página marcada")
            output_dir = str(payload.get("output_dir") or "").strip()
            if not output_dir:
                raise BridgeError("output_empty", field="output_dir")
            plan = search.plan_from_rows(found.report, payload["ids"], found.term, found.mode,
                                         found.list_dir)
            options, run = self._list_run(
                plan, found.guard, output_dir=output_dir, ocr_rotate=found.ocr_rotate,
                per_page=bool(payload.get("per_page", False)),
                write_report=bool(payload.get("write_report", True)))

            def finish(report) -> dict:
                return {**self._paths_of(report, options.write_report),
                        "notice": list_notice(report), **self._show(report, options)}

            return self._start("extract_marked", run, self._remember_on_start(
                None, str(options.output_dir), None), finish)

    def _start_check(self, path: str) -> dict:
        """ "Abrir uma lista salva": check its pages now, before extracting (FR-018)."""
        search = self._search_module()
        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            try:
                plan = search.build_list_plan(search.read_list(resolve(clean_user_path(path))))
            except (search.ListFormatError, search.ListUsageError) as exc:
                raise BridgeError("list_unusable",
                                  params={"detail": list_error_detail(str(exc))}) from exc
            # Nothing is written in a dry run: no output folder to protect from.
            options, run = self._list_run(plan, InputGuard(from_list=True), dry_run=True)
            self._list_dir = str(plan.path.parent)

            def finish(report) -> dict:
                return self._keep_list(report, options, plan.folders, plan.path.parent)

            return self._start("check_list", run, None, finish)

    # -- scanned pages (US5) ---------------------------------------------------------------
    def _start_fill(self, form: dict) -> dict:
        """ "Preparar uma pasta": run_fill, as ``spdf ocr fill``; "Agora não" is its dry run."""
        search = self._search_module()
        from spdf.gui.form import form_to_fill_request

        with self._lock:
            if self._session.alive:
                raise BridgeError("busy")
            log = self._records if self._store.prefs().log_completo else None
            try:
                prepared = search.prepare_fill(form_to_fill_request(form, log))
            except search.SearchUsageError as exc:
                raise BridgeError(exc.code, field=exc.field) from exc
            options = prepared.options
            try:
                search.validate_ocr(options)
            except ValueError as exc:
                raise BridgeError("fill_engine_missing",
                                  params={"engine": search.engine_name(options)}) from exc
            self._keep_answered(prepared, True, needs_keep=True)  # "Agora não" keeps a sample

            def run(listener, control):
                try:
                    return search.run_fill(options, listener, control)
                except search.FillCapacityError as exc:
                    raise RunRefused("fill_too_big", params={
                        "bytes": exc.estimate.bytes_estimated,
                        "limit_bytes": exc.estimate.limit_bytes,
                        "suggested_gb": search.suggested_cap_gb(exc.estimate)}) from exc
                except search.FillUsageError as exc:
                    raise RunRefused("cache_unusable") from exc
                except GuardViolation as exc:  # the text kept would live inside this folder
                    raise RunRefused("cache_inside_input", field="input_dir") from exc

            return self._start("fill", run,
                               self._remember_on_start(str(options.input_dir), None, None),
                               lambda report: {})

    @bridge("ocr_status")
    def ocr_status(self) -> dict:
        """What ``spdf ocr`` shows: the engines, the one in use and the text kept."""
        search = self._search_module()
        values = self._settings()
        engine = str(values["ocr.engine"])
        statuses, stats = search.ocr_status(engine, int(values["ocr.cache_max"]))
        return {
            "engine": engine,
            "engines": [{"name": s.name, "ready": s.ready, "is_default": s.is_default}
                        for s in statuses],
            "size_bytes": stats.size_bytes,
            "limit_bytes": stats.limit_bytes,
            "pages": stats.pages,
            "usage": [{"engine": u.engine, "pages": u.pages, "approx_bytes": u.approx_bytes}
                      for u in stats.engines],
        }

    @bridge("clear_ocr")
    def clear_ocr(self, engine: str | None = None) -> dict:
        """Delete the text kept by one engine, or by all of them (None)."""
        search = self._search_module()
        try:
            result = search.clear_ocr_cache(engine)
        except search.CacheInUseError as exc:
            raise BridgeError("cache_in_use") from exc
        return {"engine": result.engine, "pages": result.pages,
                "freed_bytes": result.freed_bytes, "compacted": result.compacted}

    # -- seeing a page (research R8) ---------------------------------------------------------
    @bridge("render_page")
    def render_page(self, request: dict) -> dict:
        """One page of a PDF of a list of this window, drawn by the preview process."""
        pages = self._shown.get(_key(request["path"]))
        if pages is None:
            raise BridgeError("not_listed")
        page = int(request["page"])
        if page < 1:
            raise ValueError(f"página inválida: {page}")
        by_ocr = page in pages  # what was read from the image has no positions (R9)
        result = self._viewer.view({
            "path": request["path"], "page": page,
            "width_px": max(MIN_WIDTH, min(MAX_WIDTH, round(request["width_px"]))),
            "highlight": None if by_ocr else request.get("highlight"),
            "request_id": int(request["request_id"])})
        if by_ocr and result["status"] == "ok":
            result["highlight_status"] = "ocr"
        return result

    @bridge("save_list")
    def save_list(self, run_id: int, ids: list[int]) -> dict:
        """ "Salvar lista…": the marked pages, as find --csv writes them (FR-018)."""
        search = self._search_module()
        found = self._found_list(run_id)
        if not ids:
            raise ValueError("nenhuma página marcada")
        start = self._lists_folder()
        name = search.list_file(Path(start), found.term, found.mode, as_folder=True).name
        chosen = self._windows_boxes().save_list(start, name)
        if not chosen:
            return {"cancelled": True}
        path = Path(chosen)
        if path.suffix.lower() != ".csv":
            path = path.with_name(path.name + ".csv")
        try:
            saved = search.save_find_list(found.report, ids, path, found.term, found.mode,
                                          found.guard)
        except FileExistsError as exc:
            raise BridgeError("exists") from exc
        except GuardViolation as exc:
            raise BridgeError("list_inside_input") from exc
        except OSError as exc:
            raise BridgeError("list_not_saved") from exc
        self._list_dir = str(saved.parent)
        return {"path": strip_extended(saved)}

    @bridge("choose_list")
    def choose_list(self) -> dict:
        chosen = self._windows_boxes().open_list(self._lists_folder())
        return {"path": chosen} if chosen else {"cancelled": True}

    def _lists_folder(self) -> str:
        if self._list_dir is not None and os.path.isdir(self._list_dir):
            return self._list_dir
        return str(winsys.documents_dir() or Path.home())

    def _windows_boxes(self) -> Dialogs:
        if self._dialogs is None:
            raise RuntimeError("a janela ainda não está pronta para as caixas do Windows")
        return self._dialogs

    def _remember_on_start(self, input_dir: str | None, output_dir: str | None,
                           term: str | None):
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

    # -- preferences (US6) --------------------------------------------------------------
    @bridge("settings")
    def settings(self) -> dict:
        """The keys of ``spdf config``, read from the file now (it may have changed outside)."""
        search = self._search_module()
        listing = search.list_settings()
        values = {view.key.name: view.value for view in listing.settings}
        return {
            "settings": [{
                "name": view.key.name, "value": view.value, "default": view.key.default,
                "source": view.source.value, "changed": view.value != view.key.default,
                "description": view.key.description, "min": view.key.minimum,
                "max": view.key.maximum, "choices": list(view.key.choices),
            } for view in listing.settings],
            "problem": self._config_problem(listing),
            "warnings": [{"kind": w.kind.value, "key": w.key} for w in listing.warnings],
            "engines": [{"name": e.name, "ready": e.ready}
                        for e in search.engine_list(str(values["ocr.engine"]))],
            "cache_bytes": search.ocr_cache_usage(),
        }

    def _change_settings(self, change: Callable[[], object], name: str | None = None) -> dict:
        """One change to config.toml, then every key as it is now."""
        search = self._search_module()
        try:
            with self._lock:  # two changes at once would lose one of them
                change()
        except search.ConfigUsageError as exc:
            view = next((v for v in search.list_settings().settings if v.key.name == name), None)
            if view is None:
                raise
            raise BridgeError("invalid_value", field=name, params={
                "min": view.key.minimum, "max": view.key.maximum,
                "choices": list(view.key.choices)}) from exc
        except search.ConfigFileError as exc:
            if self._config_problem(search.list_settings()) == "unreadable":
                raise BridgeError("config_unreadable") from exc
            raise BridgeError("config_not_saved") from exc
        return self.settings()

    @bridge("update_setting")
    def update_setting(self, name: str, value: str) -> dict:
        """As ``spdf config set``: the same rules and the same file."""
        search = self._search_module()
        return self._change_settings(lambda: search.update_setting(name, str(value)), name)

    @bridge("set_keep_text")
    def set_keep_text(self, value: str, clear: bool = False) -> dict:
        """The answer to "keep the text read?" (ask, yes or no), saved as ``spdf config set
        ocr.keep_text``; ``clear`` also deletes the text already kept (Apagar)."""
        search = self._search_module()
        if value not in KEEP_TEXT_CHOICES:
            raise ValueError(f"escolha desconhecida: {value!r}")
        result = self._change_settings(lambda: search.update_setting("ocr.keep_text", value),
                                       "ocr.keep_text")
        cleared = 0
        if clear:
            try:
                cleared = search.clear_ocr_cache(None).pages
            except search.CacheInUseError as exc:
                raise BridgeError("cache_in_use") from exc
        return {**result, "keep_text": value, "kept_pages": search.kept_pages(),
                "cleared_pages": cleared}

    @bridge("reset_setting")
    def reset_setting(self, name: str) -> dict:
        search = self._search_module()
        return self._change_settings(lambda: search.reset_setting(name), name)

    @bridge("reset_settings")
    def reset_settings(self) -> dict:
        """Every key back to the default: the way out of an unreadable file (kept as a copy)."""
        return self._change_settings(self._search_module().reset_all)

    @bridge("window_prefs")
    def window_prefs(self, changes: dict) -> dict:
        """Theme, remember the terms (off erases them, FR-027), the complete log and the width
        of the page beside the list (FR-020)."""
        unknown = set(changes) - {"tema", "lembrar_termos", "log_completo", "previa_largura"}
        if unknown:
            raise ValueError(f"preferência desconhecida: {sorted(unknown)}")
        return self._window_prefs(self._store.update_prefs(**changes))

    @bridge("title_bar")
    def title_bar(self, dark: bool) -> dict:
        """The page changed to the dark or the light theme: the Windows title bar follows."""
        if self._title_bar is not None:
            self._title_bar(bool(dark))
        return {"ok": True}

    @staticmethod
    def _window_prefs(prefs) -> dict:
        return {"tema": prefs.tema, "lembrar_termos": prefs.lembrar_termos,
                "log_completo": prefs.log_completo, "previa_largura": prefs.previa_largura}

    @bridge("records")
    def records(self) -> dict:
        """Space used by erros\\ and logs\\ (FR-034)."""
        return self._records.usage()

    @bridge("clear_records")
    def clear_records(self) -> dict:
        self._records.clear()
        return self._records.usage()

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

    @bridge("open_link")
    def open_link(self, name: object) -> dict:
        """ "Política de privacidade" and "Página do projeto" in the browser (014 §2, §5).

        Only these names: the page never says where a link goes. If the browser does not open,
        the page shows the address to copy.
        """
        address = links.PUBLIC.get(name) if isinstance(name, str) else None
        if address is None:
            raise BridgeError("unknown_link")
        if self._startfile is None:
            return {"opened": False, "address": address}
        try:
            self._startfile(address)
        except OSError:
            return {"opened": False, "address": address}
        return {"opened": True, "address": address}

    @bridge("choose_folder")
    def choose_folder(self, field: str, start: str | None = None) -> dict:
        if field not in ("input_dir", "output_dir", "fill_dir"):
            raise ValueError(f"campo desconhecido: {field!r}")
        folder = start if start and os.path.isdir(start) else None
        chosen = self._windows_boxes().choose_folder(folder)
        return {"path": chosen} if chosen else {"cancelled": True}
