"""Pipes / orchestrator of ``spdf ocr fill`` (specs/011-ocr-command, research R1).

discovery -> survey (parallel, no OCR) -> cap check -> time sample (parallel)
          -> [--dry-run stops here] -> fill (parallel) -> cache cap -> summary

The survey uses the OCR rule of extract (``needs_ocr``) and the fill uses its reader and OCR
context, so the text kept is exactly what ``extract --ocr`` and ``find --ocr`` would keep
(FR-012). The plumbing (log, discovery, OCR set-up, parallel tasks) is pipeline_common's.
"""

from __future__ import annotations

import dataclasses
import math
import time
from collections.abc import Callable, Iterator, Sequence
from datetime import timedelta
from pathlib import Path

from spdf.extraction import OcrCache, OcrSettings, default_cache_dir
from spdf.extraction.ocr.cache import TARGET_RATIO
from spdf.report import RunAccumulator
from spdf.search.pipeline_common import (
    EventEmitter,
    close_iterator,
    close_log,
    files_to_process,
    log,
    log_config_warnings,
    log_interrupted,
    ocr_settings,
    open_log,
    run_tasks,
)
from spdf.search.worker import fill_file, survey_file
from spdf.shared import (
    CacheStats,
    FailureReason,
    FileFailure,
    FillEstimate,
    FillFileResult,
    FillOptions,
    FillReport,
    FillTask,
    GuardViolation,
    InputGuard,
    OcrPageFailure,
    PdfFile,
    SurveyResult,
    format_bytes,
    source_sort_key,
)
from spdf.shared.events import (
    ConfirmOcr,
    FillEstimated,
    FillFileFinished,
    FillFinished,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    RunControl,
    RunListener,
    RunStarted,
    StopReason,
    SurveyFinished,
    TimeEstimated,
)

# Volume of one page of OCR text and file space per byte of text, used while the cache has
# fewer than MIN_CACHE_PAGES pages to measure them (research R4). Measured on 2026-12-07:
# - ``make_sample.py --scanned 60`` (short synthetic receipts): 140 bytes per page with both
#   engines (windows and rapidocr), file 4.4 x the text (fixed SQLite overhead of a tiny cache);
# - 3,000 rows with real-length paths: file 1.7 x the text with 0.7 KB pages and 2.1 x with
#   2 KB pages (rows that no longer share a database page).
# A full page of a real document has 1.5-2.5 KB of text, so the defaults take 2 KB x 2.0: the
# first fill errs on the safe side; from 50 pages on, the cache's own figures are used.
DEFAULT_PAGE_BYTES = 2048
DEFAULT_FILE_FACTOR = 2.0
MIN_CACHE_PAGES = 50
SAMPLE_MAX = 16          # pages of the time sample (SC-005a: under one minute)
SAMPLE_PER_WORKER = 2
GIB = 1024 ** 3
MAX_SUGGESTED_GB = 100   # ocr.cache_max maximum (spdf config)


class FillUsageError(ValueError):
    """The fill cannot start (message ready for the user; the CLI exits with 2)."""


NOT_KEPT_MESSAGE = ("Preparar uma pasta serve para guardar o texto lido, e a opção atual é não "
                    "guardar.\n  Para guardar: spdf config set ocr.keep_text yes")


class FillNotKeptError(FillUsageError):
    """The fill keeps text, and the person chose not to keep it (014 contracts/cli.md §4)."""

    def __init__(self) -> None:
        super().__init__(NOT_KEPT_MESSAGE)


class FillCapacityError(FillUsageError):
    """The estimated volume is above 90% of the cap (research R5). Nothing was read."""

    def __init__(self, estimate: FillEstimate) -> None:
        self.estimate = estimate
        super().__init__(capacity_message(estimate))


# -- pure functions (research R4-R6) ----------------------------------------------------------
def estimate_volume(pages: int, page_average: tuple[int, int], file_size: int,
                    text_bytes: int, cached_pages: int) -> int:
    """Bytes the cache file will grow: pages x text per page x file factor (research R4).

    ``page_average`` is (average, pages) of the chosen engine in the cache; ``file_size``,
    ``text_bytes`` and ``cached_pages`` describe the whole cache.
    """
    average, count = page_average
    page_bytes = average if count >= MIN_CACHE_PAGES else DEFAULT_PAGE_BYTES
    factor = (file_size / text_bytes if cached_pages >= MIN_CACHE_PAGES and text_bytes > 0
              else DEFAULT_FILE_FACTOR)
    return int(pages * page_bytes * factor)


def check_capacity(bytes_estimated: int, limit: int, usage: int) -> tuple[bool, int]:
    """(fits, old text that will leave): the cache keeps itself at 90% of the cap after the
    eviction, so a fill above that would evict its own pages (research R5)."""
    room = int(limit * TARGET_RATIO)
    if bytes_estimated > room:
        return False, 0
    return True, max(0, usage + bytes_estimated - room)


def suggested_cap_gb(estimate: FillEstimate) -> int:
    """The ocr.cache_max, in GB, that would hold this fill."""
    needed = estimate.bytes_estimated / TARGET_RATIO + estimate.usage_bytes
    return min(MAX_SUGGESTED_GB, max(1, math.ceil(needed / GIB)))


def capacity_message(estimate: FillEstimate) -> str:
    return (f"O volume estimado (cerca de {format_bytes(estimate.bytes_estimated)}) não cabe no "
            f"cache: ele se mantém em até 90% do teto\n  ({format_bytes(estimate.limit_bytes)}). "
            f"Aumente com: spdf config set ocr.cache_max {suggested_cap_gb(estimate)}GB, ou escolha menos pastas.")


def sample_tasks(surveys: Sequence[SurveyResult],
                 workers: int) -> tuple[list[FillTask], list[FillTask]]:
    """(sample, rest): ``min(pages, 2 x workers, 16)`` pages of the survey list, spread over
    PDFs (one task per PDF), and the remaining pages (research R6)."""
    pending = [s for s in surveys if s.to_read]
    size = min(sum(len(s.to_read) for s in pending), SAMPLE_PER_WORKER * workers, SAMPLE_MAX)
    taken: dict[int, int] = {}  # index in pending -> pages taken
    depth = 0
    while sum(taken.values()) < size:
        for index, survey in enumerate(pending):
            if depth < len(survey.to_read) and sum(taken.values()) < size:
                taken[index] = taken.get(index, 0) + 1
        depth += 1
    sample, rest = [], []
    for index, survey in enumerate(pending):
        count = taken.get(index, 0)
        if count:
            sample.append(FillTask(survey.file, survey.to_read[:count]))
        if survey.to_read[count:]:
            rest.append(FillTask(survey.file, survey.to_read[count:]))
    return sample, rest


def estimate_time(results: Sequence[FillFileResult], remaining_pages: int,
                  workers: int) -> tuple[float | None, float | None]:
    """(seconds per page measured in the sample, seconds for the remaining pages)."""
    pages = sum(r.pages_done for r in results)
    if pages == 0:
        return None, None
    per_page = sum(r.ocr_seconds for r in results) / pages
    return per_page, per_page * remaining_pages / max(1, workers)


# -- the pipeline -----------------------------------------------------------------------------
def run_fill(options: FillOptions, listener: RunListener | None = None,
             control: RunControl | None = None) -> FillReport:
    """Run the fill pipeline. Options must already be validated by the CLI.

    Raises FillUsageError (FillCapacityError above the cap; cache that cannot be used) before
    any OCR, and GuardViolation if the cache would live inside the input. Events go to
    ``listener`` (012); see run_extract.
    """
    if not options.keep_text:  # the interfaces refuse it first; this is the guarantee
        raise FillNotKeptError
    guard = InputGuard(options.input_dir)
    handler = open_log(options, guard)
    log_config_warnings(options)
    emitter = EventEmitter(listener, control)
    try:
        report = _Run(options, guard, emitter).run()
    finally:
        close_log(handler)
    emitter.raise_if_failed(report)
    return report


def cache_unusable_message(exc: BaseException, folder: Path) -> str:
    return (f"O texto guardado não pode ser usado agora: {exc}. Feche outros programas que o "
            f"usem ou confira a permissão em {folder}.")


class _Run:
    """State of one fill run (the steps share the counters and the events)."""

    def __init__(self, options: FillOptions, guard: InputGuard, emitter: EventEmitter) -> None:
        self.options = options
        self.guard = guard
        self.emitter = emitter
        self.acc = RunAccumulator()
        self.started = time.monotonic()
        self.started_at = time.time()
        self.interrupted = False
        self.declined = False  # the OCR question was answered "no" (012)
        self.results: list[FillFileResult] = []

    def run(self) -> FillReport:
        options = self.options
        log.info("start fill input=%s engine=%s dry_run=%s no_cache=%s force=%s",
                 options.input_dir, options.ocr_engine, options.dry_run, not options.use_cache,
                 options.ocr_force)
        ocr, workers = self._ocr_settings()
        self.emitter.notify(RunStarted("fill", options.input_dir))
        cache = OcrCache(Path(ocr.cache_dir))
        try:
            return self._run(ocr, workers, cache)
        finally:
            cache.close()

    def _ocr_settings(self) -> tuple[OcrSettings, int]:
        """Engine ready, cache folder outside the input and a usable cache (contract step 5)."""
        try:
            ocr, workers = ocr_settings(self.options, self.guard)
        except (GuardViolation, ValueError):
            raise
        except Exception as exc:  # noqa: BLE001 - locked file, no permission...
            raise FillUsageError(cache_unusable_message(exc, default_cache_dir())) from exc
        assert ocr is not None  # options.ocr is always on in the fill
        return ocr, workers

    def _run(self, ocr: OcrSettings, workers: int, cache: OcrCache) -> FillReport:
        to_process, self.options = files_to_process(self.options, self.acc, self.emitter)
        options = self.options
        if self.acc.files_found == 0:
            return self._finish(None, ocr, cache)
        surveys = self._survey(to_process, ocr)
        estimate = self._estimate(surveys, ocr, cache)
        if self.interrupted:
            return self._finish(estimate, ocr, cache, in_survey=True)
        self.emitter.notify(FillEstimated(estimate, ocr.engine_name, not options.use_cache))
        if not estimate.fits:
            log.warning("estimate refused bytes=%d limit=%d", estimate.bytes_estimated,
                        estimate.limit_bytes)
            raise FillCapacityError(estimate)
        if estimate.pages_to_read == 0:
            return self._finish(estimate, ocr, cache)

        sample, rest = sample_tasks(surveys, workers)
        unfinished = self._ocr(sample, ocr, workers, Phase.SAMPLE)
        remaining = sum(len(t.pages) for t in rest)
        per_page, seconds = estimate_time(self.results, remaining, workers)
        estimate = dataclasses.replace(estimate, sample_pages=sum(len(t.pages) for t in sample),
                                       seconds_per_page=per_page, seconds_estimated=seconds)
        log.info("estimate sample=%d seconds_per_page=%s seconds=%s", estimate.sample_pages,
                 per_page, seconds)
        if self.interrupted:
            self._interrupted_tasks(unfinished + rest)
            return self._finish(estimate, ocr, cache)
        self.emitter.notify(TimeEstimated(estimate))
        if not options.dry_run and rest:
            go = self.emitter.ask(ConfirmOcr(remaining, estimate.bytes_estimated, seconds))
            if self.emitter.control.cancelled:  # a stop request during the question (R9)
                self.interrupted = True
                self.emitter.stopping_once()
                self._interrupted_tasks(rest)
            elif go:
                unfinished = self._ocr(rest, ocr, workers, Phase.FILL)
                self._interrupted_tasks(unfinished)
            else:  # "no" counts as --dry-run (012 research R9)
                self.declined = True
                log.info("ocr-declined pages=%d", remaining)
        return self._finish(estimate, ocr, cache)

    # -- steps -------------------------------------------------------------------------------
    def _collect(self, items: Iterator, on_item: Callable) -> None:
        """One step; a stop request (or Ctrl+C) keeps the finished work (012 research R5)."""
        control = self.emitter.control
        try:
            for item in items:
                on_item(item)
        except KeyboardInterrupt:  # Ctrl+C while a result was being counted or shown
            control.cancel(StopReason.INTERRUPT)
        finally:
            close_iterator(items)
            self.emitter.stopping_once()
            self.emitter.notify(ProcessingFinished())
        self.interrupted = control.cancelled

    def _survey(self, to_process: list[PdfFile], ocr: OcrSettings) -> list[SurveyResult]:
        """Every PDF, in parallel and without OCR (the engine is never loaded)."""
        surveys: list[SurveyResult] = []

        def on_survey(survey: SurveyResult) -> None:
            surveys.append(survey)
            self.emitter.notify(SurveyFinished(survey))
            rel = survey.file.relative_path
            if survey.failure is not None:
                self.acc.add_failure(survey.failure)
                log.warning("not-verified %s reason=%s detail=%s", rel,
                            survey.failure.reason.name, survey.failure.detail)
            else:
                log.info("survey %s pages=%d to_read=%d stored=%d", rel, survey.pages_total,
                         len(survey.to_read), survey.stored)

        self.emitter.notify(ProcessingStarted(Phase.SURVEY, len(to_process)))
        self._collect(run_tasks(survey_file, to_process, (ocr,), self.options.workers,
                                self.emitter),
                      on_survey)
        if self.interrupted:
            done = {s.file.relative_path for s in surveys}
            for pdf_file in to_process:
                if pdf_file.relative_path not in done:
                    self.acc.add_failure(FileFailure(pdf_file.relative_path,
                                                     FailureReason.INTERRUPTED))
        ok = [s for s in surveys if s.failure is None]
        return sorted(ok, key=lambda s: source_sort_key(s.file.relative_path))

    def _estimate(self, surveys: list[SurveyResult], ocr: OcrSettings,
                  cache: OcrCache) -> FillEstimate:
        options = self.options
        kept = sum(s.stored for s in surveys)
        to_read = sum(len(s.to_read) for s in surveys)
        redo = 0 if options.use_cache else kept
        usage = cache.file_size()
        stats = cache.stats(options.ocr_cache_limit)
        volume = estimate_volume(to_read - redo, cache.average_page_bytes(ocr.engine_name),
                                 usage, cache.text_bytes(), stats.pages)
        fits, evict = check_capacity(volume, options.ocr_cache_limit, usage)
        estimate = FillEstimate(
            files=len(surveys),
            pages_total=sum(s.pages_total for s in surveys),
            pages_to_read=to_read,
            pages_stored=kept if options.use_cache else 0,
            pages_redo=redo,
            pages_not_needed=sum(s.not_needed for s in surveys),
            bytes_estimated=volume,
            limit_bytes=options.ocr_cache_limit,
            usage_bytes=usage,
            fits=fits,
            bytes_to_evict=evict,
            files_to_read=sum(1 for s in surveys if s.to_read),
        )
        log.info("estimate pages_to_read=%d stored=%d redo=%d not_needed=%d bytes=%d usage=%d "
                 "limit=%d fits=%s evict=%d", to_read, estimate.pages_stored, redo,
                 estimate.pages_not_needed, volume, usage, options.ocr_cache_limit, fits, evict)
        return estimate

    def _ocr(self, tasks: list[FillTask], ocr: OcrSettings, workers: int,
             phase: Phase) -> list[FillTask]:
        """Run the tasks; return those that did not finish (Ctrl+C)."""
        sizes = {t.file.relative_path: len(t.pages) for t in tasks}
        finished: set = set()

        def on_result(result: FillFileResult) -> None:
            self.results.append(result)
            finished.add(result.file.relative_path)
            self.emitter.notify(FillFileFinished(result, sizes.get(result.file.relative_path, 0)))
            rel = result.file.relative_path
            if result.failure is not None:
                self.acc.add_failure(result.failure)
                if result.failure.reason is FailureReason.INTERRUPTED:
                    log_interrupted(rel, result.stopped_at)
                else:
                    log.warning("not-verified %s reason=%s detail=%s", rel,
                                result.failure.reason.name, result.failure.detail)
            else:
                log.info("fill %s done=%d stored=%d seconds=%.2f", rel, result.pages_done,
                         result.pages_stored, result.ocr_seconds)
            for failure in result.ocr_failures:
                log.warning("ocr-failed %s page=%d detail=%s", rel, failure.page_number,
                            failure.detail)

        self.emitter.notify(ProcessingStarted(phase, sum(sizes.values())))
        self._collect(run_tasks(fill_file, tasks, (ocr,), workers, self.emitter), on_result)
        return [t for t in tasks if t.file.relative_path not in finished]

    def _interrupted_tasks(self, tasks: list[FillTask]) -> None:
        """PDFs with pages left unread by an interruption: not verified (principle III)."""
        failed = {f.relative_path for f in self._failures()}
        for task in tasks:
            rel = task.file.relative_path
            if rel not in failed:
                failed.add(rel)
                self.acc.add_failure(FileFailure(rel, FailureReason.INTERRUPTED))

    def _failures(self) -> tuple[FileFailure, ...]:
        """Unverified PDFs so far (cloud skipped, unreadable, interrupted), sorted."""
        return self.acc.build(None, timedelta()).failures

    def _evict(self, ocr: OcrSettings) -> int:
        """The cap of the cache, at the end as in every run; how many pages of this fill left
        (research R5)."""
        cache = OcrCache(Path(ocr.cache_dir))
        try:
            before = cache.count_since(self.started_at)
            removed = cache.enforce_limit(self.options.ocr_cache_limit)
            from_run = before - cache.count_since(self.started_at) if removed else 0
            if removed:
                log.info("ocr-cache evicted=%d from_run=%d size=%d", removed, from_run,
                         cache.file_size())
            return from_run
        finally:
            cache.close()

    def _finish(self, estimate: FillEstimate | None, ocr: OcrSettings, cache: OcrCache,
                in_survey: bool = False) -> FillReport:
        options = self.options
        evicted = self._evict(ocr) if self.results else 0
        failures = self._failures()
        ocr_failures: list[OcrPageFailure] = sorted(
            (f for r in self.results for f in r.ocr_failures),
            key=lambda f: (source_sort_key(f.relative_path), f.page_number))
        cache_after: CacheStats = cache.stats(options.ocr_cache_limit)
        report = FillReport(
            estimate=estimate,
            files_found=self.acc.files_found,
            elapsed=timedelta(seconds=time.monotonic() - self.started),
            cache_after=cache_after,
            engine=ocr.engine_name,
            cloud_files=self.acc.cloud_files,
            cloud_bytes=self.acc.cloud_bytes,
            pages_done=sum(r.pages_done for r in self.results),
            pages_stored=(estimate.pages_stored if estimate else 0)
            + sum(r.pages_stored for r in self.results),
            ocr_failures=tuple(ocr_failures),
            failures=failures,
            interrupted=self.interrupted,
            interrupted_in_survey=in_survey,
            dry_run=options.dry_run or self.declined,
            evicted_from_run=evicted,
            declined=self.declined,
        )
        log.info("end exit_code=%d interrupted=%s pages_done=%d elapsed=%s", report.exit_code(),
                 report.interrupted, report.pages_done, report.elapsed)
        self.emitter.notify(FillFinished(report, report.exit_code(), options.skip_cloud))
        return report


__all__ = [
    "DEFAULT_FILE_FACTOR",
    "DEFAULT_PAGE_BYTES",
    "FillCapacityError",
    "FillUsageError",
    "capacity_message",
    "check_capacity",
    "estimate_time",
    "estimate_volume",
    "run_fill",
    "sample_tasks",
]
