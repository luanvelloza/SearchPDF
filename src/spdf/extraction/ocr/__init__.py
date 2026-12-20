"""OCR microkernel inside the extraction filter (ADR 0011): engine registry, rendering,
the per-file OCR context and the text cache."""

from spdf.extraction.ocr.cache import OcrCache, default_cache_dir
from spdf.extraction.ocr.legacy import delete_legacy_text
from spdf.extraction.ocr.registry import (
    discover_engines,
    engine_statuses,
    installed_engine_names,
    load_engine,
)

__all__ = [
    "OcrCache",
    "default_cache_dir",
    "delete_legacy_text",
    "discover_engines",
    "engine_statuses",
    "installed_engine_names",
    "load_engine",
]
