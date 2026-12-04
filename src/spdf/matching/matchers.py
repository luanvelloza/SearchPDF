"""Tester filter: decides whether a page contains the target (research R8)."""

from __future__ import annotations

import re
from typing import Protocol

from spdf.matching.normalize import NormalizedText, normalize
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
        return self.match_normalized(page.page_number, NormalizedText.of(page.text))

    def match_normalized(self, page_number: int, page: NormalizedText) -> Match | None:
        """Same as match_page, for a page already normalized (shared with the fuzzy search)."""
        pos = page.norm.find(self._needle)
        if pos < 0:
            return None
        start = page.index[pos]
        end = page.index[pos + len(self._needle) - 1] + 1
        return Match(page_number=page_number, snippet=_snippet(page.text[start:end]))


class ExactMatcher:
    """--exact: literal substring of the original text."""

    def __init__(self, target: str) -> None:
        if not target:
            raise ValueError("O termo não pode ser vazio")
        self._target = target

    def match_page(self, page: PageText) -> Match | None:
        pos = page.text.find(self._target)
        if pos < 0:
            return None
        return Match(page.page_number, _snippet(page.text[pos: pos + len(self._target)]))


class RegexMatcher:
    """--regex: regular expression over the original text (no implicit flags)."""

    def __init__(self, pattern: str) -> None:
        try:
            self._regex = re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"Expressão regular inválida: {exc}") from exc

    def match_page(self, page: PageText) -> Match | None:
        for found in self._regex.finditer(page.text):
            if found.group(0):  # ignore empty matches (e.g. "x*")
                return Match(page.page_number, _snippet(found.group(0)))
        return None


def build_matcher(mode: MatchMode, target: str) -> Matcher:
    """Matcher for ``mode`` (ExtractOptions.mode). Raises ValueError for invalid targets."""
    if mode is MatchMode.NORMALIZED:
        return NormalizedMatcher(target)
    if mode is MatchMode.EXACT:
        return ExactMatcher(target)
    if mode is MatchMode.REGEX:
        return RegexMatcher(target)
    raise ValueError(f"modo de busca não suportado: {mode}")
