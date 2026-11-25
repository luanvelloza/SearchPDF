"""Pipes / orchestrator of ``spdf extract`` (ARQUITETURA §7, research R9).

discovery -> [worker processes: extraction + matching] -> export + report
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from datetime import timedelta

from spdf.discovery import discover
from spdf.export import Exporter
from spdf.report import ConsoleUI, RunAccumulator
from spdf.search.worker import init_worker, process_file
from spdf.shared import (
    ExtractOptions,
    FailureReason,
    FileFailure,
    FileResult,
    InputGuard,
    PdfFile,
    RunReport,
)


def _run_files(files: list[PdfFile], options: ExtractOptions) -> Iterator[FileResult]:
    """Process files in parallel (one PDF per task), yielding results as they finish."""
    workers = max(1, min(options.workers, len(files)))
    if workers == 1:
        for pdf_file in files:
            yield process_file(pdf_file, options.mode, options.target)
        return

    pending = iter(files)
    pool = ProcessPoolExecutor(max_workers=workers, initializer=init_worker)
    in_flight: set[Future[FileResult]] = set()
    try:
        for _ in range(2 * workers):  # bounded window keeps memory flat
            nxt = next(pending, None)
            if nxt is None:
                break
            in_flight.add(pool.submit(process_file, nxt, options.mode, options.target))
        while in_flight:
            done, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)
            for future in done:
                nxt = next(pending, None)
                if nxt is not None:
                    in_flight.add(pool.submit(process_file, nxt, options.mode, options.target))
                yield future.result()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def run_extract(options: ExtractOptions) -> RunReport:
    """Run the extract pipeline. Options must already be validated by the CLI."""
    started = time.monotonic()
    guard = InputGuard(options.input_dir)
    ui = ConsoleUI(options.verbosity)
    acc = RunAccumulator()

    def on_dir_error(rel, exc: OSError) -> None:
        acc.add_failure(FileFailure(rel, FailureReason.READ_ERROR, str(exc)))

    files = list(discover(options.input_dir, recursive=options.recursive, on_error=on_dir_error))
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

    exporter = None if options.dry_run else Exporter(options, guard)
    results: list[FileResult] = []
    processed: set = set()
    ui.start(len(to_process))
    try:
        for result in _run_files(to_process, options):
            results.append(result)
            processed.add(result.file.relative_path)
            acc.add_result(result)
            ui.advance(result)
    except KeyboardInterrupt:
        acc.interrupted = True
    finally:
        ui.finish()

    if acc.interrupted:
        for pdf_file in to_process:
            if pdf_file.relative_path not in processed:
                acc.add_failure(FileFailure(pdf_file.relative_path, FailureReason.INTERRUPTED))

    if exporter is not None:
        acc.add_exports(exporter.export_all(results))
        for failure in exporter.failures:
            acc.add_failure(failure)

    report = acc.build(
        exporter.run_dir if exporter is not None else None,
        timedelta(seconds=time.monotonic() - started),
    )
    ui.summary(report, skip_cloud=options.skip_cloud, dry_run=options.dry_run)
    return report
