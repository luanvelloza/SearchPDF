"""What every spdf CSV shares (007 research R6a).

Only two things, on purpose:
- the dialect: UTF-8 with BOM, ';' and CRLF, so Excel in Portuguese opens it; files are
  created exclusively and never overwritten;
- the rule of which items were not verified, and in which order (constitution III).

Each writer (relatorio.csv of extract, the find list) builds its own columns: they are
separate contracts.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePath

from spdf.shared import FailureReason, RunReport, source_sort_key, to_extended


@contextmanager
def open_spdf_csv(path: Path) -> Iterator:
    """A csv.writer for ``path`` in the spdf dialect. Raises FileExistsError if it exists."""
    with open(to_extended(path), "x", encoding="utf-8-sig", newline="") as fh:
        yield csv.writer(fh, delimiter=";", lineterminator="\r\n")


def unverified_items(report: RunReport) -> list[tuple[PurePath, int | None, str]]:
    """Files that could not be verified and pages whose OCR failed, as
    ``(relative path, page or None, "não verificado: <motivo>")``, by path and page."""
    items = [(f.relative_path, None, f"não verificado: {f.reason.label}") for f in report.failures]
    items += [(f.relative_path, f.page_number, f"não verificado: {FailureReason.OCR_ERROR.label}")
              for f in report.ocr_failures]
    items.sort(key=lambda item: (source_sort_key(item[0]), item[1] or 0))
    return items
