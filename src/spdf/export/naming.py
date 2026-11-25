"""Names of the run folder and of the generated PDFs (research R10)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path, PurePath

from spdf.shared import MatchMode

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


def candidates(path: Path) -> Iterator[Path]:
    """``path``, then Windows-style ``name (2).ext``, ``name (3).ext``, ..."""
    yield path
    stem, suffix = (path.stem, path.suffix) if path.suffix.lower() == ".pdf" else (path.name, "")
    n = 2
    while True:
        yield path.with_name(f"{stem} ({n}){suffix}")
        n += 1
