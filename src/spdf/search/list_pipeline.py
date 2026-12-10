"""Pipes / orchestrator of ``spdf extract --from-csv`` (specs/010-extract-from-csv, R1).

find list (discovery) -> [workers: extraction of the listed pages + matching] -> export + report

Same plumbing, exporter and report as ``spdf extract``; only the producer (the list instead of
a folder scan) and the worker task (only the pages asked for) differ. The input guard protects
the folder of every listed PDF, from validation to the last write (R10, principle I).
"""

from __future__ import annotations

import dataclasses
import time
from datetime import timedelta

from spdf.export import Exporter
from spdf.matching import fuzzy_applicable
from spdf.report import REPORT_NAME, RunAccumulator, write_csv
from spdf.search import worker
from spdf.search.list_plan import ListPlan, lines_text
from spdf.search.ocr_admin import engine_name, validate_ocr
from spdf.search.pipeline_common import (
    EventEmitter,
    close_log,
    log,
    log_config_warnings,
    log_end,
    ocr_settings,
    open_log,
    process_all,
    run_tasks,
    setup_accumulator,
    with_fuzzy_rules,
)
from spdf.shared import (
    ExtractOptions,
    FailureReason,
    FileFailure,
    FileResult,
    InputGuard,
    ListedFile,
    ListIssue,
    ListIssueKind,
    MatchMode,
    RunReport,
    strip_extended,
)
from spdf.shared.events import (
    CloudFilesFound,
    RunControl,
    RunFinished,
    RunListener,
    RunStarted,
)


def list_guard(plan: ListPlan) -> InputGuard:
    """The folders of the listed PDFs are read-only (research R10). The list's own folder is
    not a source folder: the output may sit next to the list."""
    return InputGuard(*plan.folders, from_list=True)


def needs_ocr(options: ExtractOptions, plan: ListPlan) -> bool:
    """OCR runs if turned on, or if the list has pages read by OCR, unless --no-ocr."""
    return not options.no_ocr and (options.ocr or plan.needs_ocr)


def typed_engine(options: ExtractOptions) -> str | None:
    """--ocr-engine typed in this run: it wins over the engines named by the list."""
    return options.ocr_engine if options.ocr_engine_source == "cli" else None


def list_engines(options: ExtractOptions, plan: ListPlan) -> tuple[str, ...]:
    """OCR engines this run will use: the ones the list names (or the typed --ocr-engine
    instead) and, with OCR on, the engine in effect for the other pages."""
    if options.no_ocr:
        return ()
    names: set[str] = set()
    if plan.needs_ocr:
        typed = typed_engine(options)
        names |= {typed} if typed else set(plan.engines)
    if options.ocr:
        names.add(engine_name(options))
    return tuple(sorted(names))


def run_extract_list(options: ExtractOptions, plan: ListPlan,
                     listener: RunListener | None = None,
                     control: RunControl | None = None) -> RunReport:
    """Run the pipeline of a find list. Options and plan must already be validated.

    Events go to ``listener`` (012); see run_extract.
    """
    options, fuzzy_skipped = with_fuzzy_rules(options)
    guard = list_guard(plan)
    handler = open_log(options, guard)
    log_config_warnings(options)
    emitter = EventEmitter(listener, control)
    try:
        report = _run(options, plan, guard, emitter, fuzzy_skipped)
    finally:
        close_log(handler)
    emitter.raise_if_failed(report)
    return report


def _check(options: ExtractOptions, auto_ocr: bool) -> worker.ListCheck:
    listed_fuzzy = (not options.no_fuzzy and options.mode is MatchMode.NORMALIZED
                    and fuzzy_applicable(options.target))
    return worker.ListCheck(
        fuzzy_all=options.fuzzy_threshold if options.fuzzy else None,
        fuzzy_listed=options.fuzzy_threshold if listed_fuzzy else None,
        ocr_auto=auto_ocr,
        ocr_off=options.no_ocr,
        fuzzy_off=options.no_fuzzy,
        engine_override=None if options.no_ocr else typed_engine(options),
    )


def _issues_of(results: list[FileResult]) -> list[ListIssue]:
    """Pages that no longer match and pages beyond the end, found by the workers."""
    issues = []
    for result in results:
        path = strip_extended(result.file.path)
        for page in result.unconfirmed:
            issues.append(ListIssue(ListIssueKind.UNCONFIRMED, page.lines, path,
                                    str(page.page_number) if page.page_number else "",
                                    page.text))
        for page, total in result.out_of_range:
            issues.append(ListIssue(
                ListIssueKind.INVALID, page.lines, path, str(page.page_number),
                f"página {page.page_number} não existe (o PDF tem {total} páginas)"))
    return issues


def _run(options: ExtractOptions, plan: ListPlan, guard: InputGuard, emitter: EventEmitter,
         fuzzy_skipped: str | None) -> RunReport:
    started = time.monotonic()
    acc = RunAccumulator()
    log.info("start list=%s encoding=%s delimiter=%r rows=%d target=%r mode=%s(%s) output=%s "
             "dry_run=%s", plan.path, plan.encoding, plan.delimiter, plan.rows, options.target,
             options.mode.name, plan.mode_source, options.output_dir, options.dry_run)
    emitter.notify(RunStarted("extract_list", options.input_dir))

    acc.files_found = len(plan.files)
    cloud = [lf for lf in plan.files if lf.file.cloud_only]
    acc.cloud_files = len(cloud)
    acc.cloud_bytes = sum(lf.file.size for lf in cloud)
    if acc.cloud_files:  # only when there are PDFs only in the cloud (contracts/events.md §2)
        emitter.notify(CloudFilesFound(acc.cloud_files, acc.cloud_bytes, options.skip_cloud))
    to_process: list[ListedFile] = []
    for listed in plan.files:
        if listed.file.cloud_only and options.skip_cloud:
            acc.add_failure(FileFailure(listed.file.relative_path, FailureReason.CLOUD_SKIPPED))
        else:
            to_process.append(listed)

    auto_ocr = options.ocr and not options.no_ocr
    ocr, workers = (None, options.workers)
    engines = list_engines(options, plan)
    if engines:
        # Settings of the other pages (engine in effect); the workers swap the engine for the
        # pages the list says were read by another one (spec, Session 2026-12-07).
        primary = engine_name(options) if options.ocr or typed_engine(options) else engines[0]
        ocr, workers = ocr_settings(dataclasses.replace(options, ocr=True, ocr_engine=primary),
                                    guard)
        for name in engines:
            if name != primary:
                workers = min(workers, validate_ocr(dataclasses.replace(
                    options, ocr=True, ocr_engine=name)))
    setup_accumulator(acc, options, ocr, fuzzy_skipped)
    if engines:
        acc.ocr_engine = " e ".join(engines)
    check = _check(options, auto_ocr)
    exporter = None if options.dry_run else Exporter(options, guard)
    results_iter = run_tasks(worker.process_listed, to_process,
                             (options.mode, options.target, ocr, check), workers, emitter)
    results = process_all([lf.file for lf in to_process], options, workers, ocr, acc, emitter,
                          results_iter=results_iter)

    if exporter is not None:
        acc.add_exports(exporter.export_all(results))
        for failure in exporter.failures:
            acc.add_failure(failure)

    whole = {lf.file.relative_path for lf in to_process if lf.whole}
    acc.list_path = plan.path
    acc.list_rows = plan.rows
    acc.list_mode = plan.mode
    acc.list_mode_source = plan.mode_source
    acc.pages_requested = (sum(len(lf.pages) for lf in plan.files)
                           + sum(r.pages_total for r in results if r.file.relative_path in whole))
    acc.list_issues = [*plan.issues, *_issues_of(results)]

    run_dir = exporter.run_dir if exporter is not None else None
    report = acc.build(run_dir, timedelta(seconds=time.monotonic() - started))
    if run_dir is not None and options.write_report:
        guard.check_write_target(run_dir / REPORT_NAME)
        write_csv(report, run_dir, options.input_dir)
    for export in report.exports:
        log.info("exported %s pages=%s -> %s", export.source, list(export.pages), export.output_path)
    for issue in report.list_issues:
        log.warning("list-%s %s %s p=%s %s", issue.kind.name.lower(), lines_text(issue.lines),
                    issue.file, issue.page, issue.detail)
    log_end(report)

    emitter.notify(RunFinished(report, report.exit_code(), options.skip_cloud, options.dry_run))
    return report
