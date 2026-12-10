"""Run aggregation: collects the results of a run and builds the RunReport (012 R4: data, not
presentation; used by the pipelines, which never import the console)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from spdf.shared import (
    ExportResult,
    FileFailure,
    FileResult,
    ListIssue,
    ListIssueKind,
    Match,
    MatchMode,
    OcrPageFailure,
    PdfFile,
    RunReport,
    source_sort_key,
)

_ISSUE_ORDER = {ListIssueKind.UNCONFIRMED: 0, ListIssueKind.INVALID: 1,
                ListIssueKind.DUPLICATE: 2, ListIssueKind.IGNORED: 3}


def _issue_key(issue: ListIssue) -> tuple:
    """By kind, then path, page and line (010 research R13)."""
    page = int(issue.page) if issue.page.isdigit() else 0
    return (_ISSUE_ORDER[issue.kind], issue.file.casefold(), page, issue.lines)


class RunAccumulator:
    """Collects FileResults, failures and exports and builds the RunReport."""

    def __init__(self) -> None:
        self.files_found = 0
        self.cloud_files = 0
        self.cloud_bytes = 0
        self.interrupted = False
        self.ocr_engine: str | None = None
        self.ocr_from_config = False
        self.fuzzy = False
        self.fuzzy_skipped: str | None = None
        self.fuzzy_from_config = False
        self.files_only = False
        # extract --from-csv (010)
        self.list_path: Path | None = None
        self.list_rows = 0
        self.list_mode: MatchMode | None = None
        self.list_mode_source: str | None = None
        self.pages_requested = 0
        self.list_issues: list[ListIssue] = []
        self._verified = 0
        self._pages = 0
        self._without_text = 0
        self._pages_ocr = 0
        self._pages_ocr_cached = 0
        self._matches: list[tuple[PdfFile, Match]] = []
        self._failures: list[FileFailure] = []
        self._ocr_failures: list[OcrPageFailure] = []
        self._exports: list[ExportResult] = []

    def add_result(self, result: FileResult) -> None:
        if result.failure is not None:
            self._failures.append(result.failure)
            return
        self._verified += 1
        self._pages += result.pages_total
        self._without_text += result.pages_without_text
        self._pages_ocr += result.pages_ocr
        self._pages_ocr_cached += result.pages_ocr_cached
        self._ocr_failures.extend(result.ocr_failures)
        self._matches.extend((result.file, m) for m in result.matches)

    def add_failure(self, failure: FileFailure) -> None:
        self._failures.append(failure)

    def add_exports(self, exports: list[ExportResult]) -> None:
        self._exports.extend(exports)

    def build(self, output_run_dir: Path | None, elapsed: timedelta) -> RunReport:
        matches = sorted(
            self._matches, key=lambda fm: (source_sort_key(fm[0].relative_path), fm[1].page_number)
        )
        failures = sorted(self._failures, key=lambda f: source_sort_key(f.relative_path))
        ocr_failures = sorted(self._ocr_failures,
                              key=lambda f: (source_sort_key(f.relative_path), f.page_number))
        return RunReport(
            files_found=self.files_found,
            files_verified=self._verified,
            pages_verified=self._pages,
            pages_without_text=self._without_text,
            cloud_files=self.cloud_files,
            cloud_bytes=self.cloud_bytes,
            matches=tuple(matches),
            failures=tuple(failures),
            exports=tuple(self._exports),
            output_run_dir=output_run_dir,
            interrupted=self.interrupted,
            elapsed=elapsed,
            pages_ocr=self._pages_ocr,
            pages_ocr_cached=self._pages_ocr_cached,
            ocr_failures=tuple(ocr_failures),
            ocr_engine=self.ocr_engine,
            ocr_from_config=self.ocr_from_config,
            fuzzy=self.fuzzy,
            fuzzy_skipped=self.fuzzy_skipped,
            fuzzy_from_config=self.fuzzy_from_config,
            files_only=self.files_only,
            list_path=self.list_path,
            list_rows=self.list_rows,
            list_mode=self.list_mode,
            list_mode_source=self.list_mode_source,
            pages_requested=self.pages_requested,
            list_issues=tuple(sorted(self.list_issues, key=_issue_key)),
        )
