"""Rows in memory give the same ListRow as the CSV with the same rows (013 research R7)."""

import pytest

from spdf.discovery import read_list, table_from_rows
from spdf.report.csv_common import open_spdf_csv

COLUMNS = ("termo", "arquivo", "pagina", "tipo", "similaridade", "via_ocr", "situacao", "modo")


def _both(tmp_path, rows):
    path = tmp_path / "lista.csv"
    with open_spdf_csv(path) as writer:
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    return table_from_rows(rows, tmp_path), read_list(path)


@pytest.mark.parametrize("rows", [
    [],
    [["maria jose", r"D:\RH\Março\folha.pdf", 1, "exato", "100%", "não", "ok", "tolerante"],
     ["maria jose", r"D:\RH\Abril\ponto.pdf", 30, "aproximado", "89%", "rapidocr", "ok",
      "tolerante"]],
    [["  Maria; \"José\" ", r" D:\RH\a;b.pdf ", "", "exato", "100%", "não", "ok", "exato"],
     ["", "", "", "", "", "", "", ""],
     ["   ", r"D:\RH\c.pdf", " 7 ", "", "", "", "", ""]],
], ids=["empty", "find-rows", "spaces-quotes-blank"])
def test_same_rows_as_the_csv(tmp_path, rows):
    memory, disk = _both(tmp_path, rows)
    assert memory.rows == disk.rows
    assert (memory.columns, memory.encoding, memory.delimiter) == (
        disk.columns, disk.encoding, disk.delimiter)
    assert memory.path.parent == disk.path.parent  # relative paths start there


def test_nothing_is_written(tmp_path):
    table_from_rows([["maria", r"D:\a.pdf", 1, "exato", "100%", "não", "ok", "tolerante"]],
                    tmp_path)
    assert list(tmp_path.iterdir()) == []
