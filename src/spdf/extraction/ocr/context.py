"""Per-file OCR context: decides which pages need OCR and collects counters (research R5)."""

from __future__ import annotations

from dataclasses import dataclass

import pypdfium2 as pdfium

from spdf.extraction.ocr.render import image_coverage, render_page
from spdf.shared import OcrEngine, OcrPageFailure, PageText, PdfFile, TextSource

FORCE_COVERAGE = 0.80


@dataclass(frozen=True, slots=True)
class OcrSettings:
    """OCR options sent to worker processes (picklable)."""

    engine_name: str
    min_chars: int = 50
    dpi: int = 300
    force: bool = False
    use_cache: bool = True
    cache_dir: str | None = None


class OcrContext:
    """OCR state for one PDF file: counters, failures and (optionally) the text cache."""

    def __init__(self, pdf_file: PdfFile, engine: OcrEngine, settings: OcrSettings,
                 cache=None) -> None:
        self.pdf_file = pdf_file
        self.engine = engine
        self.settings = settings
        self.cache = cache
        self.pages_ocr = 0
        self.pages_cached = 0
        self.failures: list[OcrPageFailure] = []

    def needs_ocr(self, page: pdfium.PdfPage, layer_text: str) -> bool:
        if len(layer_text.strip()) < self.settings.min_chars:
            return True
        return self.settings.force and image_coverage(page) >= FORCE_COVERAGE

    def page_texts(self, page: pdfium.PdfPage, page_number: int, layer_text: str) -> list[PageText]:
        """The layer text, plus the OCR text when the page needs it."""
        texts = [PageText(page_number, layer_text, TextSource.LAYER)]
        if not self.needs_ocr(page, layer_text):
            return texts
        self.pages_ocr += 1
        text = self._cached(page_number)
        if text is None:
            try:
                image = render_page(page, self.settings.dpi, self.engine.max_dimension)
                text = self.engine.recognize(image)
            except Exception as exc:  # noqa: BLE001 - a page failure never stops the file
                self.failures.append(OcrPageFailure(self.pdf_file.relative_path, page_number,
                                                    f"{type(exc).__name__}: {exc}"[:200]))
                return texts
            self._store(page_number, text)
        else:
            self.pages_cached += 1
        texts.append(PageText(page_number, text, TextSource.OCR))
        return texts

    # Cache hooks (feature 002, US2). The cache is an optimization: if it fails, OCR results
    # are still used and the cache is skipped for the rest of this file (never fails the file).
    def _cached(self, page_number: int) -> str | None:
        if self.cache is None or not self.settings.use_cache:
            return None
        try:
            return self.cache.get(self.pdf_file, page_number, self.settings.engine_name,
                                  self.settings.dpi)
        except Exception:  # noqa: BLE001
            self.cache = None
            return None

    def _store(self, page_number: int, text: str) -> None:
        if self.cache is None:
            return
        try:
            self.cache.put(self.pdf_file, page_number, self.settings.engine_name,
                           self.settings.dpi, text)
        except Exception:  # noqa: BLE001
            self.cache = None

    def finish(self) -> None:
        if self.cache is not None:
            try:
                self.cache.flush_touches()
            except Exception:  # noqa: BLE001
                pass
