"""Pipes shared by the pipelines of every subcommand (ARQUITETURA §6, 007 research R1).

extract: discovery -> [workers: extraction + matching] -> export + report
find:    discovery -> [workers: extraction + matching] -> report

Both pipelines use exactly the same plumbing (log, discovery, OCR set-up, parallel
processing, cache cap, fuzzy rules), so they find exactly the same pages (007 SC-001).
Functions take any options object with the ExtractOptions field names (ExtractOptions or
FindOptions).
"""

from __future__ import annotations

import dataclasses
import logging
import multiprocessing
import os
import queue
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

from spdf.discovery import discover
from spdf.extraction import OcrCache, OcrSettings, default_cache_dir
from spdf.matching import fuzzy_applicable, fuzzy_skip_reason
from spdf.report import RunAccumulator
from spdf.search.ocr_admin import engine_name, validate_ocr
from spdf.search.worker import bind_local_run, init_worker, process_file
from spdf.search.worker_pool import WorkerPool
from spdf.shared import (
    FailureReason,
    FileFailure,
    FileResult,
    FillReport,
    InputGuard,
    PdfFile,
    RunReport,
    to_extended,
)
from spdf.shared.events import (
    CloudFilesFound,
    ConfirmCloudDownload,
    Event,
    FileFinished,
    ListenerError,
    NullListener,
    PageProgress,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    Question,
    RunControl,
    RunListener,
    Stopping,
    StopReason,
)

log = logging.getLogger("spdf")
log.addHandler(logging.NullHandler())  # without --log, nothing is logged (no stderr fallback)
log.propagate = False

Options = Any  # ExtractOptions or FindOptions (same field names, 007 research R2)


class EventEmitter:
    """How a pipeline talks to its listener (012, data-model.md: EventEmitter).

    Calls the listener in the thread of the run, one event at a time. An exception of the
    listener (other than Ctrl+C) stops the run as an interruption: it is logged, kept, the
    stop request is made and the listener is not called again (research R10).
    """

    def __init__(self, listener: RunListener | None, control: RunControl | None) -> None:
        self.listener: RunListener = listener if listener is not None else NullListener()
        self.control = control if control is not None else RunControl()
        self.error: BaseException | None = None
        self._stopping_sent = False
        self._finished: set = set()

    def _fail(self, exc: Exception) -> None:
        self.error = exc
        log.error("listener-error %s: %s", type(exc).__name__, exc, exc_info=exc)
        self.control.cancel(StopReason.LISTENER_ERROR)

    def notify(self, event: Event) -> None:
        if isinstance(event, ProcessingStarted):
            self._finished.clear()  # a new step: the fill reads a PDF in the sample and later
        if self.error is not None:
            return
        try:
            self.listener.notify(event)
        except Exception as exc:  # noqa: BLE001 - any failure of the presenter (FR-017)
            self._fail(exc)

    def ask(self, question: Question) -> bool:
        """The listener's answer; True (as the command line) once the listener failed."""
        if self.error is not None:
            return True
        try:
            return bool(self.listener.ask(question))
        except Exception as exc:  # noqa: BLE001
            self._fail(exc)
            return True

    def stopping_once(self) -> None:
        """The "stopping" event, the first time the stop request is seen (research R8)."""
        if self.control.cancelled and not self._stopping_sent:
            self._stopping_sent = True
            self.notify(Stopping(self.control.reason))

    def page(self, relative_path, page: int, done: int, total: int) -> None:
        """Page progress, unless the file already finished (late message, research R7)."""
        if relative_path not in self._finished:
            self.notify(PageProgress(relative_path, page, done, total))

    def finished(self, relative_path) -> None:
        self._finished.add(relative_path)

    def raise_if_failed(self, report: RunReport | FillReport) -> None:
        """After the final event: the listener's failure, for the caller (FR-017)."""
        if self.error is not None:
            raise ListenerError(self.error, report)


def open_log(options: Options, guard: InputGuard) -> logging.Handler | None:
    """--log: full detail in a file (validated to be outside the input). Configuration
    warnings are written right away (FR-016 of 009)."""
    if options.log_file is None:
        return None
    guard.check_write_target(options.log_file)
    os.makedirs(to_extended(options.log_file.parent), exist_ok=True)
    handler = logging.FileHandler(to_extended(options.log_file), mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return handler


def log_config_warnings(options: Options) -> None:
    for warning in options.config_warnings:  # FR-016 of 009
        log.warning("config-warning %s", warning)


def close_log(handler: logging.Handler | None) -> None:
    if handler is not None:
        log.removeHandler(handler)
        handler.close()


def close_iterator(items: Iterator) -> None:
    """Stop the workers of an iterator left before its end (their pool closes now)."""
    close = getattr(items, "close", None)
    if close is not None:
        close()


def log_interrupted(rel, stopped_at: tuple[int, int] | None) -> None:
    """A PDF stopped by a request in the middle (012 research R6); the "not-verified" line
    comes at the end, as for the PDFs that never started."""
    if stopped_at is not None:
        log.info("interrupted %s page=%d of=%d", rel, *stopped_at)


def log_result(result: FileResult) -> None:
    rel = result.file.relative_path
    if result.failure is not None and result.failure.reason is FailureReason.INTERRUPTED:
        log_interrupted(rel, result.stopped_at)
    elif result.failure is not None:
        log.warning("not-verified %s reason=%s detail=%s", rel, result.failure.reason.name,
                    result.failure.detail)
    else:
        pages = ",".join(str(m.page_number) for m in result.matches)
        log.info("verified %s pages=%d without_text=%d matches=%d [%s] ocr=%d ocr_cached=%d",
                 rel, result.pages_total, result.pages_without_text, len(result.matches), pages,
                 result.pages_ocr, result.pages_ocr_cached)
        for failure in result.ocr_failures:
            log.warning("ocr-failed %s page=%d detail=%s", rel, failure.page_number, failure.detail)


def log_end(report: RunReport) -> None:
    for failure in report.failures:
        if failure.reason in (FailureReason.CLOUD_SKIPPED, FailureReason.INTERRUPTED,
                              FailureReason.WRITE_ERROR, FailureReason.READ_ERROR):
            log.warning("not-verified %s reason=%s", failure.relative_path, failure.reason.name)
    log.info("end exit_code=%d interrupted=%s elapsed=%s", report.exit_code(), report.interrupted,
             report.elapsed)


def with_fuzzy_rules(options: Options) -> tuple[Options, str | None]:
    """Turn the fuzzy search off for terms it does not apply to (FR-007 of 003), whatever
    turned it on; the reason (or None for number-only terms) goes to the summary."""
    skipped = options.fuzzy_skipped
    if options.fuzzy and not fuzzy_applicable(options.target):
        skipped = fuzzy_skip_reason(options.target)
        options = dataclasses.replace(options, fuzzy=False)
    return options, skipped


def ask_cloud(options: Options, acc: RunAccumulator, emitter: EventEmitter) -> Options:
    """The PDFs only in the cloud (``acc`` counts them): the event, then the question, when
    they would be downloaded. "No" counts as --skip-cloud: the options returned have it, for
    the rest of the run and the final event (012 research R9)."""
    if not acc.cloud_files:  # only when there are PDFs only in the cloud (events.md §2)
        return options
    emitter.notify(CloudFilesFound(acc.cloud_files, acc.cloud_bytes, options.skip_cloud))
    if not options.skip_cloud and not emitter.ask(
            ConfirmCloudDownload(acc.cloud_files, acc.cloud_bytes)):
        log.info("cloud-declined files=%d", acc.cloud_files)
        options = dataclasses.replace(options, skip_cloud=True)
    return options  # a stop request during the question: no PDF starts (run_tasks)


def files_to_process(options: Options, acc: RunAccumulator,
                     emitter: EventEmitter) -> tuple[list[PdfFile], Options]:
    """Discovery, OneDrive counts, warning and question, and --skip-cloud failures. Returns
    the PDFs to process and the options in effect (the answer to the cloud question)."""

    def on_dir_error(rel, exc: OSError) -> None:
        acc.add_failure(FileFailure(rel, FailureReason.READ_ERROR, str(exc)))

    files: list[PdfFile] = []
    for pdf_file in discover(options.input_dir, recursive=options.recursive,
                             include=options.include, exclude=options.exclude,
                             on_error=on_dir_error):
        if emitter.control.cancelled:  # the ones found before end as interrupted (R13)
            break
        files.append(pdf_file)
    acc.files_found = len(files)
    cloud = [f for f in files if f.cloud_only]
    acc.cloud_files = len(cloud)
    acc.cloud_bytes = sum(f.size for f in cloud)
    options = ask_cloud(options, acc, emitter)

    to_process: list[PdfFile] = []
    for pdf_file in files:
        if pdf_file.cloud_only and options.skip_cloud:
            acc.add_failure(FileFailure(pdf_file.relative_path, FailureReason.CLOUD_SKIPPED))
        else:
            to_process.append(pdf_file)
    return to_process, options


def ocr_settings(options: Options, guard: InputGuard) -> tuple[OcrSettings | None, int]:
    """OCR settings for the workers and the effective number of processes."""
    if not options.ocr:
        return None, options.workers
    workers = validate_ocr(options)
    cache_dir = default_cache_dir()
    guard.check_write_target(cache_dir)  # the cache never lives inside the input (principle I)
    cache = OcrCache(cache_dir)
    # Not keeping the text (014): what is already kept is still used, and no file is created.
    usable = options.keep_text or (options.use_cache and cache.exists())
    if usable:
        try:
            cache.initialize()  # schema + WAL before workers connect concurrently
        finally:
            cache.close()
    settings = OcrSettings(
        engine_name=engine_name(options),
        min_chars=options.ocr_min_chars,
        dpi=options.ocr_dpi,
        force=options.ocr_force,
        use_cache=options.use_cache,
        cache_dir=str(cache_dir) if usable else None,
        rotate=options.ocr_rotate,
        keep_text=options.keep_text,
    )
    return settings, workers


def setup_accumulator(acc: RunAccumulator, options: Options, ocr: OcrSettings | None,
                      fuzzy_skipped: str | None) -> None:
    """OCR and fuzzy fields of the report (summary lines)."""
    acc.ocr_engine = ocr.engine_name if ocr else None
    acc.ocr_from_config = ocr is not None and options.ocr_source == "config"
    acc.fuzzy = options.fuzzy
    acc.fuzzy_from_config = options.fuzzy and options.fuzzy_source == "config"
    acc.fuzzy_skipped = fuzzy_skipped


def run_files(files: list[PdfFile], options: Options, workers: int,
              ocr: OcrSettings | None, emitter: EventEmitter,
              first_only: bool = False) -> Iterator[FileResult]:
    """Process files in parallel (one PDF per task), yielding results as they finish."""
    args = (options.mode, options.target, ocr,
            options.fuzzy_threshold if options.fuzzy else None)
    if first_only:
        args = (*args, True)
    yield from run_tasks(process_file, files, args, workers, emitter)


POLL_SECONDS = 0.1  # how often the main loop looks at the stop request and the progress (R5)
BROKEN_GRACE = 0.5  # seconds to wait for this process's own Ctrl+C after a worker died


def _result(future: Future[Any], control: RunControl) -> Any | None:
    """The result of a task, or None when its worker died because of a stop request.

    A worker may still die of a stop request: outside Windows, Ctrl+C reaches the workers,
    and one still starting (before init_worker ignores Ctrl+C) dies of it (on Windows,
    WorkerPool keeps Ctrl+C from the workers). The pool may report that before this process
    sees its own Ctrl+C: hence the short wait. A worker that dies without any stop
    request is a real failure and is raised, as in 0.9.0.
    """
    try:
        return future.result()
    except BrokenProcessPool:
        if not control.cancelled:
            control.wait(BROKEN_GRACE)
        if control.cancelled:
            log.warning("worker-lost after a stop request; the files not finished are interrupted")
            return None
        raise


def _drain(progress: Any, emitter: EventEmitter) -> None:
    """The page progress sent by the worker processes so far, as page_progress events."""
    while True:
        try:
            relative_path, page, done, total = progress.get_nowait()
        except queue.Empty:
            return
        emitter.page(relative_path, page, done, total)


def run_tasks(func: Callable[..., Any], items: Sequence, args: tuple, workers: int,
              emitter: EventEmitter) -> Iterator[Any]:
    """``func(item, *args)`` for every item, in parallel (one PDF per task), yielding the
    results as they finish. Used by every pipeline (extract --from-csv sends ListedFiles).

    The page progress of the workers becomes page_progress events, in the thread of the run,
    before the result of the same file (012 research R7). A stop request (``emitter.control``,
    or Ctrl+C, which becomes one) starts no new task; the tasks running stop after the page
    being read with OCR, or finish their file without OCR (research R5, R6). The items never
    delivered are the caller's to mark as interrupted.
    """
    control = emitter.control
    if control.cancelled:
        emitter.stopping_once()
        return
    workers = max(1, min(workers, len(items)))
    if workers == 1:
        yield from _run_here(func, items, args, emitter)
        return

    progress = multiprocessing.Queue()
    cancel = multiprocessing.Event()
    pending = iter(items)
    pool = WorkerPool(max_workers=workers, initializer=init_worker,
                      initargs=(cancel, progress))
    in_flight: set[Future[Any]] = set()
    stopping = False
    try:
        for _ in range(2 * workers):  # bounded window keeps memory flat
            nxt = next(pending, None)
            if nxt is None:
                break
            in_flight.add(pool.submit(func, nxt, *args))
        while in_flight:
            try:
                done, in_flight = wait(in_flight, timeout=POLL_SECONDS,
                                       return_when=FIRST_COMPLETED)
            except KeyboardInterrupt:  # Ctrl+C: the same stop as the button (FR-010, R5)
                control.cancel(StopReason.INTERRUPT)
                continue
            _drain(progress, emitter)
            if control.cancelled and not stopping:
                stopping = True
                cancel.set()  # the worker processes stop after the current page
                emitter.stopping_once()
                in_flight = {f for f in in_flight if not f.cancel()}  # drop the not started
            broken = False
            for future in done:
                if not stopping and not control.cancelled and not broken:
                    nxt = next(pending, None)
                    if nxt is not None:
                        in_flight.add(pool.submit(func, nxt, *args))
                result = _result(future, control)
                if result is None:  # the pool lost a worker: nothing more will come from it
                    broken = True
                    continue
                emitter.finished(result.file.relative_path)
                yield result
            if broken:
                emitter.stopping_once()
                return
    finally:
        pool.shutdown(wait=True, cancel_futures=True)  # waits for one page at most
        progress.close()


def _run_here(func: Callable[..., Any], items: Sequence, args: tuple,
              emitter: EventEmitter) -> Iterator[Any]:
    """``-w 1``: the work runs in this process, and checks the RunControl between pages."""
    control = emitter.control
    bind_local_run(emitter)
    try:
        for item in items:
            if control.cancelled:
                emitter.stopping_once()
                return
            try:
                result = func(item, *args)
            except KeyboardInterrupt:  # Ctrl+C in the middle of a PDF: it stays interrupted
                control.cancel(StopReason.INTERRUPT)
                emitter.stopping_once()
                return
            emitter.finished(result.file.relative_path)
            yield result
    finally:
        bind_local_run(None)


def process_all(to_process: list[PdfFile], options: Options, workers: int,
                ocr: OcrSettings | None, acc: RunAccumulator, emitter: EventEmitter,
                first_only: bool = False,
                results_iter: Iterator[FileResult] | None = None) -> list[FileResult]:
    """Run the workers, feed the accumulator and the progress. A stop request (or Ctrl+C)
    keeps what was found and marks the remaining files as interrupted. ``results_iter``
    replaces the default workers (extract --from-csv); ``to_process`` still lists the PDFs,
    for the interruption."""
    results: list[FileResult] = []
    processed: set = set()
    emitter.notify(ProcessingStarted(Phase.FILES, len(to_process)))
    if results_iter is None:
        results_iter = run_files(to_process, options, workers, ocr, emitter, first_only)
    try:
        for result in results_iter:
            results.append(result)
            processed.add(result.file.relative_path)
            acc.add_result(result)
            emitter.notify(FileFinished(result))
            log_result(result)
    except KeyboardInterrupt:  # Ctrl+C while a result was being counted or shown
        emitter.control.cancel(StopReason.INTERRUPT)
    finally:
        close_iterator(results_iter)
        emitter.stopping_once()
        emitter.notify(ProcessingFinished())
    acc.interrupted = emitter.control.cancelled
    enforce_cache_limit(ocr, options.ocr_cache_limit)
    if acc.interrupted:
        for pdf_file in to_process:
            if pdf_file.relative_path not in processed:
                acc.add_failure(FileFailure(pdf_file.relative_path, FailureReason.INTERRUPTED))
    return results


def enforce_cache_limit(ocr: OcrSettings | None, limit: int) -> None:
    """Keep the OCR cache under the cap in effect (FR-017a of 002, FR-021 of 009)."""
    if ocr is None or ocr.cache_dir is None:
        return
    cache = OcrCache(Path(ocr.cache_dir))
    try:
        removed = cache.enforce_limit(limit)
        if removed:
            log.info("ocr-cache evicted=%d size=%d", removed, cache.file_size())
    finally:
        cache.close()
