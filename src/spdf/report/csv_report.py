"""relatorio.csv writer (contracts: 001 relatorio-csv.md, 002 relatorio-csv-ocr.md)."""

from __future__ import annotations

from pathlib import Path, PurePath

from spdf.report.csv_common import open_spdf_csv, unverified_items
from spdf.shared import ListIssueKind, RunReport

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

    path = run_dir / REPORT_NAME
    with open_spdf_csv(path) as writer:
        writer.writerow(COLUMNS)
        for pdf_file, match in report.matches:
            writer.writerow([
                str(pdf_file.path),
                match.page_number,
                match.snippet,
                generated.get((pdf_file.relative_path, match.page_number), ""),
                "ok",
                match.ocr_engine if match.via_ocr else "não",
                match.kind.value,
                f"{match.similarity}%",
            ])
        for relative_path, page, situacao in unverified_items(report):
            source = relative_path if relative_path.is_absolute() else input_dir / relative_path
            writer.writerow([str(source), "" if page is None else page, "", "",
                             situacao, "", "", ""])
        for issue in report.list_issues:  # extract --from-csv (010 research R13)
            if issue.kind is ListIssueKind.UNCONFIRMED:
                situacao = f"não confere com a lista: {issue.detail}"
            elif issue.kind is ListIssueKind.INVALID:
                invalid = "inválida" if len(issue.lines) == 1 else "inválidas"
                situacao = f"{_lines(issue.lines)} da lista {invalid}: {issue.detail}"
            else:
                continue  # repeated and ignored rows: summary only
            writer.writerow([issue.file, issue.page, "", "", situacao, "", "", ""])
    return path


def _lines(lines: tuple[int, ...]) -> str:
    numbers = [str(n) for n in lines]
    if len(numbers) == 1:
        return f"linha {numbers[0]}"
    return "linhas " + ", ".join(numbers[:-1]) + " e " + numbers[-1]
