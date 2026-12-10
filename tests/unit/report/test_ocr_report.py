"""Contracts: relatorio-csv-ocr.md and the OCR lines of cli-ocr.md."""

import io
from pathlib import Path, PurePath

from rich.console import Console

from spdf.report import write_csv
from spdf.report.console import ConsoleUI
from spdf.shared import ExportResult, Match, OcrPageFailure, PdfFile, RunReport, Verbosity


def _report(root: Path, run: Path, **kw) -> RunReport:
    folha = PdfFile(root / "folha.pdf", PurePath("folha.pdf"), 1)
    ponto = PdfFile(root / "ponto.pdf", PurePath("ponto.pdf"), 1)
    return RunReport(
        files_verified=2,
        pages_verified=5,
        matches=((folha, Match(1, "MARIA JOSÉ")), (ponto, Match(2, "MARIA JOSE", via_ocr=True, ocr_engine="windows"))),
        exports=(ExportResult(PurePath("folha.pdf"), (1,), run / "folha-maria-jose.pdf"),
                 ExportResult(PurePath("ponto.pdf"), (2,), run / "ponto-maria-jose.pdf")),
        ocr_failures=(OcrPageFailure(PurePath("ponto.pdf"), 3, "erro"),),
        output_run_dir=run,
        **kw,
    )


def _summary(report: RunReport) -> str:
    ui = ConsoleUI(Verbosity.NORMAL)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=True, width=200)
    ui.summary(report, skip_cloud=False, dry_run=False)
    return buf.getvalue()


def test_csv_has_via_ocr_column_and_ocr_failure_rows(tmp_path: Path):
    run = tmp_path / "run"; run.mkdir()
    lines = write_csv(_report(tmp_path, run), run, tmp_path).read_bytes().decode("utf-8-sig").split("\r\n")
    assert lines[0] == ("arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao;via_ocr;"
                        "tipo;similaridade")
    assert lines[1].endswith(";1;MARIA JOSÉ;folha-maria-jose.pdf;ok;não;exato;100%")
    assert lines[2].endswith(";2;MARIA JOSE;ponto-maria-jose.pdf;ok;windows;exato;100%")
    assert lines[3] == f"{tmp_path / 'ponto.pdf'};3;;;não verificado: falha no OCR;;;"


def test_summary_with_ocr(tmp_path: Path):
    text = _summary(_report(tmp_path, tmp_path, pages_ocr=4, pages_ocr_cached=1,
                            ocr_engine="windows"))
    assert "4 páginas passaram pelo OCR (windows) · 1 reaproveitadas do cache" in text
    assert "2 páginas encontradas em 2 PDFs (1 via OCR)" in text
    assert "1 páginas com falha no OCR" in text and "ponto.pdf p. 3 — falha no OCR" in text


def test_summary_without_ocr_suggests_it(tmp_path: Path):
    report = RunReport(files_verified=1, pages_verified=3, pages_without_text=2)
    assert "Use --ocr para incluí-las" in _summary(report)
