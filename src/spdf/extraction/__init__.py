"""Transformer filter of the pipeline: PDF -> page texts (text layer and, optionally, OCR)."""

from spdf.extraction.ocr import discover_engines, engine_statuses, load_engine
from spdf.extraction.ocr.context import OcrContext, OcrSettings
from spdf.extraction.pdf_text import classify_failure, iter_page_texts

__all__ = [
    "OcrContext",
    "OcrSettings",
    "classify_failure",
    "discover_engines",
    "engine_statuses",
    "iter_page_texts",
    "load_engine",
]
