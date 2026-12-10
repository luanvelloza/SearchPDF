"""Pipes / orchestrator of ``spdf extract`` (ARQUITETURA §7, research R9).

discovery -> [worker processes: extraction + matching] -> export + report

The plumbing shared with ``spdf find`` lives in pipeline_common.
"""

from __future__ import annotations

import time
from datetime import timedelta

from spdf.export import Exporter
from spdf.report import REPORT_NAME, RunAccumulator, write_csv
from spdf.search.pipeline_common import (
    EventEmitter,
    close_log,
    files_to_process,
    log,
    log_config_warnings,
    log_end,
    ocr_settings,
    open_log,
    process_all,
    setup_accumulator,
    with_fuzzy_rules,
)
from spdf.shared import ExtractOptions, InputGuard, RunReport
from spdf.shared.events import RunControl, RunFinished, RunListener, RunStarted


def run_extract(options: ExtractOptions, listener: RunListener | None = None,
                control: RunControl | None = None) -> RunReport:
    """Run the extract pipeline. Options must already be validated by the CLI.

    What happens is told to ``listener`` (events, 012); ``control`` asks the run to stop.
    A failure of the listener ends the run as an interruption and raises ListenerError.
    """
    options, fuzzy_skipped = with_fuzzy_rules(options)
    guard = InputGuard(options.input_dir)
    handler = open_log(options, guard)
    log_config_warnings(options)
    emitter = EventEmitter(listener, control)
    try:
        report = _run(options, guard, emitter, fuzzy_skipped)
    finally:
        close_log(handler)
    emitter.raise_if_failed(report)
    return report


def _run(options: ExtractOptions, guard: InputGuard, emitter: EventEmitter,
         fuzzy_skipped: str | None = None) -> RunReport:
    started = time.monotonic()
    acc = RunAccumulator()
    log.info("start target=%r input=%s output=%s mode=%s dry_run=%s", options.target,
             options.input_dir, options.output_dir, options.mode.name, options.dry_run)
    emitter.notify(RunStarted("extract", options.input_dir))

    to_process, options = files_to_process(options, acc, emitter)
    ocr, workers = ocr_settings(options, guard)
    setup_accumulator(acc, options, ocr, fuzzy_skipped)
    exporter = None if options.dry_run else Exporter(options, guard)
    results = process_all(to_process, options, workers, ocr, acc, emitter)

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
    log_end(report)

    emitter.notify(RunFinished(report, report.exit_code(), options.skip_cloud, options.dry_run))
    return report
