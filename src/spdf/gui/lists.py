"""The list of pages found, as the screen sees it (013 data-model PageRow, research R7).

The list is kept in Python (FoundList): the screen only sends back the ids of the marked pages,
so a marked page is always one that this window found.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from spdf.shared import (
    InputGuard,
    ListIssueKind,
    MatchKind,
    MatchMode,
    RunReport,
    UnconfirmedReason,
    strip_extended,
)

_REASONS = {reason.label: reason.name for reason in UnconfirmedReason}
_HOW_TO = re.compile(r"\s*Gere a lista com:.*$", re.DOTALL)  # a command line hint (FR-024)


@dataclass(frozen=True)
class FoundList:
    """The last list of the window: a review, or a saved list that was checked."""

    run_id: int
    report: RunReport
    term: str
    mode: MatchMode
    folders: tuple[Path, ...]  # read-only: the input folder, or the folders of the list's PDFs
    list_dir: Path
    ocr_rotate: str | None = None  # of the review: the same text already read is reused

    @property
    def guard(self) -> InputGuard:
        return InputGuard(*self.folders, from_list=True)


def page_rows(report: RunReport) -> list[dict[str, Any]]:
    """One PageRow per page found; ``id`` is the position in ``report.matches``."""
    return [{
        "id": i,
        "path": strip_extended(pdf.path),
        "relative_path": strip_extended(pdf.relative_path),
        "page": match.page_number,
        "kind": "approximate" if match.kind is MatchKind.APPROXIMATE else "exact",
        "similarity": match.similarity,
        "via_ocr": match.ocr_engine if match.via_ocr else None,
        "snippet": match.snippet,
        "marked": True,
    } for i, (pdf, match) in enumerate(report.matches)]


def list_notice(report: RunReport) -> dict[str, list[dict[str, Any]]]:
    """The rows of a list that will not be extracted: the invalid ones and the pages that no
    longer match. ``reason`` is the UnconfirmedReason, for the texts of the screen."""
    notice: dict[str, list[dict[str, Any]]] = {"invalid": [], "unconfirmed": []}
    names = {ListIssueKind.INVALID: "invalid", ListIssueKind.UNCONFIRMED: "unconfirmed"}
    for issue in report.list_issues:
        if issue.kind in names:
            notice[names[issue.kind]].append({
                "lines": list(issue.lines), "file": issue.file, "page": issue.page,
                "detail": issue.detail, "reason": _REASONS.get(issue.detail)})
    return notice


def list_error_detail(message: str) -> str:
    """The reason a list cannot be used, in one line and without the command line hint."""
    return " ".join(_HOW_TO.sub("", message).split()).rstrip(".")
