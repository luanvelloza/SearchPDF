import os
from pathlib import Path, PurePath

import pytest

from spdf.extraction import classify_failure, iter_page_texts
from spdf.shared import FailureReason, PdfFile
from tests.pdf_factory import make_blank_pdf, make_corrupt_pdf, make_encrypted_pdf, make_text_pdf


def _pdf(path: Path, cloud_only: bool = False) -> PdfFile:
    return PdfFile(path=path, relative_path=PurePath(path.name), size=0, cloud_only=cloud_only)


def _failure(pdf: PdfFile):
    with pytest.raises(Exception) as info:
        list(iter_page_texts(pdf))
    return classify_failure(info.value, pdf)


def test_pages_are_one_based_and_keep_accents(tmp_path: Path):
    p = make_text_pdf(tmp_path / "a.pdf", [["Página um"], ["MARIA JOSÉ, março"]])
    pages = list(iter_page_texts(_pdf(p)))
    assert [pg.page_number for pg in pages] == [1, 2]
    assert "MARIA JOSÉ, março" in pages[1].text


def test_page_without_text_layer_is_empty(tmp_path: Path):
    p = make_blank_pdf(tmp_path / "b.pdf", 2)
    assert [pg.text.strip() for pg in iter_page_texts(_pdf(p))] == ["", ""]


def test_password_protected(tmp_path: Path):
    f = _failure(_pdf(make_encrypted_pdf(tmp_path / "s.pdf")))
    assert f.reason is FailureReason.PASSWORD
    assert f.relative_path == PurePath("s.pdf")


def test_corrupt(tmp_path: Path):
    assert _failure(_pdf(make_corrupt_pdf(tmp_path / "c.pdf"))).reason is FailureReason.CORRUPT


def test_os_error_on_cloud_file_is_download_failure(tmp_path: Path):
    missing = _pdf(tmp_path / "sumiu.pdf", cloud_only=True)
    assert _failure(missing).reason is FailureReason.CLOUD_DOWNLOAD
    assert _failure(_pdf(tmp_path / "sumiu.pdf")).reason is FailureReason.READ_ERROR


def test_handles_are_closed_after_reading(tmp_path: Path):
    p = make_text_pdf(tmp_path / "a.pdf", [["x"], ["y"]])
    list(iter_page_texts(_pdf(p)))
    os.rename(p, tmp_path / "renomeado.pdf")  # fails on Windows if a handle is still open
