"""Transformer filter of the pipeline: PDF -> page texts (text layer and, optionally, OCR)."""

from spdf.extraction.ocr import (
    OcrCache,
    default_cache_dir,
    delete_legacy_text,
    discover_engines,
    engine_statuses,
    installed_engine_names,
    load_engine,
)
from spdf.extraction.ocr.context import OcrContext, OcrSettings, needs_ocr
from spdf.extraction.ocr.orientation import MODES as ROTATE_MODES
from spdf.extraction.ocr.orientation import OrientationChooser
from spdf.extraction.page_view import PageUnreadable, ViewImage, render_view
from spdf.extraction.pdf_text import (
    classify_failure,
    iter_listed_pages,
    iter_page_groups,
    iter_page_texts,
    survey_pages,
)

__all__ = [
    "ROTATE_MODES",
    "OcrCache",
    "OcrContext",
    "OrientationChooser",
    "default_cache_dir",
    "delete_legacy_text",
    "OcrSettings",
    "PageUnreadable",
    "ViewImage",
    "classify_failure",
    "discover_engines",
    "engine_statuses",
    "installed_engine_names",
    "iter_listed_pages",
    "iter_page_groups",
    "iter_page_texts",
    "load_engine",
    "needs_ocr",
    "render_view",
    "survey_pages",
]
