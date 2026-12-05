"""Names of the run folder and of the generated PDFs (research R10)."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import PurePath

from spdf.shared import MatchMode, candidates  # candidates moved to shared (007)

TERM_MAX = 40
NAME_MAX = 200
_RESERVED_FOR_SUFFIX = len(" (999)")
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_term(target: str, mode: MatchMode) -> str:
    """Term as typed, made safe for file names; ``regex`` for regular expressions."""
    if mode is MatchMode.REGEX:
        return "regex"
    text = _INVALID.sub("_", target.strip())
    text = re.sub(r"\s+", "-", text)
    text = text[:TERM_MAX].rstrip(". ")
    return text or "termo"


def run_dir_name(term: str, started_at: datetime) -> str:
    """``spdf_<termo>_<AAAA-MM-DD_HHMM>`` (ExtractOptions.started_at, minute precision)."""
    return f"spdf_{term}_{started_at:%Y-%m-%d_%H%M}"


def output_file_name(relative_path: PurePath, term: str, page: int | None = None) -> str:
    """``<nome original>-<termo>[-p<NNN>].pdf``; only the original name is shortened."""
    tail = f"-{term}" + (f"-p{page:03d}" if page is not None else "") + ".pdf"
    room = max(1, NAME_MAX - _RESERVED_FOR_SUFFIX - len(tail))
    stem = PurePath(relative_path).stem[:room].rstrip(". ") or "arquivo"
    return stem + tail


__all__ = ["candidates", "output_file_name", "run_dir_name", "sanitize_term"]
