"""What changes from one run to the next and is not part of the golden output (R11):
the temporary folders, dates, times and elapsed time."""

from __future__ import annotations

import re

_RULES: list[tuple[re.Pattern[str], str]] = [
    # spdf_<termo>_<AAAA-MM-DD_HHMM> (export/naming.py)
    (re.compile(r"spdf_(.+?)_\d{4}-\d{2}-\d{2}_\d{4}"), r"spdf_\1_<DATA>"),
    # log lines: 2026-12-09 21:30:00,123
    (re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?"), "<DATA>"),
    (re.compile(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}(?::\d{2})?"), "<DATA>"),
    # elapsed and measured times: "em 1,2 s", "0:00:01.234", "seconds=0.01"
    (re.compile(r"\d+:\d{2}:\d{2}(?:\.\d+)?"), "<T>"),
    (re.compile(r"(?<![\w:])\d+:\d{2}(?![\w:])"), "<T>"),
    (re.compile(r"(?<![\w.])\d+(?:[.,]\d+)? (s|min|ms)\b"), r"<T> \1"),
    (re.compile(r"(seconds|seconds_per_page|elapsed)=[\d.:]+(?:e-?\d+)?"), r"\1=<T>"),
    (re.compile(r"(seconds|seconds_per_page)=None"), r"\1=<T>"),
    # table padding depends on the length of the temporary folder: one space, one rule char
    (re.compile(r"(?<=\S) {2,}(?=│)"), " "),
    (re.compile(r"(?<=│) {2,}(?=\S)"), " "),
    (re.compile(r"([─━═])\1+"), r"\1"),
]


def normalize(text: str, replacements: dict[str, str]) -> str:
    """Line endings to \\n, the given paths to placeholders, then the rules above."""
    text = text.replace("\r\n", "\n")
    for old, new in sorted(replacements.items(), key=lambda kv: -len(kv[0])):
        if old:
            text = text.replace(old, new)
            text = text.replace(old.replace("\\", "/"), new)
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    return text
