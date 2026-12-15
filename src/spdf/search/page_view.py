"""One page of a PDF as the window shows it: the image and the target highlighted
(specs/013-gui, research R8 and R9; data-model PageViewResult).

Extraction + matching for a single page, without running a pipeline. The PDF is opened
read-only and nothing is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spdf.extraction import PageUnreadable, render_view
from spdf.matching import locate
from spdf.shared import MatchMode


@dataclass(frozen=True, slots=True)
class Highlight:
    """The rule of the search that found the page. ``threshold``: None without fuzzy search."""

    term: str
    mode: MatchMode
    threshold: int | None = None


@dataclass(frozen=True, slots=True)
class PageView:
    width: int
    height: int
    rgb: bytes
    page_count: int
    highlights: tuple[tuple[float, float, float, float], ...]
    highlight_status: str  # found | none | ocr


def page_view(path: Path, page: int, width_px: int,
              highlight: Highlight | None = None) -> PageView:
    """Draw ``page`` (1-based) with the target highlighted when its text is in the page.

    ``highlight_status`` is ``ocr`` for a page with no text of its own: what was read from the
    image has no positions. Raises FileNotFoundError and PageUnreadable.
    """
    blank = False

    def find(text: str) -> list[tuple[int, int]]:
        nonlocal blank
        blank = not text.strip()
        assert highlight is not None
        try:
            return locate(highlight.mode, highlight.term, highlight.threshold, text)
        except ValueError:  # an unusable target highlights nothing (R9: never an error)
            return []

    image = render_view(path, page, width_px, find if highlight is not None else None)
    status = "found" if image.boxes else "ocr" if blank else "none"
    return PageView(image.width, image.height, image.rgb, image.page_count, image.boxes, status)


__all__ = ["Highlight", "PageUnreadable", "PageView", "page_view"]
