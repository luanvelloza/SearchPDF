"""Fuzzy matcher (specs/003-fuzzy-search research R2/R4, ADR 0007).

1. Compact forms: normalized words (connectors removed, see CONNECTORS) joined without
   spaces, so "Ma ria" and "MariaJose" compare equal to "maria jose".
2. Candidate: the most similar stretch of the page (rapidfuzz partial alignment).
3. The stretch is extended to whole page words and scored again (so "jose" is never
   accepted inside "josefa").
4. Every word of the term must stay close to its counterpart: 0 differences for words with
   a digit, 1 up to 5 letters, 2 above (an adjacent swap counts 1).
5. A rejected candidate is masked and the search runs again, up to MAX_ATTEMPTS per page.

rapidfuzz is imported only when a FuzzyMatcher is built, so runs without --fuzzy never
load it (SC-004).
"""

from __future__ import annotations

import math
from collections.abc import Iterator

from spdf.matching.normalize import NormalizedText, normalize, normalized_words
from spdf.shared import Match, MatchKind

CONNECTORS = frozenset({"de", "da", "do", "das", "dos", "e"})  # optional (FR-003b)
MIN_LETTERS = 3
MAX_ATTEMPTS = 5
SNIPPET_MAX = 120
_MASK = "\x00"


def _tolerance(word: str) -> int:
    """Differences allowed in one word of the term (FR-003a, FR-004)."""
    if any(ch.isdigit() for ch in word):
        return 0
    return 1 if len(word) <= 5 else 2


def _strip(word: str) -> tuple[int, int]:
    """Offsets that remove leading/trailing punctuation (keeps "789-09" inside a CPF)."""
    start, end = 0, len(word)
    while start < end and not word[start].isalnum():
        start += 1
    while end > start and not word[end - 1].isalnum():
        end -= 1
    return start, end


def _tokens(norm: str) -> list[tuple[int, int, str]]:
    """Words of a normalized text without edge punctuation and without connectors."""
    out = []
    for start, end, word in normalized_words(norm):
        a, b = _strip(word)
        token = word[a:b]
        if token and token not in CONNECTORS:
            out.append((start + a, start + b, token))
    return out


class FuzzyMatcher:
    """Finds the target with OCR-like errors; returns APPROXIMATE matches only."""

    def __init__(self, target: str, threshold: int) -> None:
        from rapidfuzz import fuzz
        from rapidfuzz.distance import OSA, Levenshtein

        self._ratio = fuzz.ratio
        self._align = fuzz.partial_ratio_alignment
        self._opcodes = Levenshtein.opcodes
        self._osa = OSA.distance
        self.threshold = threshold
        words = [token for _, _, token in _tokens(normalize(target))]
        self._compact = "".join(words)
        self._bounds: list[tuple[int, int, str]] = []
        pos = 0
        for word in words:
            self._bounds.append((pos, pos + len(word), word))
            pos += len(word)

    def match(self, page_number: int, page: NormalizedText) -> Match | None:
        for score, start, end in self.spans(page):
            snippet = " ".join(page.text[start:end].split())[:SNIPPET_MAX]
            return Match(page_number, snippet, kind=MatchKind.APPROXIMATE,
                         similarity=math.floor(score))
        return None

    def spans(self, page: NormalizedText) -> Iterator[tuple[float, int, int]]:
        """``(score, start, end)`` in the original text, the most similar stretch first; each
        one, accepted or rejected, uses one of the MAX_ATTEMPTS."""
        tokens = _tokens(page.norm)
        if not self._compact or not tokens:
            return
        chars: list[str] = []
        owner: list[int] = []
        starts: list[int] = []
        for k, (_, _, token) in enumerate(tokens):
            starts.append(len(chars))
            chars.extend(token)
            owner.extend([k] * len(token))
        for _ in range(MAX_ATTEMPTS):
            found = self._align(self._compact, "".join(chars), score_cutoff=self.threshold)
            if found is None or found.dest_end <= found.dest_start:
                return
            k0 = owner[found.dest_start]
            k1 = owner[found.dest_end - 1]
            best = self._best_window(tokens, k0, k1)
            if best is not None:
                score, a, b = best
                yield score, page.index[tokens[a][0]], page.index[tokens[b][1] - 1] + 1
            for i in range(starts[k0], starts[k1] + len(tokens[k1][2])):  # mask and retry (R4)
                chars[i] = _MASK

    def _best_window(self, tokens, k0: int, k1: int) -> tuple[float, int, int] | None:
        """Best whole-word window around the alignment that passes every rule.

        The alignment has the length of the term, so a missing letter makes it spill one
        character into a neighbouring word; the windows without that edge word are tried too.
        """
        best = None
        for a, b in {(k0, k1), (k0 + 1, k1), (k0, k1 - 1), (k0 + 1, k1 - 1)}:
            if a > b:
                continue
            window = "".join(tokens[k][2] for k in range(a, b + 1))
            if _MASK in window:
                continue
            score = self._ratio(self._compact, window)
            if score >= self.threshold and (best is None or score > best[0]) \
                    and self._words_ok(window):
                best = (score, a, b)
        return best

    def _words_ok(self, window: str) -> bool:
        """Every word of the term within its tolerance (alignment from Levenshtein opcodes)."""
        where = [0] * (len(self._compact) + 1)
        for op in self._opcodes(self._compact, window):
            for i in range(op.src_start, op.src_end + 1):
                if op.tag in ("equal", "replace"):
                    where[i] = op.dest_start + (i - op.src_start)
                elif op.tag == "delete":
                    where[i] = op.dest_start
                else:  # insert: the source position maps to the end of the inserted text
                    where[i] = op.dest_end
        for a, b, word in self._bounds:
            if self._osa(word, window[where[a]:where[b]]) > _tolerance(word):
                return False
        return True


def _letters(target: str) -> int:
    return sum(ch.isalpha() for _, _, token in _tokens(normalize(target)) for ch in token)


def fuzzy_applicable(target: str) -> bool:
    """False for terms with fewer than MIN_LETTERS letters (FR-007): only exact search."""
    return _letters(target) >= MIN_LETTERS


def fuzzy_skip_reason(target: str) -> str | None:
    """Why the fuzzy search does not apply: "short_term" for short terms with letters
    (shown to the user); None when it applies or when the term has no letters at all
    (CPF, IDs: numbers are always exact, so no notice)."""
    letters = _letters(target)
    if letters >= MIN_LETTERS or letters == 0:
        return None
    return "short_term"


def build_fuzzy_matcher(target: str, threshold: int) -> FuzzyMatcher:
    """A FuzzyMatcher for ``target`` with the similarity threshold in effect (0-100)."""
    return FuzzyMatcher(target, threshold)


__all__ = [
    "CONNECTORS",
    "MAX_ATTEMPTS",
    "MIN_LETTERS",
    "FuzzyMatcher",
    "build_fuzzy_matcher",
    "fuzzy_applicable",
    "fuzzy_skip_reason",
]
