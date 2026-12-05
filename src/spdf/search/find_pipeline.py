"""Pipes / orchestrator of ``spdf find`` (specs/007-find, ARQUITETURA §6).

discovery -> [worker processes: extraction + matching] -> report (table, summary, list CSV)

The same plumbing as ``spdf extract`` (pipeline_common), so both find the same pages; only
the final consumer differs: no PDFs, no run folder, no relatorio.csv.
"""

from __future__ import annotations

import dataclasses
import os
import time
from datetime import timedelta

from spdf.report import ConsoleUI, RunAccumulator, write_find_csv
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
from spdf.shared import FindOptions, InputGuard, RunReport, candidates, to_extended


def run_find(options: FindOptions) -> RunReport:
    """Run the find pipeline. Options must already be validated by the CLI."""
    options, fuzzy_skipped = with_fuzzy_rules(options)
    guard = InputGuard(options.input_dir)
    handler = open_log(options, guard)
    log_config_warnings(options)
    try:
        return _run(options, guard, fuzzy_skipped)
    finally:
        close_log(handler)


def _run(options: FindOptions, guard: InputGuard, fuzzy_skipped: str | None) -> RunReport:
    started = time.monotonic()
    ui = ConsoleUI(options.verbosity)
    ui.show_found = True
    ui.files_only = options.files_only
    acc = RunAccumulator()
    acc.files_only = options.files_only
    log.info("start find target=%r input=%s mode=%s files_only=%s", options.target,
             options.input_dir, options.mode.name, options.files_only)

    to_process = files_to_process(options, acc, ui)
    ocr, workers = ocr_settings(options, guard)
    setup_accumulator(acc, options, ocr, fuzzy_skipped)
    process_all(to_process, options, workers, ocr, acc, ui, first_only=options.files_only)

    report = acc.build(None, timedelta(seconds=time.monotonic() - started))
    report = _write_list(report, options, guard)
    log_end(report)
    ui.find_table(report, options.target, options.input_dir)
    ui.find_summary(report, skip_cloud=options.skip_cloud)
    return report


def _write_list(report: RunReport, options: FindOptions, guard: InputGuard) -> RunReport:
    """--csv: the list, never overwriting (" (2)", " (3)"...); also after an interruption.

    Without --csv, nothing is written (FR-021).
    """
    if options.csv_path is None:
        return report
    guard.check_write_target(options.csv_path.parent)
    os.makedirs(to_extended(options.csv_path.parent), exist_ok=True)
    for candidate in candidates(options.csv_path):
        guard.check_write_target(candidate)
        try:
            write_find_csv(report, candidate, options.target, options.files_only,
                           options.input_dir)
        except FileExistsError:
            continue
        log.info("list %s rows=%d", candidate, len(report.matches))
        return dataclasses.replace(report, csv_path=candidate)
    raise AssertionError("unreachable")
