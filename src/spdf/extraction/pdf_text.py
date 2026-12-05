"""Transformer filter: text of each page, read with pypdfium2 (research R2-R4)."""

from __future__ import annotations

from collections.abc import Iterator

import pypdfium2 as pdfium

from spdf.extraction.ocr.context import OcrContext
from spdf.shared import FailureReason, FileFailure, PageText, PdfFile, TextSource, to_extended


def iter_page_texts(pdf_file: PdfFile, ocr: OcrContext | None = None) -> Iterator[PageText]:
    """Every PageText of every page, in order (one or two per page; see iter_page_groups)."""
    for group in iter_page_groups(pdf_file, ocr):
        yield from group


def iter_page_groups(pdf_file: PdfFile, ocr: OcrContext | None = None) -> Iterator[list[PageText]]:
    """Yield the text layer of every page (1-based); the file is opened read-only.

    With an OCR context, pages that need OCR are followed by a second PageText with
    ``source=TextSource.OCR`` and the same page number.
    """
    with open(to_extended(pdf_file.path), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            for index in range(len(doc)):
                page = doc[index]
                try:
                    textpage = page.get_textpage()
                    try:
                        text = textpage.get_text_bounded()
                    finally:
                        textpage.close()
                    if ocr is None:
                        texts = [PageText(index + 1, text, TextSource.LAYER)]
                    else:
                        texts = ocr.page_texts(page, index + 1, text)
                finally:
                    page.close()
                yield texts  # one list per page: a reader can stop right after it (007 R3)
        finally:
            doc.close()
            if ocr is not None:
                ocr.finish()


def classify_failure(exc: BaseException, pdf_file: PdfFile) -> FileFailure:
    """Turn an exception into a readable FileFailure (research R4)."""
    rel = pdf_file.relative_path
    if isinstance(exc, pdfium.PdfiumError):
        message = str(exc)
        if "password" in message.casefold():
            return FileFailure(rel, FailureReason.PASSWORD, message)
        return FileFailure(rel, FailureReason.CORRUPT, message)
    if isinstance(exc, OSError):
        code = getattr(exc, "winerror", None) or exc.errno
        detail = f"[{code}] {exc.strerror or exc}"
        if pdf_file.cloud_only:
            return FileFailure(rel, FailureReason.CLOUD_DOWNLOAD, detail)
        return FileFailure(rel, FailureReason.READ_ERROR, detail)
    return FileFailure(rel, FailureReason.UNEXPECTED, f"{type(exc).__name__}: {exc}")
