"""Tolerant normalization with an index map back to the original text (research R8)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_WORD = re.compile(r"\S+")


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normalize ``text`` and map each normalized character to its original index.

    NFKD, combining marks (accents) removed, ``casefold`` and any run of whitespace
    (including line breaks and non-breaking spaces) collapsed into a single space.
    """
    out: list[str] = []
    index: list[int] = []
    for i, ch in enumerate(text):
        if ch.isspace():
            if out and out[-1] != " ":
                out.append(" ")
                index.append(i)
            continue
        for decomposed in unicodedata.normalize("NFKD", ch):
            if unicodedata.combining(decomposed):
                continue
            for folded in decomposed.casefold():
                if folded.isspace():
                    if out and out[-1] != " ":
                        out.append(" ")
                        index.append(i)
                    continue
                out.append(folded)
                index.append(i)
    return "".join(out), index


def normalize(term: str) -> str:
    """Normalized form of a search term (no leading/trailing space)."""
    return normalize_with_map(term)[0].strip()


@dataclass(frozen=True, slots=True)
class NormalizedText:
    """A page normalized once and shared by the exact and the fuzzy search (003, research R3)."""

    text: str          # original text
    norm: str          # normalized text (lowercase, no accents, single spaces)
    index: list[int]   # position in ``text`` of each character of ``norm``

    @classmethod
    def of(cls, text: str) -> NormalizedText:
        norm, index = normalize_with_map(text)
        return cls(text, norm, index)


def normalized_words(norm: str) -> list[tuple[int, int, str]]:
    """Words of a normalized text as ``(start, end, word)`` positions in ``norm``."""
    return [(m.start(), m.end(), m.group()) for m in _WORD.finditer(norm)]
