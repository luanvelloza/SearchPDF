"""Tolerant normalization with an index map back to the original text (research R8)."""

from __future__ import annotations

import unicodedata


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
