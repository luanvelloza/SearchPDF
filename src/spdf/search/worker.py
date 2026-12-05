"""Work done for one PDF inside a worker process: extraction (+ OCR) -> matching."""

from __future__ import annotations

import dataclasses
import signal
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from spdf.extraction import (
    OcrCache,
    OcrContext,
    OcrSettings,
    OrientationChooser,
    classify_failure,
    iter_listed_pages,
    iter_page_groups,
    load_engine,
)
from spdf.matching import FuzzyMatcher, Matcher, build_fuzzy_matcher, build_matcher
from spdf.matching.normalize import NormalizedText
from spdf.shared import (
    FileResult,
    ListedFile,
    ListedPage,
    Match,
    MatchMode,
    OcrEngine,
    PageText,
    PdfFile,
    UnconfirmedPage,
    UnconfirmedReason,
)


def init_worker() -> None:
    """Workers ignore Ctrl+C; the main process coordinates the interruption."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


@lru_cache(maxsize=4)
def _matcher(mode: MatchMode, target: str) -> Matcher:
    return build_matcher(mode, target)


@lru_cache(maxsize=16)  # extract --from-csv may use a few thresholds per run (010 R8)
def _fuzzy(target: str, threshold: int) -> FuzzyMatcher:
    return build_fuzzy_matcher(target, threshold)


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


def _match_page(matcher: Matcher, texts: list[PageText],
                fuzzy: FuzzyMatcher | None = None) -> Match | None:
    """Exact before approximate (003 FR-006): exact in the layer, exact in the OCR text,
    then the best approximate of the two. Matches from the OCR text are flagged via_ocr."""
    layer = texts[0]
    candidates = [(text, text is not layer) for text in texts
                  if text is not layer or layer.text.strip()]
    normalized: dict[int, NormalizedText] = {}
    for i, (text, via_ocr) in enumerate(candidates):
        if fuzzy is not None and hasattr(matcher, "match_normalized"):
            normalized[i] = NormalizedText.of(text.text)  # normalized once, shared (R3)
            match = matcher.match_normalized(text.page_number, normalized[i])
        else:
            match = matcher.match_page(text)
        if match is not None:
            return dataclasses.replace(match, via_ocr=True) if via_ocr else match
    if fuzzy is None:
        return None
    best: Match | None = None
    for i, (text, via_ocr) in enumerate(candidates):
        page = normalized.get(i) or NormalizedText.of(text.text)
        match = fuzzy.match(text.page_number, page)
        if match is not None and (best is None or match.similarity > best.similarity):
            best = dataclasses.replace(match, via_ocr=via_ocr)
    return best


def process_file(pdf_file: PdfFile, mode: MatchMode, target: str,
                 ocr: OcrSettings | None = None,
                 fuzzy_threshold: int | None = None, first_only: bool = False) -> FileResult:
    """Extract (and OCR, when enabled) and compare every page of one PDF.

    Never raises for a bad file: failures become FileFailure / OcrPageFailure.
    """
    matcher = _matcher(mode, target)
    fuzzy = _fuzzy(target, fuzzy_threshold) if fuzzy_threshold is not None else None
    context = None
    if ocr is not None:
        context = OcrContext(pdf_file, _engine(ocr.engine_name), ocr, cache=_cache(ocr),
                             chooser=_chooser(ocr))
    total = without_text = 0
    matches: list[Match] = []
    try:
        with closing(iter_page_groups(pdf_file, ocr=context)) as pages:
            for group in pages:  # one page at a time: layer text, then OCR text if any
                total += 1
                if not group[0].text.strip():
                    without_text += 1
                match = _match_page(matcher, group, fuzzy)
                if match is not None:
                    matches.append(match)
                    if first_only:  # find --files-only: stop here; the next page is never
                        break       # read nor OCR-ed (007 FR-018, research R3)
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


# -- extract --from-csv (specs/010-extract-from-csv, research R8 and R9) --------------------
@dataclass(frozen=True, slots=True)
class ListCheck:
    """How the listed pages are checked again (picklable, sent to the workers).

    ``fuzzy_all``: threshold of the fuzzy search turned on by option or configuration (every
    page), or None. ``fuzzy_listed``: base threshold for rows marked ``aproximado``, or None
    when the fuzzy search cannot run (--no-fuzzy, short term, mode other than tolerant).
    ``ocr_auto``: OCR turned on by option or configuration (pages that need it).
    ``ocr_off`` / ``fuzzy_off``: --no-ocr / --no-fuzzy typed (they win over the list).
    """

    fuzzy_all: int | None = None
    fuzzy_listed: int | None = None
    ocr_auto: bool = False
    ocr_off: bool = False
    fuzzy_off: bool = False

    def threshold(self, approximate: bool, min_similarity: int | None) -> int | None:
        """Threshold of the fuzzy search for one listed page (or whole PDF), or None."""
        if approximate and self.fuzzy_listed is not None:
            limits = [self.fuzzy_listed]
            if self.fuzzy_all is not None:
                limits.append(self.fuzzy_all)
            if min_similarity is not None:
                limits.append(min_similarity)
            return min(limits)
        return self.fuzzy_all


def _reason(page: ListedPage, texts: list[PageText], check: ListCheck) -> UnconfirmedReason:
    if page.via_ocr and check.ocr_off:
        return UnconfirmedReason.OCR_OFF
    if page.approximate and check.fuzzy_off:
        return UnconfirmedReason.FUZZY_OFF
    if len(texts) == 1 and not texts[0].text.strip():
        return UnconfirmedReason.NO_TEXT
    return UnconfirmedReason.NOT_FOUND


def _process_whole(listed: ListedFile, mode: MatchMode, target: str, ocr: OcrSettings | None,
                   check: ListCheck) -> FileResult:
    """A --files-only row: every page of the PDF, as extract does (research R9)."""
    use_ocr = ocr if ocr is not None and (check.ocr_auto or listed.whole_via_ocr) else None
    threshold = check.threshold(listed.whole_approximate, listed.whole_min_similarity)
    result = process_file(listed.file, mode, target, use_ocr, threshold)
    if result.failure is None and not result.matches and not result.ocr_failures:
        result = dataclasses.replace(result, unconfirmed=(
            UnconfirmedPage(0, listed.whole_lines, UnconfirmedReason.NOT_IN_FILE),))
    return result


def process_listed(listed: ListedFile, mode: MatchMode, target: str,
                   ocr: OcrSettings | None = None, check: ListCheck = ListCheck()) -> FileResult:
    """Check again only the pages a find list asks for, and keep those that still match.

    Never raises for a bad file. Pages beyond the end of the PDF go to ``out_of_range``;
    pages that no longer match go to ``unconfirmed`` (with the reason).
    """
    if listed.whole:
        return _process_whole(listed, mode, target, ocr, check)
    matcher = _matcher(mode, target)
    context = None
    if ocr is not None:
        context = OcrContext(listed.file, _engine(ocr.engine_name), ocr, cache=_cache(ocr),
                             chooser=_chooser(ocr))
    asked = {p.page_number: p for p in listed.pages}
    forced = frozenset(n for n, p in asked.items() if p.via_ocr) if not check.ocr_off else ()
    total = read = without_text = 0
    matches: list[Match] = []
    unconfirmed: list[UnconfirmedPage] = []
    try:
        reader = iter_listed_pages(listed.file, asked, context, forced, check.ocr_auto)
        with closing(reader) as items:
            total = next(items)
            for group in items:
                read += 1
                page = asked[group[0].page_number]
                if not group[0].text.strip():
                    without_text += 1
                threshold = check.threshold(page.approximate, page.min_similarity)
                fuzzy = _fuzzy(target, threshold) if threshold is not None else None
                match = _match_page(matcher, group, fuzzy)
                if match is not None:
                    matches.append(match)
                elif not (context and any(f.page_number == page.page_number
                                          for f in context.failures)):
                    unconfirmed.append(UnconfirmedPage(page.page_number, page.lines,
                                                       _reason(page, group, check)))
    except Exception as exc:  # noqa: BLE001 - every failure becomes a FileFailure
        return FileResult(file=listed.file, failure=classify_failure(exc, listed.file))
    out_of_range = tuple((p, total) for n, p in sorted(asked.items()) if n > total)
    return FileResult(
        file=listed.file,
        pages_total=read,
        pages_without_text=without_text,
        matches=tuple(matches),
        pages_ocr=context.pages_ocr if context else 0,
        pages_ocr_cached=context.pages_cached if context else 0,
        ocr_failures=tuple(context.failures) if context else (),
        unconfirmed=tuple(unconfirmed),
        out_of_range=out_of_range,
    )
