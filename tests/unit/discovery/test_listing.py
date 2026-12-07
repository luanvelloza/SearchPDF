"""Reading the find list (specs/010-extract-from-csv, research R3 and R4)."""

from pathlib import Path, PurePath

import pytest

import spdf.discovery.listing as listing
from spdf.discovery import ListFormatError, read_list, stat_listed

HEADER = "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"


def _write(path: Path, text: str, encoding: str = "utf-8-sig") -> Path:
    path.write_bytes(text.encode(encoding))
    return path


# -- T007: the list written by spdf find ------------------------------------------------
def test_find_list_is_read_with_line_numbers(tmp_path):
    lista = _write(tmp_path / "lista.csv", "\r\n".join([
        HEADER,
        r"maria jose;D:\RH\Março\folha.pdf;1;exato;100%;não;ok;tolerante",
        r"maria jose;D:\RH\Abril\ponto.pdf;30;aproximado;89%;rapidocr;ok;tolerante",
        r"maria jose;D:\RH\senha.pdf;;;;;não verificado: protegido por senha;tolerante",
        "",
    ]))
    table = read_list(lista)
    assert (table.encoding, table.delimiter) == ("utf-8-sig", ";")
    assert table.columns == ("termo", "arquivo", "pagina", "tipo", "similaridade", "via_ocr",
                             "situacao", "modo")
    first, second, third = table.rows
    assert (first.line, first.termo, first.arquivo, first.pagina) == (
        2, "maria jose", r"D:\RH\Março\folha.pdf", "1")
    assert (second.line, second.tipo, second.similaridade, second.via_ocr, second.modo) == (
        3, "aproximado", "89%", "rapidocr", "tolerante")
    assert (third.line, third.pagina, third.situacao) == (
        4, "", "não verificado: protegido por senha")


def test_missing_optional_columns_are_none(tmp_path):
    lista = _write(tmp_path / "l.csv", "termo;arquivo;pagina\r\nmaria;D:\\a.pdf;2\r\n")
    [row] = read_list(lista).rows
    assert (row.tipo, row.similaridade, row.via_ocr, row.situacao, row.modo) == (None,) * 5


@pytest.mark.parametrize("content,message", [
    (None, "A lista não existe"),
    ("", "A lista está vazia"),
    ("\r\n;;;\r\n", "A lista está vazia"),
    ("termo;arquivo;tipo\r\nx;y;exato\r\n", "colunas obrigatórias: pagina"),
    ("nome;caminho\r\n", "colunas obrigatórias: termo, arquivo, pagina"),
])
def test_unusable_lists_are_refused(tmp_path, content, message):
    lista = tmp_path / "l.csv"
    if content is not None:
        _write(lista, content)
    with pytest.raises(ListFormatError, match=message):
        read_list(lista)


def test_missing_columns_message_lists_what_was_found(tmp_path):
    lista = _write(tmp_path / "l.csv", "termo;arquivo;tipo\r\n")
    with pytest.raises(ListFormatError) as exc:
        read_list(lista)
    assert "Colunas encontradas: termo, arquivo, tipo" in str(exc.value)
    assert "spdf find" in str(exc.value)


def test_a_folder_is_not_a_list(tmp_path):
    with pytest.raises(ListFormatError, match="precisa ser um arquivo"):
        read_list(tmp_path)


def test_stat_listed(tmp_path, monkeypatch):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 x")
    found = stat_listed(pdf)
    assert found is not None
    assert (found.path, found.relative_path, found.size, found.cloud_only) == (
        pdf, PurePath(pdf), 10, False)
    assert stat_listed(tmp_path / "nao-existe.pdf") is None
    assert stat_listed(tmp_path) is None
    monkeypatch.setattr(listing, "is_cloud_only", lambda attributes: True)
    assert stat_listed(pdf).cloud_only


# -- T028: lists saved again by Excel or edited by hand ----------------------------------
def test_windows_1252_list_from_excel(tmp_path):
    lista = _write(tmp_path / "l.csv",
                   "termo;arquivo;pagina\r\nmaria josé;D:\\RH\\Março\\folha.pdf;1\r\n", "cp1252")
    table = read_list(lista)
    assert table.encoding == "cp1252"
    assert (table.rows[0].termo, table.rows[0].arquivo) == ("maria josé", r"D:\RH\Março\folha.pdf")


def test_utf8_without_bom_is_never_read_as_windows_1252(tmp_path):
    lista = _write(tmp_path / "l.csv", "termo;arquivo;pagina\nmaria josé;D:\\Março\\a.pdf;1\n",
                   "utf-8")
    table = read_list(lista)
    assert table.encoding == "utf-8-sig" and table.rows[0].arquivo == r"D:\Março\a.pdf"


def test_comma_separator_and_quoted_fields(tmp_path):
    lista = _write(tmp_path / "l.csv", 'termo,arquivo,pagina\r\n'
                   '"maria, jose","D:\\RH\\a;b ""x"".pdf",3\r\n')
    table = read_list(lista)
    assert table.delimiter == ","
    assert (table.rows[0].termo, table.rows[0].arquivo) == ("maria, jose", r'D:\RH\a;b "x".pdf')


def test_semicolon_inside_quotes_with_semicolon_separator(tmp_path):
    lista = _write(tmp_path / "l.csv", 'termo;arquivo;pagina\r\nm;"D:\\a;b.pdf";1\r\n')
    assert read_list(lista).rows[0].arquivo == r"D:\a;b.pdf"


def test_columns_by_name_in_any_order_with_accents_and_extras(tmp_path):
    lista = _write(tmp_path / "l.csv",
                   " Página ;observação;ARQUIVO;Termo;Via_OCR\r\n7;conferir;D:\\a.pdf;maria;rapidocr\r\n")
    table = read_list(lista)
    assert table.columns == ("termo", "arquivo", "pagina", "via_ocr")
    [row] = table.rows
    assert (row.termo, row.arquivo, row.pagina, row.via_ocr, row.tipo) == (
        "maria", r"D:\a.pdf", "7", "rapidocr", None)


def test_blank_rows_are_skipped_but_keep_the_numbering(tmp_path):
    lista = _write(tmp_path / "l.csv", "\r\n".join([
        "termo;arquivo;pagina;tipo",
        "m;D:\\a.pdf;1;exato",
        ";;;",
        "",
        "m;D:\\b.pdf;2;exato",
        ";;;;;;;",
    ]))
    rows = read_list(lista).rows
    assert [(r.line, r.arquivo) for r in rows] == [(2, r"D:\a.pdf"), (5, r"D:\b.pdf")]


def test_short_rows_are_padded(tmp_path):
    lista = _write(tmp_path / "l.csv", "termo;arquivo;pagina;tipo\r\nm;D:\\a.pdf\r\n")
    [row] = read_list(lista).rows
    assert (row.pagina, row.tipo) == ("", "")
