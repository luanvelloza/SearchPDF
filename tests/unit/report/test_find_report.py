"""spdf find: table, summary and list CSV (specs/007-find contracts)."""

import io
from pathlib import Path, PurePath

import pytest
from rich.console import Console

from spdf.report.console import ConsoleUI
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


# -- US2: list CSV (T015) ---------------------------------------------------------------
def _csv_lines(report, tmp_path, files_only=False, mode=None) -> list[str]:
    from spdf.report import write_find_csv
    from spdf.shared import MatchMode

    path = tmp_path / "lista.csv"
    write_find_csv(report, path, "maria jose", files_only, ROOT, mode or MatchMode.NORMALIZED)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    return raw.decode("utf-8-sig").split("\r\n")


def test_csv_rows_and_unverified(tmp_path):
    from spdf.shared import OcrPageFailure

    report = _report(
        failures=(FileFailure(PurePath("2023/senha.pdf"), FailureReason.PASSWORD),),
        ocr_failures=(OcrPageFailure(PurePath("b/folha.pdf"), 9, "erro"),),
    )
    lines = _csv_lines(report, tmp_path)
    assert lines[0] == "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"
    assert lines[1] == f"maria jose;{ROOT / 'A/folha.pdf'};2;exato;100%;não;ok;tolerante"
    assert lines[2] == f"maria jose;{ROOT / 'b/folha.pdf'};1;exato;100%;não;ok;tolerante"
    assert lines[3] == f"maria jose;{ROOT / 'b/folha.pdf'};4;exato;100%;não;ok;tolerante"
    assert lines[4] == f"maria jose;{ROOT / '2023/senha.pdf'};;;;;não verificado: protegido por senha;tolerante"
    assert lines[5] == f"maria jose;{ROOT / 'b/folha.pdf'};9;;;;não verificado: falha no OCR;tolerante"
    assert lines[6] == ""


def test_csv_mode_column_follows_the_search_mode(tmp_path):
    """010 research R12: the mode is written on every row, also unverified and --files-only."""
    from spdf.shared import MatchMode

    report = _report(failures=(FileFailure(PurePath("2023/senha.pdf"), FailureReason.PASSWORD),))
    for mode, name in ((MatchMode.EXACT, "exato"), (MatchMode.REGEX, "regex")):
        for files_only in (False, True):
            folder = tmp_path / f"{name}{files_only}"
            folder.mkdir()
            lines = _csv_lines(report, folder, files_only, mode)
            assert lines[0].endswith(";situacao;modo")
            assert all(line.endswith(f";{name}") for line in lines[1:-1]) and len(lines) > 2


def test_csv_via_ocr_names_the_engine(tmp_path):
    """via_ocr has the engine that read the page, so extract --from-csv reads it with the same
    engine (010, Session 2026-12-07)."""
    pdf = _pdf("A/vale.pdf")
    report = _report(matches=((pdf, Match(1, "MARIA JOSE", True, ocr_engine="rapidocr")),
                              (pdf, Match(2, "MARIA JOSE"))))
    lines = _csv_lines(report, tmp_path)
    assert lines[1] == f"maria jose;{ROOT / 'A/vale.pdf'};1;exato;100%;rapidocr;ok;tolerante"
    assert lines[2] == f"maria jose;{ROOT / 'A/vale.pdf'};2;exato;100%;não;ok;tolerante"


def test_csv_escapes_and_extended_prefix(tmp_path):
    weird = PdfFile(Path(r'\\?\D:\RH\a;b "x".pdf'), PurePath('a;b "x".pdf'), 1)
    lines = _csv_lines(_report(matches=((weird, Match(1, "x")),)), tmp_path)
    assert lines[1] == r'maria jose;"D:\RH\a;b ""x"".pdf";1;exato;100%;não;ok;tolerante'


def test_csv_without_results_has_only_the_header(tmp_path):
    assert _csv_lines(_report(matches=()), tmp_path) == [
        "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo", ""]


def test_summary_shows_the_list_path(tmp_path):
    lines = _summary(_report(csv_path=tmp_path / "lista (2).csv"))
    assert f"→ Lista gravada em: {tmp_path / 'lista (2).csv'}" in lines


# -- US3 (T020) -------------------------------------------------------------------------
def test_fuzzy_and_ocr_columns_and_highlight():
    approx = (_pdf("c/ponto.pdf"), Match(3, "MARlA", True, MatchKind.APPROXIMATE, 86))
    report = _report(fuzzy=True, matches=_report().matches + (approx,))
    plain = _table(report)
    assert "Tipo" in plain and "Similaridade" in plain and "OCR" in plain
    row = next(x for x in plain.splitlines() if "ponto.pdf" in x)
    assert "aproximado" in row and "86%" in row and "✓" in row
    exact_row = next(x for x in plain.splitlines() if "A" in x and "folha.pdf" in x)
    assert "exato" in exact_row and "100%" in exact_row and "✓" not in exact_row
    colored = _table(report, terminal=True)
    approx_line = next(x for x in colored.splitlines() if "ponto.pdf" in x)
    assert "\x1b[33m" in approx_line  # yellow
    lines = _summary(report)
    assert "⚠ 1 páginas aproximadas em 1 PDFs, revisar" in lines


# -- US4 (T025) -------------------------------------------------------------------------
def test_files_only_table_summary_and_csv(tmp_path):
    folha_a, folha_b = _pdf("A/folha.pdf"), _pdf("b/folha.pdf")
    report = _report(files_only=True, matches=((folha_a, Match(2, "x")), (folha_b, Match(1, "x"))))
    text = _table(report)
    assert "1ª página" in text
    assert "✔ 2 PDFs com o termo" in _summary(report)
    lines = _csv_lines(report, tmp_path, files_only=True)
    assert lines[1] == f"maria jose;{ROOT / 'A/folha.pdf'};;exato;100%;não;ok;tolerante"
