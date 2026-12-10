"""Report and summary of extract --from-csv (specs/010-extract-from-csv, R12 and R13)."""

import io
from datetime import timedelta
from pathlib import Path, PurePath

import pytest
from rich.console import Console

from spdf.report import RunAccumulator, write_csv
from spdf.report.console import ConsoleUI
from spdf.shared import (
    FailureReason,
    FileFailure,
    ListIssue,
    ListIssueKind,
    Match,
    MatchMode,
    PdfFile,
    RunReport,
    UnconfirmedReason,
    Verbosity,
)

FOLHA = r"D:\RH\2025\03-Marco\folha.pdf"
PONTO = r"D:\RH\2025\04-Abril\ponto.pdf"


def _summary(report: RunReport) -> list[str]:
    ui = ConsoleUI(Verbosity.NORMAL)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=True, width=300)
    ui.summary(report, skip_cloud=False, dry_run=False)
    return buf.getvalue().splitlines()


def _unconfirmed(page: str, lines: tuple[int, ...], reason: UnconfirmedReason,
                 file: str = FOLHA) -> ListIssue:
    return ListIssue(ListIssueKind.UNCONFIRMED, lines, file, page, reason.label)


def _report(issues=(), matches=(), source="list", mode=MatchMode.NORMALIZED, **kw) -> RunReport:
    return RunReport(matches=matches, list_path=Path(r"C:\listas\maria.csv"), list_rows=12,
                     list_mode=mode, list_mode_source=source, list_issues=tuple(issues), **kw)


# -- T021 (US2) --------------------------------------------------------------------------
@pytest.mark.parametrize("source,mode,label", [
    ("list", MatchMode.NORMALIZED, "modo tolerante (coluna modo)"),
    ("default", MatchMode.NORMALIZED, "modo tolerante (padrão)"),
    ("cli", MatchMode.REGEX, "modo regex (opção --regex)"),
    ("cli", MatchMode.EXACT, "modo exato (opção --exact)"),
])
def test_list_line_with_the_mode_and_where_it_came_from(source, mode, label):
    lines = _summary(_report(source=source, mode=mode, files_verified=3, pages_verified=7))
    assert lines[0] == rf"ℹ Lista: C:\listas\maria.csv · 12 linhas · {label}"
    assert lines[1] == "✔ 3 PDFs verificados · 7 páginas reconferidas"
    assert "✖ Nenhuma página para extrair" in lines


def test_pages_that_no_longer_match():
    issues = [_unconfirmed("4", (5,), UnconfirmedReason.NOT_FOUND),
              _unconfirmed("2", (3, 9), UnconfirmedReason.NO_TEXT, PONTO),
              _unconfirmed("", (7,), UnconfirmedReason.NOT_IN_FILE, PONTO)]
    lines = _summary(_report(issues))
    start = lines.index("⚠ 3 páginas não conferem mais com a lista (não extraídas):")
    assert lines[start + 1] == (f"    {FOLHA} p. 4 — o termo não está mais na página (linha 5)")
    assert lines[start + 2].startswith(f"    {PONTO} p. 2 — página sem texto (escaneada?)")
    assert lines[start + 2].endswith("(linhas 3 e 9)")
    assert lines[start + 3] == f"    {PONTO} — o termo não está mais no PDF (linha 7)"


def test_at_most_ten_items_per_block():
    issues = [_unconfirmed(str(n), (n + 1,), UnconfirmedReason.NOT_FOUND) for n in range(1, 13)]
    lines = _summary(_report(issues))
    items = [line for line in lines if line.startswith(f"    {FOLHA} p.")]
    assert len(items) == 10 and "    ... e mais 2 (ver relatorio.csv ou o log)" in lines


def _csv(tmp_path: Path, report: RunReport) -> list[str]:
    run = tmp_path / "run"
    run.mkdir()
    return write_csv(report, run, tmp_path).read_text(encoding="utf-8-sig").splitlines()


def test_report_rows_after_the_unverified(tmp_path):
    pdf = PdfFile(Path(FOLHA), PurePath(FOLHA), 1)
    report = _report(
        [_unconfirmed("4", (5,), UnconfirmedReason.FUZZY_OFF),
         _unconfirmed("", (7,), UnconfirmedReason.NOT_IN_FILE, PONTO)],
        matches=((pdf, Match(1, "MARIA JOSÉ")),),
        failures=(FileFailure(PurePath(r"D:\RH\senha.pdf"), FailureReason.PASSWORD),))
    lines = _csv(tmp_path, report)
    assert lines[1].startswith(f"{FOLHA};1;MARIA JOSÉ;")  # full path (R11)
    assert lines[2] == r"D:\RH\senha.pdf;;;;não verificado: protegido por senha;;;"
    assert lines[3] == (f'{FOLHA};4;;;"não confere com a lista: aproximada na lista; a busca '
                        'aproximada foi desligada com --no-fuzzy";;;')
    assert lines[4] == f"{PONTO};;;;não confere com a lista: o termo não está mais no PDF;;;"


# -- T035 and T039 (US3, US4) ------------------------------------------------------------
def test_invalid_repeated_and_ignored_rows(tmp_path):
    issues = [
        ListIssue(ListIssueKind.INVALID, (4,), "D:\\RH\\nao.pdf", "3", "arquivo não encontrado"),
        ListIssue(ListIssueKind.INVALID, (6, 8), FOLHA, "999",
                  "página 999 não existe (o PDF tem 5 páginas)"),
        ListIssue(ListIssueKind.INVALID, (9,), "", "1", "arquivo vazio"),
        ListIssue(ListIssueKind.DUPLICATE, (11,), FOLHA, "1", "repete a linha 2"),
        ListIssue(ListIssueKind.DUPLICATE, (12,), FOLHA, "1", "repete a linha 2"),
        ListIssue(ListIssueKind.IGNORED, (10,), PONTO, "", "não verificado: protegido por senha"),
    ]
    lines = _summary(_report(issues))
    start = lines.index("⚠ 3 linhas inválidas puladas:")
    assert lines[start + 1:start + 4] == [
        "    linha 4: D:\\RH\\nao.pdf — arquivo não encontrado",
        f"    linhas 6 e 8: {FOLHA} — página 999 não existe (o PDF tem 5 páginas)",
        "    linha 9: (sem arquivo) — arquivo vazio",
    ]
    assert "ℹ 2 linhas repetidas consideradas uma vez (linhas 11, 12)" in lines
    assert ("ℹ 1 linhas não verificadas pelo find ignoradas. Para conferir esses PDFs, rode o "
            "find de novo.") in lines
    rows = _csv(tmp_path, _report(issues))
    assert ";1;;;linha 9 da lista inválida: arquivo vazio;;;" in rows
    assert (f"{FOLHA};999;;;linhas 6 e 8 da lista inválidas: página 999 não existe (o PDF tem "
            "5 páginas);;;") in rows
    assert not any("repete" in row or "protegido" in row for row in rows)  # summary only


def test_ordinary_extract_summary_is_unchanged():
    lines = _summary(RunReport(files_verified=2, pages_verified=5))
    assert lines[0] == "✔ 2 PDFs verificados · 5 páginas"
    assert not any("Lista" in line or "reconferidas" in line for line in lines)


def test_issues_are_sorted_by_kind_path_page_and_line():
    acc = RunAccumulator()
    acc.list_issues = [
        ListIssue(ListIssueKind.IGNORED, (2,), PONTO, "", "x"),
        ListIssue(ListIssueKind.INVALID, (9,), PONTO, "10", "x"),
        ListIssue(ListIssueKind.INVALID, (8,), PONTO, "9", "x"),
        _unconfirmed("4", (5,), UnconfirmedReason.NOT_FOUND, PONTO),
        _unconfirmed("12", (3,), UnconfirmedReason.NOT_FOUND),
    ]
    report = acc.build(None, timedelta(0))
    assert [(i.kind, i.file, i.page) for i in report.list_issues] == [
        (ListIssueKind.UNCONFIRMED, FOLHA, "12"), (ListIssueKind.UNCONFIRMED, PONTO, "4"),
        (ListIssueKind.INVALID, PONTO, "9"), (ListIssueKind.INVALID, PONTO, "10"),
        (ListIssueKind.IGNORED, PONTO, "")]


def test_pages_read_by_ocr_on_the_verified_line():
    lines = _summary(_report(files_verified=9, pages_verified=12, pages_ocr=3, ocr_engine="windows"))
    assert lines[1] == "✔ 9 PDFs verificados · 12 páginas reconferidas (3 via OCR)"
