"""Work done for one PDF inside a worker process: extraction (+ OCR) -> matching."""

from __future__ import annotations

import dataclasses
import signal
from functools import lru_cache
from pathlib import Path

from spdf.extraction import (
    OcrCache,
    OcrContext,
    OcrSettings,
    OrientationChooser,
    classify_failure,
    iter_page_texts,
    load_engine,
)
from spdf.matching import Matcher, build_matcher
from spdf.shared import FileResult, Match, MatchMode, OcrEngine, PageText, PdfFile, TextSource


def init_worker() -> None:
    """Workers ignore Ctrl+C; the main process coordinates the interruption."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


@lru_cache(maxsize=4)
def _matcher(mode: MatchMode, target: str) -> Matcher:
    return build_matcher(mode, target)


@lru_cache(maxsize=2)
def _engine(name: str) -> OcrEngine:
    """One engine instance per process (models load once)."""
    return load_engine(name)


_caches: dict[str, OcrCache] = {}
_choosers: dict[str, OrientationChooser] = {}


def _chooser(settings: OcrSettings) -> OrientationChooser:
    """One orientation chooser per process, so learning spans the files of a run."""
    if settings.rotate not in _choosers:
        _choosers[settings.rotate] = OrientationChooser(settings.rotate)
    return _choosers[settings.rotate]


def _cache(settings: OcrSettings) -> OcrCache | None:
    """The OCR text cache of this process (one connection per process), or None."""
    if settings.cache_dir is None:
        return None
    if settings.cache_dir not in _caches:
        _caches[settings.cache_dir] = OcrCache(Path(settings.cache_dir))
    return _caches[settings.cache_dir]


def _match_page(matcher: Matcher, texts: list[PageText]) -> Match | None:
    """Layer text first; then OCR text, flagged via_ocr."""
    layer, ocr_texts = texts[0], texts[1:]
    if layer.text.strip():
        match = matcher.match_page(layer)
        if match is not None:
            return match
    for text in ocr_texts:
        match = matcher.match_page(text)
        if match is not None:
            return dataclasses.replace(match, via_ocr=True)
    return None


def process_file(pdf_file: PdfFile, mode: MatchMode, target: str,
                 ocr: OcrSettings | None = None) -> FileResult:
    """Extract (and OCR, when enabled) and compare every page of one PDF.

    Never raises for a bad file: failures become FileFailure / OcrPageFailure.
    """
    matcher = _matcher(mode, target)
    context = None
    if ocr is not None:
        context = OcrContext(pdf_file, _engine(ocr.engine_name), ocr, cache=_cache(ocr),
                             chooser=_chooser(ocr))
    total = without_text = 0
    matches: list[Match] = []
    group: list[PageText] = []

    def flush() -> None:
        nonlocal total, without_text
        if not group:
            return
        total += 1
        if not group[0].text.strip():
            without_text += 1
        match = _match_page(matcher, group)
        if match is not None:
            matches.append(match)
        group.clear()

    try:
        for text in iter_page_texts(pdf_file, ocr=context):
            if text.source is TextSource.LAYER:
                flush()
            group.append(text)
        flush()
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FileResult(file=pdf_file, failure=classify_failure(exc, pdf_file))
    return FileResult(
        file=pdf_file,
        pages_total=total,
        pages_without_text=without_text,
        matches=tuple(matches),
        pages_ocr=context.pages_ocr if context else 0,
        pages_ocr_cached=context.pages_cached if context else 0,
        ocr_failures=tuple(context.failures) if context else (),
    )
