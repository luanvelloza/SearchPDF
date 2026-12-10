"""Pipes / orchestrator of ``spdf find`` (specs/007-find, ARQUITETURA §6).

discovery -> [worker processes: extraction + matching] -> report (table, summary, list CSV)

The same plumbing as ``spdf extract`` (pipeline_common), so both find the same pages; only
the final consumer differs: no PDFs, no run folder, no relatorio.csv.
"""

from __future__ import annotations

import dataclasses
import errno
import os
import time
from datetime import timedelta
from pathlib import Path

from spdf.export import sanitize_term
from spdf.report import RunAccumulator, write_find_csv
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
from spdf.shared import (
    FindOptions,
    InputGuard,
    MatchMode,
    RunReport,
    candidates,
    to_extended,
)
from spdf.shared.events import RunControl, RunFinished, RunListener, RunStarted

LIST_PREFIX = "lista"


def list_file(path: Path, term: str, mode: MatchMode, *, as_folder: bool = False) -> Path:
    """Where --csv writes: the file given, or ``lista-<termo>.csv`` inside a folder.

    ``path`` is a folder when it already is one, or when the user typed it as one
    (``as_folder``: ending in a separator). The term follows the rule of the PDF names.
    """
    if as_folder or os.path.isdir(to_extended(path)):
        return path / f"{LIST_PREFIX}-{sanitize_term(term, mode)}.csv"
    return path


def blocking_file(path: Path) -> Path | None:
    """The first existing ancestor of ``path`` that is a file (so the folder cannot exist)."""
    for parent in path.parents:
        if os.path.exists(to_extended(parent)):
            return None if os.path.isdir(to_extended(parent)) else parent
    return None


def run_find(options: FindOptions, listener: RunListener | None = None,
             control: RunControl | None = None) -> RunReport:
    """Run the find pipeline. Options must already be validated by the CLI.

    Events go to ``listener`` (012); see run_extract.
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


def _run(options: FindOptions, guard: InputGuard, emitter: EventEmitter,
         fuzzy_skipped: str | None) -> RunReport:
    started = time.monotonic()
    acc = RunAccumulator()
    acc.files_only = options.files_only
    log.info("start find target=%r input=%s mode=%s files_only=%s", options.target,
             options.input_dir, options.mode.name, options.files_only)
    emitter.notify(RunStarted("find", options.input_dir))

    to_process, options = files_to_process(options, acc, emitter)
    ocr, workers = ocr_settings(options, guard)
    setup_accumulator(acc, options, ocr, fuzzy_skipped)
    process_all(to_process, options, workers, ocr, acc, emitter, first_only=options.files_only)

    report = acc.build(None, timedelta(seconds=time.monotonic() - started))
    report = _write_list(report, options, guard)
    log_end(report)
    emitter.notify(RunFinished(report, report.exit_code(), options.skip_cloud, False))
    return report


def _write_list(report: RunReport, options: FindOptions, guard: InputGuard) -> RunReport:
    """--csv: the list, never overwriting (" (2)", " (3)"...); also after an interruption.

    Without --csv, nothing is written (FR-021).

    A write that fails after the search (no permission, disk full...) does not lose the
    result: the table is still shown and the summary says why the list was not written
    (exit code 3, principle III).
    """
    if options.csv_path is None:
        return report
    guard.check_write_target(options.csv_path.parent)
    try:
        os.makedirs(to_extended(options.csv_path.parent), exist_ok=True)
        for candidate in candidates(options.csv_path):
            guard.check_write_target(candidate)
            if os.path.isdir(to_extended(candidate)):
                continue  # a folder with that name: take the next name
            try:
                write_find_csv(report, candidate, options.target, options.files_only,
                               options.input_dir, options.mode)
            except FileExistsError:
                continue
            log.info("list %s rows=%d", candidate, len(report.matches))
            return dataclasses.replace(report, csv_path=candidate)
    except OSError as exc:
        reason = _write_error(exc)
        log.error("list %s not written: %s", options.csv_path, exc)
        return dataclasses.replace(report, csv_error=f"{options.csv_path}: {reason}")
    raise AssertionError("unreachable")


def _write_error(exc: OSError) -> str:
    if isinstance(exc, PermissionError):
        return "sem permissão para gravar (ou o arquivo está aberto em outro programa)"
    if exc.errno == errno.ENOSPC:
        return "disco cheio"
    return exc.strerror or type(exc).__name__
