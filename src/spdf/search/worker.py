"""Work done for one PDF inside a worker process: extraction (+ OCR) -> matching, and the
survey and fill of `spdf ocr fill` (011).

The progress by page (012 research R7) leaves through ``_report_page``: into the queue given to
the worker processes, or to the emitter of the main process when it does the work itself. With
OCR, a stop request is checked after each page (research R6): the file ends as interrupted,
without matches, and the next run finds the pages read so far in the OCR cache.
"""

from __future__ import annotations

import contextlib
import dataclasses
import signal
import time
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PurePath
from typing import Any

from spdf.extraction import (
    OcrCache,
    OcrContext,
    OcrSettings,
    OrientationChooser,
    classify_failure,
    iter_listed_pages,
    iter_page_groups,
    load_engine,
    survey_pages,
)
from spdf.matching import FuzzyMatcher, Matcher, build_fuzzy_matcher, build_matcher
from spdf.matching.normalize import NormalizedText
from spdf.shared import (
    FileResult,
    FillFileResult,
    FailureReason,
    FileFailure,
    FillTask,
    ListedFile,
    ListedPage,
    Match,
    MatchMode,
    OcrEngine,
    OcrPageFailure,
    PageText,
    PdfFile,
    SurveyResult,
    UnconfirmedPage,
    UnconfirmedReason,
)


PROGRESS_EVERY = 0.25  # seconds between two page messages of one process (research R7)

_cancel_event: Any = None     # multiprocessing.Event of the run (stop request, research R5)
_progress_queue: Any = None   # multiprocessing.Queue of the page progress (research R7)
_local_run: Any = None        # EventEmitter of the run when the main process does the work
_last_report = 0.0


def init_worker(cancel_event: Any = None, progress_queue: Any = None) -> None:
    """Workers ignore Ctrl+C; the main process coordinates the interruption. They keep the stop
    request and the progress queue of the run, and never wait for the queue when they exit
    (the progress is informative: it may be lost at the end)."""
    global _cancel_event, _progress_queue
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    _cancel_event = cancel_event
    _progress_queue = progress_queue
    if progress_queue is not None:
        progress_queue.cancel_join_thread()


def bind_local_run(emitter: Any) -> None:
    """With a single process (``-w 1``), the work runs in the main process: the progress goes
    straight to ``emitter`` and the stop request is its RunControl (research R5, R7). None
    unbinds, and lets go of the cache: the next run of this process may be in another thread
    (the window, 013), and a SQLite connection only works in the thread that opened it."""
    global _local_run, _last_report
    _local_run = emitter
    _last_report = 0.0
    if emitter is None:
        for cache in _caches.values():
            with contextlib.suppress(Exception):  # opened by another thread: just let it go
                cache.close()
        _caches.clear()
        _choosers.clear()  # the orientation learned is of one run, as in the worker processes


def _stop_requested() -> bool:
    """A stop request for this run (checked between pages read with OCR, research R6)."""
    if _cancel_event is not None and _cancel_event.is_set():
        return True
    if _local_run is not None and _local_run.control.cancelled:
        _local_run.stopping_once()  # with -w 1, "stopping" leaves from here (research R8)
        return True
    return False


def _interrupted(pdf_file: PdfFile) -> FileFailure:
    return FileFailure(pdf_file.relative_path, FailureReason.INTERRUPTED)


def _report_page(relative_path: PurePath, page: int, done: int, total: int) -> None:
    """One page read by OCR: at most one message every PROGRESS_EVERY seconds per process,
    plus the one of the last page of the file."""
    global _last_report
    if _progress_queue is None and _local_run is None:
        return
    now = time.monotonic()
    if done < total and now - _last_report < PROGRESS_EVERY:
        return
    _last_report = now
    if _progress_queue is not None:
        try:
            _progress_queue.put_nowait((relative_path, page, done, total))
        except Exception:  # noqa: BLE001 - a lost progress message never fails the file
            pass
    else:
        _local_run.page(relative_path, page, done, total)


@lru_cache(maxsize=4)
def _matcher(mode: MatchMode, target: str) -> Matcher:
    return build_matcher(mode, target)


@lru_cache(maxsize=16)  # extract --from-csv may use a few thresholds per run (010 R8)
def _fuzzy(target: str, threshold: int) -> FuzzyMatcher:
    return build_fuzzy_matcher(target, threshold)


@lru_cache(maxsize=2)
def _engine(name: str) -> OcrEngine:
    """One engine instance per process (models load once)."""
    return load_engine(name)


_caches: dict[str, OcrCache] = {}
_choosers: dict[str, OrientationChooser] = {}


def _chooser(settings: OcrSettings) -> OrientationChooser:
    """One orientation chooser per process, so learning spans the files of a run."""
    if settings.rotate not in _choosers:
        _choosers[settings.rotate] = OrientationChooser(settings.rotate)
    return _choosers[settings.rotate]


def _cache(settings: OcrSettings) -> OcrCache | None:
    """The OCR text cache of this process (one connection per process), or None."""
    if settings.cache_dir is None:
        return None
    if settings.cache_dir not in _caches:
        _caches[settings.cache_dir] = OcrCache(Path(settings.cache_dir))
    return _caches[settings.cache_dir]


def _match_page(matcher: Matcher, texts: list[PageText],
                fuzzy: FuzzyMatcher | None = None, engine: str | None = None) -> Match | None:
    """Exact before approximate (003 FR-006): exact in the layer, exact in the OCR text,
    then the best approximate of the two. Matches from the OCR text are flagged via_ocr, with
    the ``engine`` that read them."""
    layer = texts[0]
    candidates = [(text, text is not layer) for text in texts
                  if text is not layer or layer.text.strip()]
    normalized: dict[int, NormalizedText] = {}
    for i, (text, via_ocr) in enumerate(candidates):
        if fuzzy is not None and hasattr(matcher, "match_normalized"):
            normalized[i] = NormalizedText.of(text.text)  # normalized once, shared (R3)
            match = matcher.match_normalized(text.page_number, normalized[i])
        else:
            match = matcher.match_page(text)
        if match is not None:
            return (dataclasses.replace(match, via_ocr=True, ocr_engine=engine) if via_ocr
                    else match)
    if fuzzy is None:
        return None
    best: Match | None = None
    for i, (text, via_ocr) in enumerate(candidates):
        page = normalized.get(i) or NormalizedText.of(text.text)
        match = fuzzy.match(text.page_number, page)
        if match is not None and (best is None or match.similarity > best.similarity):
            best = dataclasses.replace(match, via_ocr=via_ocr,
                                       ocr_engine=engine if via_ocr else None)
    return best


def process_file(pdf_file: PdfFile, mode: MatchMode, target: str,
                 ocr: OcrSettings | None = None,
                 fuzzy_threshold: int | None = None, first_only: bool = False) -> FileResult:
    """Extract (and OCR, when enabled) and compare every page of one PDF.

    Never raises for a bad file: failures become FileFailure / OcrPageFailure.
    """
    if _stop_requested():  # taken from the pool's queue after a stop request: never starts
        return FileResult(file=pdf_file, failure=_interrupted(pdf_file))
    matcher = _matcher(mode, target)
    fuzzy = _fuzzy(target, fuzzy_threshold) if fuzzy_threshold is not None else None
    context = None
    if ocr is not None:
        context = OcrContext(pdf_file, _engine(ocr.engine_name), ocr, cache=_cache(ocr),
                             chooser=_chooser(ocr))
    total = without_text = 0
    in_file: list[int] = []  # number of pages of the PDF, for the progress (research R7)
    matches: list[Match] = []
    try:
        reader = iter_page_groups(pdf_file, ocr=context,
                                  on_total=in_file.append if context is not None else None)
        with closing(reader) as pages:
            for group in pages:  # one page at a time: layer text, then OCR text if any
                total += 1
                if context is not None:  # progress only for PDFs read with OCR (FR-001)
                    _report_page(pdf_file.relative_path, group[0].page_number, total,
                                 in_file[0])
                if not group[0].text.strip():
                    without_text += 1
                match = _match_page(matcher, group, fuzzy, ocr.engine_name if ocr else None)
                if match is not None:
                    matches.append(match)
                    if first_only:  # find --files-only: stop here; the next page is never
                        break       # read nor OCR-ed (007 FR-018, research R3)
                if context is not None and total < in_file[0] and _stop_requested():
                    return FileResult(file=pdf_file, failure=_interrupted(pdf_file),
                                      stopped_at=(total, in_file[0]))
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FileResult(file=pdf_file, failure=classify_failure(exc, pdf_file))
    return FileResult(
        file=pdf_file,
        pages_total=total,
        pages_without_text=without_text,
        matches=tuple(matches),
        pages_ocr=context.pages_ocr if context else 0,
        pages_ocr_cached=context.pages_cached if context else 0,
        ocr_failures=tuple(context.failures) if context else (),
    )


# -- extract --from-csv (specs/010-extract-from-csv, research R8 and R9) --------------------
@dataclass(frozen=True, slots=True)
class ListCheck:
    """How the listed pages are checked again (picklable, sent to the workers).

    ``fuzzy_all``: threshold of the fuzzy search turned on by option or configuration (every
    page), or None. ``fuzzy_listed``: base threshold for rows marked ``aproximado``, or None
    when the fuzzy search cannot run (--no-fuzzy, short term, mode other than tolerant).
    ``ocr_auto``: OCR turned on by option or configuration (pages that need it).
    ``ocr_off`` / ``fuzzy_off``: --no-ocr / --no-fuzzy typed (they win over the list).
    ``engine_override``: --ocr-engine typed; it wins over the engine named by the list.
    """

    fuzzy_all: int | None = None
    fuzzy_listed: int | None = None
    ocr_auto: bool = False
    ocr_off: bool = False
    fuzzy_off: bool = False
    engine_override: str | None = None

    def threshold(self, approximate: bool, min_similarity: int | None) -> int | None:
        """Threshold of the fuzzy search for one listed page (or whole PDF), or None."""
        if approximate and self.fuzzy_listed is not None:
            limits = [self.fuzzy_listed]
            if self.fuzzy_all is not None:
                limits.append(self.fuzzy_all)
            if min_similarity is not None:
                limits.append(min_similarity)
            return min(limits)
        return self.fuzzy_all

    def engine(self, listed_engine: str | None) -> str | None:
        """Engine that reads a page the list says was read by ``listed_engine``."""
        if listed_engine is None or self.ocr_off:
            return None
        return self.engine_override or listed_engine


def _engine_changed(listed: str, used: str) -> str:
    return f"lida com {listed} na lista; reconferida com {used}"


def _unconfirmed(page: ListedPage, texts: list[PageText], check: ListCheck,
                 used: str | None) -> UnconfirmedPage:
    if page.ocr_engine and check.ocr_off:
        return UnconfirmedPage(page.page_number, page.lines, UnconfirmedReason.OCR_OFF)
    if page.approximate and check.fuzzy_off:
        return UnconfirmedPage(page.page_number, page.lines, UnconfirmedReason.FUZZY_OFF)
    if page.ocr_engine and used and used != page.ocr_engine:
        return UnconfirmedPage(page.page_number, page.lines, UnconfirmedReason.ENGINE_CHANGED,
                               _engine_changed(page.ocr_engine, used))
    if len(texts) == 1 and not texts[0].text.strip():
        return UnconfirmedPage(page.page_number, page.lines, UnconfirmedReason.NO_TEXT)
    return UnconfirmedPage(page.page_number, page.lines, UnconfirmedReason.NOT_FOUND)


def _with_engine(ocr: OcrSettings | None, name: str | None) -> OcrSettings | None:
    if ocr is None or name is None:
        return None
    return ocr if ocr.engine_name == name else dataclasses.replace(ocr, engine_name=name)


def _process_whole(listed: ListedFile, mode: MatchMode, target: str, ocr: OcrSettings | None,
                   check: ListCheck) -> FileResult:
    """A --files-only row: every page of the PDF, as extract does (research R9), with the
    engine of the row when it names one."""
    listed_engine = check.engine(listed.whole_ocr_engine)
    use_ocr = _with_engine(ocr, listed_engine or (ocr.engine_name if ocr and check.ocr_auto
                                                  else None))
    threshold = check.threshold(listed.whole_approximate, listed.whole_min_similarity)
    result = process_file(listed.file, mode, target, use_ocr, threshold)
    if result.failure is None and not result.matches and not result.ocr_failures:
        detail = ""
        if listed.whole_ocr_engine and listed_engine and listed_engine != listed.whole_ocr_engine:
            detail = (f"{UnconfirmedReason.NOT_IN_FILE.label} "
                      f"({_engine_changed(listed.whole_ocr_engine, listed_engine)})")
        result = dataclasses.replace(result, unconfirmed=(
            UnconfirmedPage(0, listed.whole_lines, UnconfirmedReason.NOT_IN_FILE, detail),))
    return result


def process_listed(listed: ListedFile, mode: MatchMode, target: str,
                   ocr: OcrSettings | None = None, check: ListCheck = ListCheck()) -> FileResult:
    """Check again only the pages a find list asks for, and keep those that still match.

    A page the list says was read by OCR is read again by the same engine (or by the one
    typed in --ocr-engine); the other pages follow the OCR rule of ``ocr`` when it is on by
    option or configuration. Never raises for a bad file. Pages beyond the end of the PDF go
    to ``out_of_range``; pages that no longer match go to ``unconfirmed`` (with the reason).
    """
    if _stop_requested():  # taken from the pool's queue after a stop request: never starts
        return FileResult(file=listed.file, failure=_interrupted(listed.file))
    if listed.whole:
        return _process_whole(listed, mode, target, ocr, check)
    matcher = _matcher(mode, target)
    contexts: dict[str, OcrContext] = {}

    def context(name: str) -> OcrContext:
        if name not in contexts:
            settings = _with_engine(ocr, name)
            contexts[name] = OcrContext(listed.file, _engine(name), settings,
                                        cache=_cache(settings), chooser=_chooser(settings))
        return contexts[name]

    asked = {p.page_number: p for p in listed.pages}
    engines = {n: check.engine(p.ocr_engine) for n, p in asked.items()} if ocr else {}
    forced = {n: context(name) for n, name in engines.items() if name is not None}
    auto = context(ocr.engine_name) if ocr is not None and check.ocr_auto else None
    total = read = without_text = 0
    matches: list[Match] = []
    unconfirmed: list[UnconfirmedPage] = []
    try:
        reader = iter_listed_pages(listed.file, asked, auto, forced, check.ocr_auto)
        with closing(reader) as items:
            total = next(items)
            wanted = sum(1 for n in asked if 1 <= n <= total)  # the progress total (R7)
            for group in items:
                read += 1
                number = group[0].page_number
                if contexts:  # progress only for PDFs read with OCR (FR-001)
                    _report_page(listed.file.relative_path, number, read, wanted)
                page = asked[number]
                if not group[0].text.strip():
                    without_text += 1
                used = engines.get(number) or (ocr.engine_name if auto is not None else None)
                threshold = check.threshold(page.approximate, page.min_similarity)
                fuzzy = _fuzzy(target, threshold) if threshold is not None else None
                match = _match_page(matcher, group, fuzzy, used)
                if match is not None:
                    matches.append(match)
                elif not any(f.page_number == number for c in contexts.values()
                             for f in c.failures):
                    unconfirmed.append(_unconfirmed(page, group, check, used))
                if contexts and read < wanted and _stop_requested():
                    return FileResult(file=listed.file, failure=_interrupted(listed.file),
                                      stopped_at=(read, wanted))
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FileResult(file=listed.file, failure=classify_failure(exc, listed.file))
    out_of_range = tuple((p, total) for n, p in sorted(asked.items()) if n > total)
    return FileResult(
        file=listed.file,
        pages_total=read,
        pages_without_text=without_text,
        matches=tuple(matches),
        pages_ocr=sum(c.pages_ocr for c in contexts.values()),
        pages_ocr_cached=sum(c.pages_cached for c in contexts.values()),
        ocr_failures=tuple(f for c in contexts.values() for f in c.failures),
        unconfirmed=tuple(unconfirmed),
        out_of_range=out_of_range,
    )


# -- spdf ocr fill (specs/011-ocr-command, research R2, R3 and R6) ----------------------------
def survey_file(pdf_file: PdfFile, settings: OcrSettings) -> SurveyResult:
    """Which pages of one PDF the fill will read: the text layer and the OCR rule, plus what is
    already kept. The engine is never loaded. Never raises for a bad file."""
    try:
        total, needing = survey_pages(pdf_file, settings)
        stored: set[int] = set()
        cache = _cache(settings)
        if needing and cache is not None:
            try:
                stored = cache.stored_pages(pdf_file, settings.engine_name, settings.dpi,
                                            settings.rotate)
            except Exception:  # noqa: BLE001 - the fill checks the cache again before OCR
                stored = set()
            finally:
                cache.forget_file_meta()
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return SurveyResult(file=pdf_file, failure=classify_failure(exc, pdf_file))
    kept = stored.intersection(needing)
    to_read = needing if not settings.use_cache else [n for n in needing if n not in kept]
    return SurveyResult(file=pdf_file, pages_total=total, to_read=tuple(to_read),
                        stored=len(kept), not_needed=total - len(needing))


class _FillContext(OcrContext):
    """The OCR context of extract, plus what the fill reports: time spent in OCR only and the
    texts actually kept (a text that could not be kept is a page failure, principle III)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.ocr_seconds = 0.0
        self.kept = 0
        self.kept_bytes = 0

    def _recognize(self, page) -> str:
        started = time.perf_counter()
        try:
            return super()._recognize(page)
        finally:
            self.ocr_seconds += time.perf_counter() - started

    def _store(self, page_number: int, text: str) -> None:
        try:
            self.cache.put(self.pdf_file, page_number, self.settings.engine_name,
                           self.settings.dpi, text, self.settings.rotate)
        except Exception as exc:  # noqa: BLE001 - reported, never fails the file
            self.failures.append(OcrPageFailure(
                self.pdf_file.relative_path, page_number,
                f"texto não guardado: {type(exc).__name__}: {exc}"[:200]))
            return
        self.kept += 1
        self.kept_bytes += len(text.encode("utf-8"))


def fill_file(task: FillTask, settings: OcrSettings) -> FillFileResult:
    """OCR the pages of one task with the reader and the OCR context of extract (the same
    text and cache key) and keep their text. Never raises for a bad file."""
    if _stop_requested():  # taken from the pool's queue after a stop request: never starts
        return FillFileResult(file=task.file, failure=_interrupted(task.file))
    context = _FillContext(task.file, _engine(settings.engine_name), settings,
                           cache=_cache(settings), chooser=_chooser(settings))
    forced = dict.fromkeys(task.pages, context)
    try:
        with closing(iter_listed_pages(task.file, task.pages, None, forced, False)) as items:
            next(items)
            for done, group in enumerate(items, 1):
                _report_page(task.file.relative_path, group[0].page_number, done,
                             len(task.pages))
                if done < len(task.pages) and _stop_requested():
                    return FillFileResult(
                        file=task.file, pages_done=context.kept,
                        pages_stored=context.pages_cached, ocr_seconds=context.ocr_seconds,
                        text_bytes=context.kept_bytes, ocr_failures=tuple(context.failures),
                        failure=_interrupted(task.file), stopped_at=(done, len(task.pages)))
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FillFileResult(file=task.file, pages_done=context.kept,
                              ocr_seconds=context.ocr_seconds, text_bytes=context.kept_bytes,
                              failure=classify_failure(exc, task.file))
    return FillFileResult(file=task.file, pages_done=context.kept,
                          pages_stored=context.pages_cached, ocr_seconds=context.ocr_seconds,
                          text_bytes=context.kept_bytes, ocr_failures=tuple(context.failures))
