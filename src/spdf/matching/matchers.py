"""Tester filter: decides whether a page contains the target (research R8)."""

from __future__ import annotations

from typing import Protocol

from spdf.matching.normalize import normalize, normalize_with_map
from spdf.shared import Match, MatchMode, PageText

SNIPPET_MAX = 120


class Matcher(Protocol):
    def match_page(self, page: PageText) -> Match | None: ...


def _snippet(text: str) -> str:
    """Match.snippet: whitespace collapsed, at most SNIPPET_MAX characters."""
    return " ".join(text.split())[:SNIPPET_MAX]


class NormalizedMatcher:
    """Default mode: ignores case, accents, repeated spaces and line breaks."""

    def __init__(self, target: str) -> None:
        self._needle = normalize(target)
        if not self._needle:
            raise ValueError("O termo não pode ser vazio")

    def match_page(self, page: PageText) -> Match | None:
        haystack, index = normalize_with_map(page.text)
        pos = haystack.find(self._needle)
        if pos < 0:
            return None
        start = index[pos]
        end = index[pos + len(self._needle) - 1] + 1
        return Match(page_number=page.page_number, snippet=_snippet(page.text[start:end]))


def build_matcher(mode: MatchMode, target: str) -> Matcher:
    """Matcher for ``mode`` (ExtractOptions.mode)."""
    if mode is MatchMode.NORMALIZED:
        return NormalizedMatcher(target)
    raise NotImplementedError(f"modo de busca não suportado: {mode}")
