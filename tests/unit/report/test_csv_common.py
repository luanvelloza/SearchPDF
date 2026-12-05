"""Shared CSV dialect and unverified items (007 research R6a)."""

from pathlib import Path, PurePath

import pytest

from spdf.report.csv_common import open_spdf_csv, unverified_items
from spdf.shared import FailureReason, FileFailure, OcrPageFailure, RunReport


def test_dialect(tmp_path: Path):
    path = tmp_path / "x.csv"
    with open_spdf_csv(path) as writer:
        writer.writerow(["a;b", 'diz "oi"', "ç"])
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert raw.decode("utf-8-sig") == '"a;b";"diz ""oi""";ç\r\n'
    with pytest.raises(FileExistsError):
        with open_spdf_csv(path):
            pass


def test_unverified_items_sorted_with_reasons():
    report = RunReport(
        failures=(FileFailure(PurePath("b/senha.pdf"), FailureReason.PASSWORD),
                  FileFailure(PurePath("A/z.pdf"), FailureReason.INTERRUPTED)),
        ocr_failures=(OcrPageFailure(PurePath("b/ponto.pdf"), 3, "erro"),),
    )
    assert unverified_items(report) == [
        (PurePath("A/z.pdf"), None, "não verificado: execução interrompida"),
        (PurePath("b/ponto.pdf"), 3, "não verificado: falha no OCR"),
        (PurePath("b/senha.pdf"), None, "não verificado: protegido por senha"),
    ]
