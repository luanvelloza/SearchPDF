"""Shared contracts and the input guard. Imports nothing else from the project."""

from spdf.shared.contracts import (
    ExportResult,
    ExtractOptions,
    FailureReason,
    FileFailure,
    FileResult,
    Match,
    MatchMode,
    PageText,
    PdfFile,
    RunReport,
    TextSource,
    Verbosity,
    source_sort_key,
)
from spdf.shared.guard import GuardViolation, InputGuard
from spdf.shared.paths import clean_user_path, is_within, resolve, strip_extended, to_extended

__all__ = [
    "ExportResult",
    "ExtractOptions",
    "FailureReason",
    "FileFailure",
    "FileResult",
    "GuardViolation",
    "InputGuard",
    "Match",
    "MatchMode",
    "PageText",
    "PdfFile",
    "RunReport",
    "TextSource",
    "Verbosity",
    "clean_user_path",
    "is_within",
    "resolve",
    "source_sort_key",
    "strip_extended",
    "to_extended",
]
