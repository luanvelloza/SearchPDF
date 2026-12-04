"""relatorio.csv writer (contracts: 001 relatorio-csv.md, 002 relatorio-csv-ocr.md)."""

from __future__ import annotations

import csv
from pathlib import Path, PurePath

from spdf.shared import FailureReason, RunReport, source_sort_key, to_extended

REPORT_NAME = "relatorio.csv"
COLUMNS = ["arquivo_origem", "pagina", "trecho_encontrado", "arquivo_gerado", "situacao", "via_ocr",
           "tipo", "similaridade"]


def write_csv(report: RunReport, run_dir: Path, input_dir: Path) -> Path:
    """Write the report into ``run_dir``. UTF-8 with BOM and ';' so Excel (pt-BR) opens it.

    The 5 columns of 0.1/0.2 keep their position; ``via_ocr`` (002), then ``tipo`` and
    ``similaridade`` (003) are appended at the end. ``arquivo_gerado`` is relative to the run
    folder, so approximate pages show the ``aproximados`` subfolder.
    """
    generated: dict[tuple[PurePath, int], str] = {}
    for export in report.exports:
        for page in export.pages:
            generated[(export.source, page)] = str(export.output_path.relative_to(run_dir))

    not_verified: list[tuple[tuple, list]] = []
    for failure in report.failures:
        key = (source_sort_key(failure.relative_path), 0)
        row = [str(input_dir / failure.relative_path), "", "", "",
               f"não verificado: {failure.reason.label}", "", "", ""]
        not_verified.append((key, row))
    for failure in report.ocr_failures:
        key = (source_sort_key(failure.relative_path), failure.page_number)
        row = [str(input_dir / failure.relative_path), failure.page_number, "", "",
               f"não verificado: {FailureReason.OCR_ERROR.label}", "", "", ""]
        not_verified.append((key, row))
    not_verified.sort(key=lambda item: item[0])

    path = run_dir / REPORT_NAME
    with open(to_extended(path), "x", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";", lineterminator="\r\n")
        writer.writerow(COLUMNS)
        for pdf_file, match in report.matches:
            writer.writerow([
                str(pdf_file.path),
                match.page_number,
                match.snippet,
                generated.get((pdf_file.relative_path, match.page_number), ""),
                "ok",
                "sim" if match.via_ocr else "não",
                match.kind.value,
                f"{match.similarity}%",
            ])
        for _, row in not_verified:
            writer.writerow(row)
    return path
