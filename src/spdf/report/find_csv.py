"""The list written by ``spdf find --csv`` (contract: specs/007-find/contracts/lista-csv.md).

A stable contract read by step 010 (``spdf extract --from-csv``) and edited by people in
Excel: new columns may only be appended at the end.
"""

from __future__ import annotations

from pathlib import Path

from spdf.report.csv_common import open_spdf_csv, unverified_items
from spdf.shared import MatchMode, RunReport, source_sort_key, strip_extended

# "modo" was appended in 0.7.0 (010 research R12): how the search was made, read back by
# extract --from-csv. Columns may only be appended at the end.
FIND_COLUMNS = ["termo", "arquivo", "pagina", "tipo", "similaridade", "via_ocr", "situacao",
                "modo"]


def find_rows(report: RunReport, term: str, mode: MatchMode = MatchMode.NORMALIZED,
              files_only: bool = False) -> list[list[object]]:
    """The ``ok`` rows of the list, one per page found, in the order of the file."""
    matches = sorted(report.matches,
                     key=lambda fm: (source_sort_key(fm[0].relative_path), fm[1].page_number))
    return [[
        term,
        strip_extended(pdf_file.path),
        "" if files_only else match.page_number,
        match.kind.value,
        f"{match.similarity}%",
        match.ocr_engine if match.via_ocr else "não",
        "ok",
        mode.list_name,
    ] for pdf_file, match in matches]


def write_find_csv(report: RunReport, path: Path, term: str, files_only: bool,
                   input_dir: Path, mode: MatchMode = MatchMode.NORMALIZED) -> Path:
    """Write the list to ``path`` (created exclusively: raises FileExistsError if it exists).

    One ``ok`` row per page found (per PDF with ``files_only``, page left empty), then one
    row per file or OCR page that could not be verified. ``arquivo`` is the full path;
    failures only carry the path relative to ``input_dir``. ``modo`` is on every row.
    """
    modo = mode.list_name
    with open_spdf_csv(path) as writer:
        writer.writerow(FIND_COLUMNS)
        writer.writerows(find_rows(report, term, mode, files_only))
        for relative_path, page, situacao in unverified_items(report):
            writer.writerow([term, strip_extended(input_dir / relative_path),
                             "" if page is None else page, "", "", "", situacao, modo])
    return path
