"""Transformer filter: text of each page, read with pypdfium2 (research R2-R4)."""

from __future__ import annotations

from collections.abc import Iterator

import pypdfium2 as pdfium

from spdf.shared import FailureReason, FileFailure, PageText, PdfFile, TextSource, to_extended


def iter_page_texts(pdf_file: PdfFile) -> Iterator[PageText]:
    """Yield the text layer of every page (1-based). The file is opened read-only."""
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
                finally:
                    page.close()
                yield PageText(page_number=index + 1, text=text, source=TextSource.LAYER)
        finally:
            doc.close()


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
