"""Windows-aware path helpers (research R3 and R6)."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from pathlib import Path

_EXTENDED_PREFIX = "\\\\?\\"
_EXTENDED_UNC_PREFIX = "\\\\?\\UNC\\"
_DRIVE_ONLY = re.compile(r"^[A-Za-z]:$")


def clean_user_path(raw: str) -> str:
    """Clean a path typed by the user.

    Removes surrounding whitespace and stray quotes. On Windows, ``"D:\\RH\\"`` reaches
    the program as ``D:\\RH"``; this turns it back into ``D:\\RH``.
    """
    cleaned = raw.strip().strip('"').strip()
    if _DRIVE_ONLY.match(cleaned):
        cleaned += "\\"
    return cleaned


def typed_as_folder(raw: str) -> bool:
    """True if the user typed a path ending in a separator (``D:\\Listas\\``).

    Also when quoted: on Windows, ``"D:\\Listas\\"`` reaches the program as ``D:\\Listas"``.
    """
    text = raw.strip()
    return text.endswith(("\\", "/")) or (text.endswith('"') and not text.startswith('"'))


def strip_extended(path: str | os.PathLike[str]) -> str:
    """Remove a ``\\\\?\\`` prefix, if present."""
    text = os.fspath(path)
    if text.startswith(_EXTENDED_UNC_PREFIX):
        return "\\\\" + text[len(_EXTENDED_UNC_PREFIX):]
    if text.startswith(_EXTENDED_PREFIX):
        return text[len(_EXTENDED_PREFIX):]
    return text


def resolve(path: str | os.PathLike[str]) -> Path:
    """Absolute path with ``..``, links and junctions resolved (target may not exist)."""
    return Path(strip_extended(path)).resolve(strict=False)


def to_extended(path: str | os.PathLike[str]) -> str:
    """Extended-length form for Windows file I/O (paths longer than 260 characters)."""
    text = os.fspath(path)
    if os.name != "nt":
        return os.path.abspath(text)
    if text.startswith(_EXTENDED_PREFIX):
        return text
    absolute = os.path.abspath(text)
    if absolute.startswith("\\\\"):
        return _EXTENDED_UNC_PREFIX + absolute[2:]
    return _EXTENDED_PREFIX + absolute


def _normalized(path: str | os.PathLike[str]) -> str:
    return os.path.normcase(os.path.abspath(strip_extended(path)))


def same_path(a: str | os.PathLike[str], b: str | os.PathLike[str]) -> bool:
    """True if both paths name the same file (case-insensitive on Windows)."""
    return _normalized(a) == _normalized(b)


def is_within(child: str | os.PathLike[str], parent: str | os.PathLike[str]) -> bool:
    """True if ``child`` is ``parent`` or lies inside it (case-insensitive on Windows).

    Both paths should already be resolved (see :func:`resolve`).
    """
    child_n, parent_n = _normalized(child), _normalized(parent)
    try:
        return os.path.commonpath([child_n, parent_n]) == parent_n
    except ValueError:  # different drives
        return False


_NAMED_SUFFIXES = (".pdf", ".csv")


def candidates(path: Path) -> Iterator[Path]:
    """``path``, then Windows-style ``name (2).ext``, ``name (3).ext``, ...

    For .pdf and .csv files the number goes before the extension; for anything else (run
    folders such as ``spdf_<termo>_<data-hora>``) it is appended to the whole name.
    """
    yield path
    if path.suffix.lower() in _NAMED_SUFFIXES:
        stem, suffix = path.stem, path.suffix
    else:
        stem, suffix = path.name, ""
    n = 2
    while True:
        yield path.with_name(f"{stem} ({n}){suffix}")
        n += 1
