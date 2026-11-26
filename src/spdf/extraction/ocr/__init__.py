"""OCR microkernel inside the extraction filter (ADR 0011): engine registry, rendering,
the per-file OCR context and the text cache."""

from spdf.extraction.ocr.registry import discover_engines, engine_statuses, load_engine

__all__ = ["discover_engines", "engine_statuses", "load_engine"]
