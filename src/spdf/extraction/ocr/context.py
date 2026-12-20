"""Per-file OCR context: which pages need OCR, which orientation to read them in, counters
(research R5 and R15)."""

from __future__ import annotations

from dataclasses import dataclass

import pypdfium2 as pdfium

from spdf.extraction.ocr.orientation import GOOD_SCORE, OrientationChooser, letters, score_text
from spdf.extraction.ocr.render import image_coverage, render_page
from spdf.shared import OcrEngine, OcrPageFailure, PageText, PdfFile, TextSource

FORCE_COVERAGE = 0.80


@dataclass(frozen=True, slots=True)
class OrientedText:
    """Result of reading one page in the best orientation found."""

    text: str
    rotation: int   # clockwise rotation applied to the image
    score: int      # known Portuguese words (see orientation.score_text)
    attempts: int   # OCR calls spent on this page


def recognize_oriented(page: pdfium.PdfPage, engine: OcrEngine, dpi: int,
                       chooser: OrientationChooser) -> OrientedText:
    """OCR in candidate orientations; stop at the first good one, else keep the best."""
    best: tuple[int, int, int, str] | None = None  # (score, letters, rotation, text)
    attempts = 0
    for rotation in chooser.candidates():
        text = engine.recognize(render_page(page, dpi, engine.max_dimension, rotation))
        attempts += 1
        candidate = (score_text(text), letters(text), rotation, text)
        if best is None or candidate[:2] > best[:2]:
            best = candidate
        if candidate[0] >= GOOD_SCORE:
            break
    assert best is not None
    if best[0] >= GOOD_SCORE:
        chooser.accept(best[2])
    return OrientedText(text=best[3], rotation=best[2], score=best[0], attempts=attempts)


@dataclass(frozen=True, slots=True)
class OcrSettings:
    """OCR options sent to worker processes (picklable)."""

    engine_name: str
    min_chars: int = 50
    dpi: int = 300
    force: bool = False
    use_cache: bool = True
    cache_dir: str | None = None
    rotate: str = "auto"
    keep_text: bool = True  # False: text already kept is used, nothing new is written (014)


def needs_ocr(page: pdfium.PdfPage, layer_text: str, settings: OcrSettings) -> bool:
    """Whether a page goes through OCR: little text in the layer or, with ``force``, a page
    mostly covered by an image. One rule for OcrContext and the fill survey (011 research R2)."""
    if len(layer_text.strip()) < settings.min_chars:
        return True
    return settings.force and image_coverage(page) >= FORCE_COVERAGE


class OcrContext:
    """OCR state for one PDF file: counters, failures and (optionally) the text cache.

    ``chooser`` carries the orientation learning across files of the same process.
    """

    def __init__(self, pdf_file: PdfFile, engine: OcrEngine, settings: OcrSettings,
                 cache=None, chooser: OrientationChooser | None = None) -> None:
        self.pdf_file = pdf_file
        self.engine = engine
        self.settings = settings
        self.cache = cache
        self.chooser = chooser or OrientationChooser(settings.rotate)
        self.pages_ocr = 0
        self.pages_cached = 0
        self.attempts = 0
        self.failures: list[OcrPageFailure] = []

    def needs_ocr(self, page: pdfium.PdfPage, layer_text: str) -> bool:
        return needs_ocr(page, layer_text, self.settings)

    def page_texts(self, page: pdfium.PdfPage, page_number: int, layer_text: str,
                   always: bool = False) -> list[PageText]:
        """The layer text, plus the OCR text when the page needs it (or ``always``: a page a
        find list says was read by OCR, 010 research R7)."""
        texts = [PageText(page_number, layer_text, TextSource.LAYER)]
        if not always and not self.needs_ocr(page, layer_text):
            return texts
        self.pages_ocr += 1
        text = self._cached(page_number)
        if text is None:
            try:
                text = self._recognize(page)
            except Exception as exc:  # noqa: BLE001 - a page failure never stops the file
                self.failures.append(OcrPageFailure(self.pdf_file.relative_path, page_number,
                                                    f"{type(exc).__name__}: {exc}"[:200]))
                return texts
            self._store(page_number, text)
        else:
            self.pages_cached += 1
        texts.append(PageText(page_number, text, TextSource.OCR))
        return texts

    def _recognize(self, page: pdfium.PdfPage) -> str:
        result = recognize_oriented(page, self.engine, self.settings.dpi, self.chooser)
        self.attempts += result.attempts
        return result.text

    # Cache hooks (feature 002, US2). The cache is an optimization: if it fails, OCR results
    # are still used and the cache is skipped for the rest of this file (never fails the file).
    def _cached(self, page_number: int) -> str | None:
        if self.cache is None or not self.settings.use_cache:
            return None
        try:
            return self.cache.get(self.pdf_file, page_number, self.settings.engine_name,
                                  self.settings.dpi, self.settings.rotate)
        except Exception:  # noqa: BLE001
            self.cache = None
            return None

    def _store(self, page_number: int, text: str) -> None:
        if self.cache is None or not self.settings.keep_text:
            return
        try:
            self.cache.put(self.pdf_file, page_number, self.settings.engine_name,
                           self.settings.dpi, text, self.settings.rotate)
        except Exception:  # noqa: BLE001
            self.cache = None

    def finish(self) -> None:
        if self.cache is not None:
            try:
                self.cache.flush_touches()
            except Exception:  # noqa: BLE001
                pass
