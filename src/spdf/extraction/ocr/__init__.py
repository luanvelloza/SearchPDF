"""OCR microkernel inside the extraction filter (ADR 0011): engine registry, rendering,
the per-file OCR context and the text cache."""

from spdf.extraction.ocr.cache import OcrCache, default_cache_dir
from spdf.extraction.ocr.registry import discover_engines, engine_statuses, load_engine

__all__ = ["OcrCache", "default_cache_dir", "discover_engines", "engine_statuses", "load_engine"]
