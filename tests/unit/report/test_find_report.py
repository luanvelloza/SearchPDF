"""spdf find: table, summary and list CSV (specs/007-find contracts)."""

import io
from pathlib import Path, PurePath

import pytest
from rich.console import Console

from spdf.report import ConsoleUI
from spdf.shared import (
    FailureReason,
    FileFailure,
    FileResult,
    Match,
    MatchKind,
    PdfFile,
    RunReport,
    Verbosity,
)

ROOT = Path("D:/RH")


def _pdf(rel: str) -> PdfFile:
    return PdfFile(ROOT / rel, PurePath(rel), 1)


def _report(**kw) -> RunReport:
    folha_b = _pdf("b/folha.pdf")
    folha_a = _pdf("A/folha.pdf")
    base = dict(
        files_found=3, files_verified=3, pages_verified=12,
        matches=((folha_b, Match(4, "MARIA JOSÉ")), (folha_a, Match(2, "MARIA JOSÉ")),
                 (folha_b, Match(1, "MARIA JOSÉ"))),
    )
    base.update(kw)
    return RunReport(**base)


def _ui(verbosity=Verbosity.NORMAL, terminal=False):
    ui = ConsoleUI(verbosity)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=False, width=160,
                     force_terminal=terminal, color_system="truecolor" if terminal else None)
    return ui, buf


def _table(report, **kw) -> str:
    ui, buf = _ui(**kw)
    ui.find_table(report, "maria jose", ROOT)
    return buf.getvalue()


def _summary(report, **kw) -> list[str]:
    ui, buf = _ui(**kw)
    ui.find_summary(report)
    return buf.getvalue().splitlines()


# -- US1 (T010) -------------------------------------------------------------------------
def test_table_one_row_per_page_sorted_with_title():
    text = _table(_report())
    assert "Termo: maria jose" in text and str(ROOT) in text
    assert "Arquivo" in text and "Página" in text
    assert "Tipo" not in text and "Similaridade" not in text and "OCR" not in text
    rows = [line for line in text.splitlines() if "folha.pdf" in line]
    assert len(rows) == 3
    order = [(("A" if "A" + "\\" in r or "A/" in r else "b"), r.rstrip(" │").split()[-1])
             for r in rows]
    assert order == [("A", "2"), ("b", "1"), ("b", "4")]


def test_no_results_no_table():
    report = _report(matches=())
    assert _table(report).strip() == ""
    assert "✖ Nenhuma página encontrada" in _summary(report)


def test_summary_counts_and_failures():
    report = _report(failures=(FileFailure(PurePath("2023/senha.pdf"), FailureReason.PASSWORD),))
    lines = _summary(report)
    assert "✔ 3 PDFs verificados · 12 páginas" in lines
    assert "✔ 3 páginas encontradas em 2 PDFs" in lines
    assert any("2023" in x and "senha.pdf" in x and "protegido por senha" in x for x in lines)
    assert not any("Resultado em" in x for x in lines)


def test_large_result_suggests_csv():
    many = tuple((_pdf(f"p{i:03d}.pdf"), Match(1, "x")) for i in range(201))
    assert any("201 linhas" in x and "--csv" in x for x in _summary(_report(matches=many)))
    assert not any("--csv" in x for x in _summary(_report()))


def test_quiet_still_prints_table_and_summary():
    assert "folha.pdf" in _table(_report(), verbosity=Verbosity.QUIET)
    assert _summary(_report(), verbosity=Verbosity.QUIET)


def test_redirected_output_has_no_control_characters():
    assert "\x1b" not in _table(_report(), terminal=False)
    assert "\x1b" in _table(_report(), terminal=True)  # colors/links only on a terminal


def test_live_counter_text():
    ui = ConsoleUI(Verbosity.NORMAL)
    for pdf, pages in ((_pdf("a.pdf"), [1, 3]), (_pdf("b.pdf"), []), (_pdf("c.pdf"), [2])):
        ui.count_found(FileResult(pdf, 3, 0, tuple(Match(p, "x") for p in pages)))
    assert ui.found_text() == "3 páginas em 2 PDFs até agora"
    ui.files_only = True
    assert ui.found_text() == "2 PDFs até agora"
