"""relatorio.csv writer (contract: contracts/relatorio-csv.md, research R11)."""

from __future__ import annotations

import csv
from pathlib import Path, PurePath

from spdf.shared import RunReport, source_sort_key, to_extended

REPORT_NAME = "relatorio.csv"
COLUMNS = ["arquivo_origem", "pagina", "trecho_encontrado", "arquivo_gerado", "situacao"]


def write_csv(report: RunReport, run_dir: Path, input_dir: Path) -> Path:
    """Write the report into ``run_dir``. UTF-8 with BOM and ';' so Excel (pt-BR) opens it."""
    generated: dict[tuple[PurePath, int], str] = {}
    for export in report.exports:
        for page in export.pages:
            generated[(export.source, page)] = export.output_path.name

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
            ])
        for failure in sorted(report.failures, key=lambda f: source_sort_key(f.relative_path)):
            writer.writerow([
                str(input_dir / failure.relative_path),
                "",
                "",
                "",
                f"não verificado: {failure.reason.label}",
            ])
    return path
