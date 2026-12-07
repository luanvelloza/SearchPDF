"""Rules of the find list (specs/010-extract-from-csv, research R5, R6 and R9)."""

from pathlib import Path

import pytest

from spdf.discovery import read_list
from spdf.search import ListUsageError, build_list_plan
from spdf.shared import ListIssueKind, MatchMode

HEADER = "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"


@pytest.fixture
def pdfs(tmp_path: Path) -> dict[str, Path]:
    """Files that exist (the plan only checks existence; the content is not read)."""
    out = {}
    for name in ("2025/Marco/folha.pdf", "2025/Abril/folha.pdf", "2024/vt.pdf"):
        path = tmp_path / "RH" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF-1.4")
        out[name] = path
    return out


def _plan(tmp_path: Path, rows: list[str], header: str = HEADER, **kwargs):
    lista = tmp_path / "lista.csv"
    lista.write_bytes("\r\n".join([header, *rows, ""]).encode("utf-8-sig"))
    return build_list_plan(read_list(lista), **kwargs)


def _row(path, page, tipo="exato", sim="100%", via="não", situacao="ok", modo="tolerante",
         termo="maria jose"):
    return f"{termo};{path};{page};{tipo};{sim};{via};{situacao};{modo}"


def _kinds(plan, kind):
    return [i for i in plan.issues if i.kind is kind]


# -- T011: happy path (US1) --------------------------------------------------------------
def test_term_mode_files_and_folders(tmp_path, pdfs):
    marco, abril, vt = (pdfs[k] for k in ("2025/Marco/folha.pdf", "2025/Abril/folha.pdf",
                                          "2024/vt.pdf"))
    plan = _plan(tmp_path, [_row(marco, 4), _row(abril, 3, "aproximado", "89%", "rapidocr"),
                            _row(marco, 1), _row(vt, 8)])
    assert (plan.term, plan.mode, plan.mode_source, plan.rows) == (
        "maria jose", MatchMode.NORMALIZED, "list", 4)
    assert [lf.file.path for lf in plan.files] == [vt, abril, marco]  # path order
    marco_file = plan.files[2]
    assert [p.page_number for p in marco_file.pages] == [1, 4]
    assert marco_file.file.relative_path == marco_file.file.path  # full path (R11)
    [abril_page] = plan.files[1].pages
    assert (abril_page.approximate, abril_page.min_similarity, abril_page.ocr_engine,
            abril_page.lines) == (True, 89, "rapidocr", (3,))
    assert plan.engines == ("rapidocr",)
    assert set(plan.folders) == {marco.parent, abril.parent, vt.parent}
    assert plan.needs_ocr and plan.issues == ()


def test_without_mode_column_the_list_is_tolerant(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [f"maria jose;{path};8"], header="termo;arquivo;pagina")
    assert (plan.mode, plan.mode_source, plan.needs_ocr) == (MatchMode.NORMALIZED, "default",
                                                             False)
    [page] = plan.files[0].pages
    assert (page.approximate, page.min_similarity, page.ocr_engine) == (False, None, None)


# -- T020: modes (US2) ------------------------------------------------------------------
def test_several_modes_are_refused_with_counts(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    rows = [_row(path, 1), _row(path, 2), _row(path, 3, modo="regex")]
    with pytest.raises(ListUsageError, match=r"mais de um modo: tolerante \(2 linhas\) e regex"
                                             r" \(1 linha\)"):
        _plan(tmp_path, rows)


def test_a_mode_option_that_contradicts_the_list_is_refused(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    with pytest.raises(ListUsageError, match="modo regex .coluna modo.; --exact contradiz"):
        _plan(tmp_path, [_row(path, 1, modo="regex", termo="maria")], exact=True)
    plan = _plan(tmp_path, [_row(path, 1, modo="regex", termo="maria")], regex=True)
    assert (plan.mode, plan.mode_source) == (MatchMode.REGEX, "list")


def test_list_without_mode_follows_the_option(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [f"maria\\s+jose;{path};1"], header="termo;arquivo;pagina", regex=True)
    assert (plan.mode, plan.mode_source, plan.term) == (MatchMode.REGEX, "cli", r"maria\s+jose")


def test_blank_mode_uses_the_mode_of_the_other_rows(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, 1, modo="exato", termo="MARIA"),
                            _row(path, 2, modo="", termo="MARIA")])
    assert plan.mode is MatchMode.EXACT and len(plan.files[0].pages) == 2


def test_invalid_regex_is_refused(tmp_path, pdfs):
    with pytest.raises(ListUsageError, match="Expressão regular inválida"):
        _plan(tmp_path, [_row(pdfs["2024/vt.pdf"], 1, modo="regex", termo="maria(")])


# -- T029: rows edited by hand (US3) -----------------------------------------------------
@pytest.mark.parametrize("row,detail", [
    (" ;{p};1;exato;;;ok;", "termo vazio"),
    ("maria jose;;1;exato;;;ok;", "arquivo vazio"),
    ("maria jose;{p};abc;;;;ok;", 'página "abc" não é um número'),
    ("maria jose;{p};0;;;;ok;", "página 0 não existe"),
    ("maria jose;{p};-1;;;;ok;", 'página "-1" não é um número'),
    ("maria jose;{p};2,5;;;;ok;", 'página "2,5" não é um número'),
    ("maria jose;{p};1;talvez;;;ok;", 'tipo "talvez" desconhecido'),
    ("maria jose;{p};1;;;talvez;ok;", 'via_ocr "talvez" desconhecido'),
    ("maria jose;{p};1;;;sim;ok;", 'via_ocr "sim" desconhecido (use o nome do motor: '),
    ("maria jose;{p};1;;;;ok;rapido", 'modo "rapido" desconhecido'),
    ("maria jose;{missing};1;;;;ok;", "arquivo não encontrado"),
    ("maria jose;{folder};1;;;;ok;", "é uma pasta, não um PDF"),
])
def test_invalid_rows_are_skipped_with_line_and_reason(tmp_path, pdfs, row, detail):
    good = _row(pdfs["2024/vt.pdf"], 8)
    bad = row.format(p=pdfs["2024/vt.pdf"], missing=tmp_path / "nao.pdf", folder=tmp_path)
    plan = _plan(tmp_path, [good, bad])
    [issue] = _kinds(plan, ListIssueKind.INVALID)
    assert issue.lines == (3,) and detail in issue.detail
    assert [p.page_number for p in plan.files[0].pages] == [8]


def test_excel_page_numbers_and_odd_similarity(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, "47,0"), _row(path, "48.0"),
                            _row(path, 49, "aproximado", "0,89")])
    assert [p.page_number for p in plan.files[0].pages] == [47, 48, 49]
    assert plan.files[0].pages[2].min_similarity is None and plan.issues == ()


def test_approximate_rows_need_the_tolerant_mode(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, 1, modo="exato", termo="MARIA"),
                            _row(path, 2, "aproximado", modo="exato", termo="MARIA")])
    [issue] = _kinds(plan, ListIssueKind.INVALID)
    assert issue.lines == (3,) and "só combina com o modo tolerante" in issue.detail


def test_relative_paths_are_resolved_from_the_list_folder(tmp_path, pdfs):
    plan = _plan(tmp_path, [_row("RH\\2024\\vt.pdf", 8)])
    assert plan.files[0].file.path == pdfs["2024/vt.pdf"].resolve()


def test_repeated_pages_are_merged(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    upper = str(path).upper()
    plan = _plan(tmp_path, [_row(path, 8), _row(upper, 8, "aproximado", "82%", "windows"),
                            _row(path, 8, "aproximado", "90%", "rapidocr")])
    [page] = plan.files[0].pages
    assert (page.lines, page.approximate, page.min_similarity, page.ocr_engine) == (
        (2, 3, 4), True, 82, "windows")  # the engine of the first row that names one
    duplicates = _kinds(plan, ListIssueKind.DUPLICATE)
    assert [i.lines for i in duplicates] == [(3,), (4,)]
    assert all("repete a linha 2" in i.detail for i in duplicates)


def test_several_terms_are_refused_with_counts(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    rows = [_row(path, 1), _row(path, 2), _row(path, 3, termo="joao pereira")]
    with pytest.raises(ListUsageError) as exc:
        _plan(tmp_path, rows)
    assert '"maria jose" (2 linhas) e "joao pereira" (1 linha)' in str(exc.value)
    assert "Separe as linhas em listas diferentes" in str(exc.value)


def test_terms_are_compared_as_the_tolerant_search_does(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, 1, termo="Maria José"),
                            _row(path, 2, termo="maria  jose")])
    assert plan.term == "Maria José" and len(plan.files[0].pages) == 2
    with pytest.raises(ListUsageError, match="mais de um termo"):
        _plan(tmp_path, [_row(path, 1, termo="Maria José", modo="exato"),
                         _row(path, 2, termo="maria jose", modo="exato")])


def test_row_added_by_hand(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, 1), f"maria jose;{path};4;;;;;"])
    page = plan.files[0].pages[1]
    assert (page.page_number, page.approximate, page.ocr_engine) == (4, False, None)
    assert plan.mode is MatchMode.NORMALIZED and plan.issues == ()


# -- T036: --files-only rows and rows not verified by find (US4) -------------------------
def test_whole_pdf_rows(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, "", "aproximado", "88%", "rapidocr"), _row(path, 3)])
    [listed] = plan.files
    assert (listed.whole, listed.whole_lines, listed.whole_approximate, listed.whole_ocr_engine,
            listed.whole_min_similarity, listed.pages) == (True, (2,), True, "rapidocr", 88, ())
    [dup] = _kinds(plan, ListIssueKind.DUPLICATE)
    assert dup.lines == (3,)


def test_rows_not_verified_by_find_are_ignored(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [f"maria jose;{path};;;;;não verificado: protegido por senha;"
                            "tolerante"])
    [issue] = plan.issues
    assert issue.kind is ListIssueKind.IGNORED and issue.lines == (2,)
    assert plan.files == () and plan.term == "lista"


# -- via_ocr names the engine (Session 2026-12-07) ----------------------------------------
def test_each_row_keeps_its_engine(tmp_path, pdfs):
    path = pdfs["2024/vt.pdf"]
    plan = _plan(tmp_path, [_row(path, 1, via="WINDOWS"), _row(path, 2, via="rapidocr"),
                            _row(path, 3, via="não"), _row(path, 4, via="")])
    assert [p.ocr_engine for p in plan.files[0].pages] == ["windows", "rapidocr", None, None]
    assert plan.engines == ("rapidocr", "windows") and plan.needs_ocr and plan.issues == ()
