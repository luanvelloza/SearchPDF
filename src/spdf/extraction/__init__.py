"""Transformer filter of the pipeline: PDF -> page texts."""

from spdf.extraction.pdf_text import classify_failure, iter_page_texts

__all__ = ["classify_failure", "iter_page_texts"]
