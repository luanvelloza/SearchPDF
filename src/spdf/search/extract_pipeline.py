"""Pipes / orchestrator of ``spdf extract`` (ARQUITETURA §7, research R9).

discovery -> [worker processes: extraction + matching] -> export + report

The plumbing shared with ``spdf find`` lives in pipeline_common.
"""

from __future__ import annotations

import time
from datetime import timedelta

from spdf.export import Exporter
from spdf.report import REPORT_NAME, RunAccumulator, write_csv
from spdf.report.console import ConsoleUI
from spdf.search.pipeline_common import (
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


def run_extract(options: ExtractOptions) -> RunReport:
    """Run the extract pipeline. Options must already be validated by the CLI."""
    options, fuzzy_skipped = with_fuzzy_rules(options)
    guard = InputGuard(options.input_dir)
    handler = open_log(options, guard)
    log_config_warnings(options)
    try:
        return _run(options, guard, fuzzy_skipped)
    finally:
        close_log(handler)


def _run(options: ExtractOptions, guard: InputGuard, fuzzy_skipped: str | None = None) -> RunReport:
    started = time.monotonic()
    ui = ConsoleUI(options.verbosity)
    acc = RunAccumulator()
    log.info("start target=%r input=%s output=%s mode=%s dry_run=%s", options.target,
             options.input_dir, options.output_dir, options.mode.name, options.dry_run)

    to_process = files_to_process(options, acc, ui)
    ocr, workers = ocr_settings(options, guard)
    setup_accumulator(acc, options, ocr, fuzzy_skipped)
    exporter = None if options.dry_run else Exporter(options, guard)
    results = process_all(to_process, options, workers, ocr, acc, ui)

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

    if options.dry_run:
        ui.dry_run_table(report)
    ui.summary(report, skip_cloud=options.skip_cloud, dry_run=options.dry_run)
    return report
