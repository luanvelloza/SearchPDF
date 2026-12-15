"""The screen form becomes a SearchRequest (013 data-model SearchForm, research R6).

The form arrives through the bridge with English keys. The rules keep the window on the same
path as the command line: options of "Mais opções" equal to the preferences go as None, so
config.toml decides exactly as it does for the CLI; the OCR switch always sends a value;
workers is always None (run.workers decides); the log comes from the "log completo"
preference, never from the form.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass
from typing import Any

from spdf.gui.records import Records
from spdf.search import SearchRequest, SearchUsageError

MODES = {"normalized": (False, False), "exact": (True, False), "regex": (False, True)}
_PATTERN_SEPARATORS = re.compile(r"[;\n]")


@dataclass(frozen=True, slots=True)
class FormDefaults:
    """The effective preferences the form is compared with (options() and janela.json)."""

    ocr: bool = False
    ocr_engine: str = "windows"
    ocr_rotate: str = "auto"
    fuzzy: bool = False
    fuzzy_threshold: int = 85
    log_completo: bool = False

    def replace(self, **changes: Any) -> FormDefaults:
        return dataclasses.replace(self, **changes)


def _text(form: dict, name: str) -> str:
    value = form.get(name)
    return value.strip() if isinstance(value, str) else ""


def _patterns(form: dict, name: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in _PATTERN_SEPARATORS.split(_text(form, name)) if p.strip())


def _threshold(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError(value)
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if not re.fullmatch(r"[+-]?\d+", text):
        raise ValueError(value)
    return int(text)


def form_to_request(form: dict, prefs: FormDefaults, records: Records | None = None, *,
                    need_output: bool = True) -> SearchRequest:
    """The SearchRequest of a form. ``records`` gives the log file when log_completo is on.

    Raises SearchUsageError for an empty folder or a threshold that is not a number, and
    ValueError for a form the screen should never send (unknown mode).
    """
    mode = form.get("mode", "normalized")
    if mode not in MODES:
        raise ValueError(f"modo desconhecido: {mode!r}")
    exact, regex = MODES[mode]
    input_dir = _text(form, "input_dir")
    if not input_dir:
        raise SearchUsageError("input_dir", "input_empty", "Informe a pasta dos PDFs.")
    output_dir = _text(form, "output_dir") or None
    if need_output and output_dir is None:
        raise SearchUsageError("output_dir", "output_empty", "Informe a pasta de destino.")

    ocr_on = bool(form.get("ocr"))
    engine = _text(form, "ocr_engine") or prefs.ocr_engine
    rotate = _text(form, "ocr_rotate") or prefs.ocr_rotate

    fuzzy = no_fuzzy = False
    threshold: int | None = None
    if mode == "normalized":
        wanted = bool(form.get("fuzzy"))
        if wanted != prefs.fuzzy:
            fuzzy, no_fuzzy = wanted, not wanted
        if wanted:
            try:
                value = _threshold(form.get("fuzzy_threshold", prefs.fuzzy_threshold))
            except ValueError:
                raise SearchUsageError("fuzzy_threshold", "threshold_range",
                                       "--fuzzy-threshold fora da faixa permitida (0 a 100).")
            if value != prefs.fuzzy_threshold:
                threshold, fuzzy = value, True  # the CLI needs --fuzzy with the threshold

    log_file = None
    if prefs.log_completo and records is not None:
        log_file = str(records.new_log())

    return SearchRequest(
        term=_text(form, "term"),
        input_dir=input_dir,
        output_dir=output_dir,
        exact=exact,
        regex=regex,
        recursive=bool(form.get("recursive", True)),
        include=_patterns(form, "include"),
        exclude=_patterns(form, "exclude"),
        skip_cloud=not bool(form.get("download_cloud", True)),
        per_page=bool(form.get("per_page", False)),
        write_report=bool(form.get("write_report", True)),
        ocr=ocr_on,
        no_ocr=not ocr_on,
        ocr_engine=engine if ocr_on and engine != prefs.ocr_engine else None,
        ocr_rotate=rotate if ocr_on and rotate != prefs.ocr_rotate else None,
        fuzzy=fuzzy,
        no_fuzzy=no_fuzzy,
        fuzzy_threshold=threshold,
        workers=None,
        log_file=log_file,
    )


def form_to_fill_request(form: dict, records: Records | None = None) -> SearchRequest:
    """ "Preparar uma pasta" (US5): only the folder and what of it to read. The engine and the
    other OCR values are always the preferences. ``records`` gives the log file, if wanted."""
    input_dir = _text(form, "input_dir")
    if not input_dir:
        raise SearchUsageError("input_dir", "input_empty", "Informe a pasta dos PDFs.")
    return SearchRequest(
        term="",
        input_dir=input_dir,
        recursive=bool(form.get("recursive", True)),
        include=_patterns(form, "include"),
        exclude=_patterns(form, "exclude"),
        skip_cloud=bool(form.get("skip_cloud", False)),
        log_file=str(records.new_log()) if records is not None else None,
    )
