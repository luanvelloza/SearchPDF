"""Pipes / orchestrator of ``spdf extract`` (ARQUITETURA §7, research R9).

discovery -> [worker processes: extraction + matching] -> export + report
"""

from __future__ import annotations

import dataclasses
import logging
import os
import time
from collections.abc import Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from datetime import timedelta
from pathlib import Path

from spdf.discovery import discover
from spdf.export import Exporter
from spdf.extraction import OcrCache, OcrSettings, default_cache_dir
from spdf.matching import fuzzy_applicable, fuzzy_skip_reason
from spdf.report import REPORT_NAME, ConsoleUI, RunAccumulator, write_csv
from spdf.search.ocr_admin import engine_name, validate_ocr
from spdf.search.worker import init_worker, process_file
from spdf.shared import (
    ExtractOptions,
    FailureReason,
    FileFailure,
    FileResult,
    InputGuard,
    PdfFile,
    RunReport,
    to_extended,
)

log = logging.getLogger("spdf")
log.addHandler(logging.NullHandler())  # without --log, nothing is logged (no stderr fallback)
log.propagate = False


def _open_log(options: ExtractOptions, guard: InputGuard) -> logging.Handler | None:
    """--log: full detail in a file (validated to be outside the input)."""
    if options.log_file is None:
        return None
    guard.check_write_target(options.log_file)
    os.makedirs(to_extended(options.log_file.parent), exist_ok=True)
    handler = logging.FileHandler(to_extended(options.log_file), mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return handler


def _log_result(result: FileResult) -> None:
    rel = result.file.relative_path
    if result.failure is not None:
        log.warning("not-verified %s reason=%s detail=%s", rel, result.failure.reason.name,
                    result.failure.detail)
    else:
        pages = ",".join(str(m.page_number) for m in result.matches)
        log.info("verified %s pages=%d without_text=%d matches=%d [%s] ocr=%d ocr_cached=%d",
                 rel, result.pages_total, result.pages_without_text, len(result.matches), pages,
                 result.pages_ocr, result.pages_ocr_cached)
        for failure in result.ocr_failures:
            log.warning("ocr-failed %s page=%d detail=%s", rel, failure.page_number, failure.detail)


def _run_files(files: list[PdfFile], options: ExtractOptions, workers: int,
               ocr: OcrSettings | None) -> Iterator[FileResult]:
    """Process files in parallel (one PDF per task), yielding results as they finish."""
    workers = max(1, min(workers, len(files)))
    args = (options.mode, options.target, ocr,
            options.fuzzy_threshold if options.fuzzy else None)
    if workers == 1:
        for pdf_file in files:
            yield process_file(pdf_file, *args)
        return

    pending = iter(files)
    pool = ProcessPoolExecutor(max_workers=workers, initializer=init_worker)
    in_flight: set[Future[FileResult]] = set()
    try:
        for _ in range(2 * workers):  # bounded window keeps memory flat
            nxt = next(pending, None)
            if nxt is None:
                break
            in_flight.add(pool.submit(process_file, nxt, *args))
        while in_flight:
            done, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)
            for future in done:
                nxt = next(pending, None)
                if nxt is not None:
                    in_flight.add(pool.submit(process_file, nxt, *args))
                yield future.result()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def _ocr_settings(options: ExtractOptions, guard: InputGuard) -> tuple[OcrSettings | None, int]:
    """OCR settings for the workers and the effective number of processes."""
    if not options.ocr:
        return None, options.workers
    workers = validate_ocr(options)
    cache_dir = default_cache_dir()
    guard.check_write_target(cache_dir)  # the cache never lives inside the input (principle I)
    cache = OcrCache(cache_dir)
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
        cache_dir=str(cache_dir),
        rotate=options.ocr_rotate,
    )
    return settings, workers


def _enforce_cache_limit(ocr: OcrSettings | None, limit: int) -> None:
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


def _with_fuzzy_rules(options: ExtractOptions) -> tuple[ExtractOptions, str | None]:
    """Turn the fuzzy search off for terms it does not apply to (FR-007), whatever turned it
    on; the reason (or None for number-only terms) goes to the summary."""
    skipped = options.fuzzy_skipped
    if options.fuzzy and not fuzzy_applicable(options.target):
        skipped = fuzzy_skip_reason(options.target)
        options = dataclasses.replace(options, fuzzy=False)
    return options, skipped


def run_extract(options: ExtractOptions) -> RunReport:
    """Run the extract pipeline. Options must already be validated by the CLI."""
    options, fuzzy_skipped = _with_fuzzy_rules(options)
    guard = InputGuard(options.input_dir)
    handler = _open_log(options, guard)
    for warning in options.config_warnings:  # FR-016 of 009
        log.warning("config-warning %s", warning)
    try:
        return _run(options, guard, fuzzy_skipped)
    finally:
        if handler is not None:
            log.removeHandler(handler)
            handler.close()


def _run(options: ExtractOptions, guard: InputGuard, fuzzy_skipped: str | None = None) -> RunReport:
    started = time.monotonic()
    ui = ConsoleUI(options.verbosity)
    acc = RunAccumulator()
    log.info("start target=%r input=%s output=%s mode=%s dry_run=%s", options.target,
             options.input_dir, options.output_dir, options.mode.name, options.dry_run)

    def on_dir_error(rel, exc: OSError) -> None:
        acc.add_failure(FileFailure(rel, FailureReason.READ_ERROR, str(exc)))

    files = list(discover(
        options.input_dir,
        recursive=options.recursive,
        include=options.include,
        exclude=options.exclude,
        on_error=on_dir_error,
    ))
    acc.files_found = len(files)
    cloud = [f for f in files if f.cloud_only]
    acc.cloud_files = len(cloud)
    acc.cloud_bytes = sum(f.size for f in cloud)
    ui.cloud_warning(acc.cloud_files, acc.cloud_bytes, options.skip_cloud)

    to_process: list[PdfFile] = []
    for pdf_file in files:
        if pdf_file.cloud_only and options.skip_cloud:
            acc.add_failure(FileFailure(pdf_file.relative_path, FailureReason.CLOUD_SKIPPED))
        else:
            to_process.append(pdf_file)

    ocr, workers = _ocr_settings(options, guard)
    acc.ocr_engine = ocr.engine_name if ocr else None
    acc.ocr_from_config = ocr is not None and options.ocr_source == "config"
    acc.fuzzy = options.fuzzy
    acc.fuzzy_from_config = options.fuzzy and options.fuzzy_source == "config"
    acc.fuzzy_skipped = fuzzy_skipped
    exporter = None if options.dry_run else Exporter(options, guard)
    results: list[FileResult] = []
    processed: set = set()
    ui.start(len(to_process))
    try:
        for result in _run_files(to_process, options, workers, ocr):
            results.append(result)
            processed.add(result.file.relative_path)
            acc.add_result(result)
            ui.advance(result)
            _log_result(result)
    except KeyboardInterrupt:
        acc.interrupted = True
    finally:
        ui.finish()
    _enforce_cache_limit(ocr, options.ocr_cache_limit)

    if acc.interrupted:
        for pdf_file in to_process:
            if pdf_file.relative_path not in processed:
                acc.add_failure(FileFailure(pdf_file.relative_path, FailureReason.INTERRUPTED))

    if exporter is not None:
        acc.add_exports(exporter.export_all(results))
        for failure in exporter.failures:
            acc.add_failure(failure)

    run_dir = exporter.run_dir if exporter is not None else None
    report = acc.build(run_dir, timedelta(seconds=time.monotonic() - started))
    if run_dir is not None and options.write_report:
        guard.check_write_target(run_dir / REPORT_NAME)
        write_csv(report, run_dir, options.input_dir)
    for export in report.exports:
        log.info("exported %s pages=%s -> %s", export.source, list(export.pages), export.output_path)
    for failure in report.failures:
        if failure.reason in (FailureReason.CLOUD_SKIPPED, FailureReason.INTERRUPTED,
                              FailureReason.WRITE_ERROR, FailureReason.READ_ERROR):
            log.warning("not-verified %s reason=%s", failure.relative_path, failure.reason.name)
    log.info("end exit_code=%d interrupted=%s elapsed=%s", report.exit_code(), report.interrupted,
             report.elapsed)

    if options.dry_run:
        ui.dry_run_table(report)
    ui.summary(report, skip_cloud=options.skip_cloud, dry_run=options.dry_run)
    return report
