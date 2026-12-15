"""Tester filter: decides whether a page contains the target (research R8)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Protocol

from spdf.matching.normalize import NormalizedText, normalize
from spdf.shared import Match, MatchMode, PageText

SNIPPET_MAX = 120


Span = tuple[int, int]  # (start, end) in the original text


class Matcher(Protocol):
    def match_page(self, page: PageText) -> Match | None: ...

    def spans(self, text: str) -> Iterator[Span]: ...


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
        for start, end in self.normalized_spans(page):
            return Match(page_number=page_number, snippet=_snippet(page.text[start:end]))
        return None

    def spans(self, text: str) -> Iterator[Span]:
        return self.normalized_spans(NormalizedText.of(text))

    def normalized_spans(self, page: NormalizedText) -> Iterator[Span]:
        pos = page.norm.find(self._needle)
        while pos >= 0:
            end = pos + len(self._needle)
            yield page.index[pos], page.index[end - 1] + 1
            pos = page.norm.find(self._needle, end)


class ExactMatcher:
    """--exact: literal substring of the original text."""

    def __init__(self, target: str) -> None:
        if not target:
            raise ValueError("O termo não pode ser vazio")
        self._target = target

    def match_page(self, page: PageText) -> Match | None:
        for start, end in self.spans(page.text):
            return Match(page.page_number, _snippet(page.text[start:end]))
        return None

    def spans(self, text: str) -> Iterator[Span]:
        pos = text.find(self._target)
        while pos >= 0:
            end = pos + len(self._target)
            yield pos, end
            pos = text.find(self._target, end)


class RegexMatcher:
    """--regex: regular expression over the original text (no implicit flags)."""

    def __init__(self, pattern: str) -> None:
        try:
            self._regex = re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"Expressão regular inválida: {exc}") from exc

    def match_page(self, page: PageText) -> Match | None:
        for start, end in self.spans(page.text):
            return Match(page.page_number, _snippet(page.text[start:end]))
        return None

    def spans(self, text: str) -> Iterator[Span]:
        for found in self._regex.finditer(text):
            if found.group(0):  # ignore empty matches (e.g. "x*")
                yield found.span()


def build_matcher(mode: MatchMode, target: str) -> Matcher:
    """Matcher for ``mode`` (ExtractOptions.mode). Raises ValueError for invalid targets."""
    if mode is MatchMode.NORMALIZED:
        return NormalizedMatcher(target)
    if mode is MatchMode.EXACT:
        return ExactMatcher(target)
    if mode is MatchMode.REGEX:
        return RegexMatcher(target)
    raise ValueError(f"modo de busca não suportado: {mode}")
