"""Report columns and summary lines for approximate matches (003 contracts)."""

import io
from pathlib import Path, PurePath

import pytest
from rich.console import Console

from spdf.report import write_csv
from spdf.report.console import ConsoleUI
from spdf.shared import (
    ExportResult,
    FailureReason,
    FileFailure,
    Match,
    MatchKind,
    PdfFile,
    RunReport,
    Verbosity,
)

APPROX = MatchKind.APPROXIMATE


def _report(root: Path, run: Path, fuzzy: bool = True, exact: bool = True, **kw) -> RunReport:
    folha = PdfFile(root / "folha.pdf", PurePath("folha.pdf"), 1)
    ponto = PdfFile(root / "ponto.pdf", PurePath("ponto.pdf"), 1)
    matches = [(ponto, Match(3, "MARlA JOSE", True, APPROX, 86, "rapidocr")),
               (ponto, Match(5, "Maria José Silva", False, APPROX, 100))]
    exports = [ExportResult(PurePath("ponto.pdf"), (3, 5),
                            run / "aproximados" / "ponto-maria-jose.pdf", True)]
    if exact:
        matches.insert(0, (folha, Match(1, "MARIA JOSÉ")))
        exports.insert(0, ExportResult(PurePath("folha.pdf"), (1,), run / "folha-maria-jose.pdf"))
    return RunReport(files_verified=2, pages_verified=8, matches=tuple(matches),
                     exports=tuple(exports), output_run_dir=run, fuzzy=fuzzy,
                     failures=(FileFailure(PurePath("senha.pdf"), FailureReason.PASSWORD),), **kw)


def _summary(report: RunReport, verbosity=Verbosity.NORMAL) -> list[str]:
    ui = ConsoleUI(verbosity)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=True, width=200)
    ui.summary(report, skip_cloud=False, dry_run=False)
    return buf.getvalue().splitlines()


# -- CSV (T009) -------------------------------------------------------------------------
def test_csv_has_tipo_and_similaridade_at_the_end(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    rows = write_csv(_report(tmp_path, run), run, tmp_path).read_bytes().decode(
        "utf-8-sig").split("\r\n")
    assert rows[0] == ("arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao;via_ocr;"
                       "tipo;similaridade")
    assert rows[1].endswith(";1;MARIA JOSÉ;folha-maria-jose.pdf;ok;não;exato;100%")
    assert rows[2].endswith(";3;MARlA JOSE;aproximados\\ponto-maria-jose.pdf;ok;rapidocr;aproximado;86%")
    assert rows[3].endswith(";5;Maria José Silva;aproximados\\ponto-maria-jose.pdf;ok;não;"
                            "aproximado;100%")
    assert rows[4].endswith(";;;;não verificado: protegido por senha;;;")


# -- summary (T009) ---------------------------------------------------------------------
@pytest.mark.parametrize("verbosity", [Verbosity.NORMAL, Verbosity.QUIET])
def test_summary_with_exact_and_approximate(tmp_path, verbosity):
    lines = _summary(_report(tmp_path, tmp_path / "run"), verbosity)
    assert "✔ 1 páginas exatas em 1 PDFs" in lines
    assert "⚠ 2 páginas aproximadas em 1 PDFs, revisar em aproximados\\" in lines


def test_summary_only_approximate(tmp_path):
    lines = _summary(_report(tmp_path, tmp_path / "run", exact=False))
    assert "✖ Nenhuma página exata" in lines
    assert any(x.startswith("⚠ 2 páginas aproximadas") for x in lines)


def test_summary_without_fuzzy_is_unchanged(tmp_path):
    report = _report(tmp_path, tmp_path / "run", fuzzy=False)
    exact_only = RunReport(files_verified=2, pages_verified=8, fuzzy=False,
                           matches=tuple(m for m in report.matches if m[1].kind is not APPROX))
    lines = _summary(exact_only)
    assert any(x.startswith("✔ 1 páginas encontradas em 1 PDFs") for x in lines)
    assert not any("exatas" in x or "aproximadas" in x for x in lines)


def test_approximate_pages_are_split_even_without_fuzzy(tmp_path):
    """extract --from-csv: rows marked aproximado, with --fuzzy off (010, 2026-12-07)."""
    lines = _summary(_report(tmp_path, tmp_path / "run", fuzzy=False))
    assert "✔ 1 páginas exatas em 1 PDFs" in lines
    assert "⚠ 2 páginas aproximadas em 1 PDFs, revisar em aproximados\\" in lines


# -- US4 (T026) -------------------------------------------------------------------------
@pytest.mark.parametrize("verbosity", [Verbosity.NORMAL, Verbosity.QUIET])
def test_line_when_fuzzy_came_from_config(tmp_path, verbosity):
    lines = _summary(_report(tmp_path, tmp_path / "run", fuzzy_from_config=True), verbosity)
    assert ("ℹ Busca aproximada ligada pela configuração (fuzzy.enabled). "
            "Para desligar nesta busca: --no-fuzzy") in lines


@pytest.mark.parametrize("option", ["exact", "regex"])
def test_line_when_config_fuzzy_was_turned_off_by_the_option(tmp_path, option):
    lines = _summary(_report(tmp_path, tmp_path / "run", fuzzy=False, fuzzy_skipped=option),
                     Verbosity.QUIET)
    assert f"ℹ Busca aproximada desligada nesta busca: não combina com --{option}" in lines


# -- US5 (T031) -------------------------------------------------------------------------
def test_dry_run_marks_approximate_pages(tmp_path):
    ui = ConsoleUI(Verbosity.NORMAL)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=True, width=200)
    ui.dry_run_table(_report(tmp_path, tmp_path / "run"))
    lines = buf.getvalue().splitlines()
    assert "  folha.pdf → página 1" in lines
    assert "  ponto.pdf → páginas 3 (aprox. 86%), 5 (aprox. 100%)" in lines
