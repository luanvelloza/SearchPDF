"""Transformer filter: text of each page, read with pypdfium2 (research R2-R4)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping

import pypdfium2 as pdfium

from spdf.extraction.ocr.context import OcrContext, OcrSettings, needs_ocr
from spdf.shared import FailureReason, FileFailure, PageText, PdfFile, TextSource, to_extended


def iter_page_texts(pdf_file: PdfFile, ocr: OcrContext | None = None) -> Iterator[PageText]:
    """Every PageText of every page, in order (one or two per page; see iter_page_groups)."""
    for group in iter_page_groups(pdf_file, ocr):
        yield from group


def iter_page_groups(pdf_file: PdfFile, ocr: OcrContext | None = None,
                     on_total: Callable[[int], None] | None = None,
                     ) -> Iterator[list[PageText]]:
    """Yield the text layer of every page (1-based); the file is opened read-only.

    With an OCR context, pages that need OCR are followed by a second PageText with
    ``source=TextSource.OCR`` and the same page number. ``on_total`` is called once with the
    number of pages, when the PDF is open (the progress by page, 012 research R7).
    """
    with open(to_extended(pdf_file.path), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            if on_total is not None:
                on_total(len(doc))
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


def iter_listed_pages(pdf_file: PdfFile, pages: Iterable[int], ocr: OcrContext | None = None,
                      forced: Mapping[int, OcrContext] | None = None,
                      ocr_auto: bool = True) -> Iterator[int | list[PageText]]:
    """Only the pages asked for by a find list (010 research R7); the file is opened read-only.

    Yields the number of pages of the PDF first, then one group of PageText per page asked for
    that exists, in page order (pages beyond the end are skipped: the caller compares with the
    total). Pages in ``forced`` always get OCR text, from their own context (the engine named
    by the list for that page); the others follow the rule of ``ocr`` when ``ocr_auto``, and
    get no OCR otherwise.
    """
    forced = forced or {}
    contexts = list({id(c): c for c in [ocr, *forced.values()] if c is not None}.values())
    with open(to_extended(pdf_file.path), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            total = len(doc)
            yield total
            for number in sorted({p for p in pages if 1 <= p <= total}):
                page = doc[number - 1]
                try:
                    textpage = page.get_textpage()
                    try:
                        text = textpage.get_text_bounded()
                    finally:
                        textpage.close()
                    context = forced.get(number)
                    if context is not None:
                        texts = context.page_texts(page, number, text, always=True)
                    elif ocr is not None and ocr_auto:
                        texts = ocr.page_texts(page, number, text)
                    else:
                        texts = [PageText(number, text, TextSource.LAYER)]
                finally:
                    page.close()
                yield texts
        finally:
            doc.close()
            for context in contexts:
                context.finish()


def survey_pages(pdf_file: PdfFile, settings: OcrSettings) -> tuple[int, list[int]]:
    """(pages of the PDF, pages that need OCR) by the rule of the OCR context, without OCR
    and without an engine (011 research R2); the file is opened read-only."""
    needing: list[int] = []
    with open(to_extended(pdf_file.path), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            total = len(doc)
            for index in range(total):
                page = doc[index]
                try:
                    textpage = page.get_textpage()
                    try:
                        text = textpage.get_text_bounded()
                    finally:
                        textpage.close()
                    if needs_ocr(page, text, settings):
                        needing.append(index + 1)
                finally:
                    page.close()
        finally:
            doc.close()
    return total, needing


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
