"""Where the target is in the text of a page (specs/013-gui, research R9).

The same rule that found the page: exact before approximate (003 FR-006), and approximate only
with the tolerant comparison and a threshold.
"""

from __future__ import annotations

from spdf.matching.fuzzy import build_fuzzy_matcher, fuzzy_applicable
from spdf.matching.matchers import Span, build_matcher
from spdf.matching.normalize import NormalizedText
from spdf.shared import MatchMode


def locate(mode: MatchMode, target: str, threshold: int | None, text: str) -> list[Span]:
    """The stretches ``(start, end)`` of ``text`` that match, in order; empty if none does.
    Raises ValueError for an unusable target, as build_matcher."""
    spans = list(build_matcher(mode, target).spans(text))
    if spans or threshold is None or mode is not MatchMode.NORMALIZED \
            or not fuzzy_applicable(target):
        return spans
    fuzzy = build_fuzzy_matcher(target, threshold)
    return sorted((start, end) for _, start, end in fuzzy.spans(NormalizedText.of(text)))
