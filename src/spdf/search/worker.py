"""Work done for one PDF inside a worker process: extraction -> matching."""

from __future__ import annotations

import signal
from functools import lru_cache

from spdf.extraction import classify_failure, iter_page_texts
from spdf.matching import Matcher, build_matcher
from spdf.shared import FileResult, Match, MatchMode, PdfFile


def init_worker() -> None:
    """Workers ignore Ctrl+C; the main process coordinates the interruption."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


@lru_cache(maxsize=4)
def _matcher(mode: MatchMode, target: str) -> Matcher:
    return build_matcher(mode, target)


def process_file(pdf_file: PdfFile, mode: MatchMode, target: str) -> FileResult:
    """Extract and compare every page of one PDF. Never raises for a bad file."""
    matcher = _matcher(mode, target)
    total = without_text = 0
    matches: list[Match] = []
    try:
        for page in iter_page_texts(pdf_file):
            total += 1
            if not page.text.strip():
                without_text += 1
                continue
            match = matcher.match_page(page)
            if match is not None:
                matches.append(match)
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FileResult(file=pdf_file, failure=classify_failure(exc, pdf_file))
    return FileResult(
        file=pdf_file,
        pages_total=total,
        pages_without_text=without_text,
        matches=tuple(matches),
    )
