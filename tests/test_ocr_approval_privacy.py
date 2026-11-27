"""LGPD fitness function: the approval script prints metrics only, never names or text."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import needs_windows_ocr
from tests.pdf_factory import landscape_receipt, make_rotated_scan_pdf, make_scanned_pdf, scanned_receipt

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["Maria José da Silva", "João Carlos Souza"]


def _run(tmp_path: Path, *extra: str) -> str:
    gabarito = tmp_path / "gabarito.csv"
    gabarito.write_text("arquivo;pagina;nome\nponto.pdf;1;Maria José da Silva\n"
                        "girado.pdf;2;João Carlos Souza\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "ocr_approval.py"),
                           str(tmp_path / "pdfs"), str(gabarito), *extra],
                          capture_output=True, text=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout + proc.stderr


@pytest.fixture
def pdfs(tmp_path: Path) -> Path:
    make_scanned_pdf(tmp_path / "pdfs" / "ponto.pdf", [scanned_receipt("MARIA JOSÉ DA SILVA")])
    make_rotated_scan_pdf(tmp_path / "pdfs" / "girado.pdf",
                          [landscape_receipt("ANA PAULA LIMA"), landscape_receipt("JOÃO CARLOS SOUZA")])
    return tmp_path


def _assert_no_personal_data(out: str) -> None:
    lowered = out.casefold()
    for name in NAMES + ["Ana Paula Lima"]:
        for part in name.casefold().split():
            if len(part) > 3:
                assert part not in lowered, f"personal data leaked: {part}"
    assert "recibo" not in lowered and "123.456" not in out and "primavera" not in lowered


@needs_windows_ocr
def test_metrics_only_and_rotation_is_corrected(pdfs: Path):
    before = {p.name for p in pdfs.rglob("*")}
    out = _run(pdfs)
    assert "Orientação: auto" in out and "2 (100%)" in out     # rotated page found too
    _assert_no_personal_data(out)
    assert {p.name for p in pdfs.rglob("*")} - before == {"gabarito.csv"}  # nothing else written


@needs_windows_ocr
def test_diagnostic_mode_prints_numbers_only(pdfs: Path):
    out = _run(pdfs, "--diagnostico", "--rotate", "auto", "--dpi", "300")
    assert "semelhança" in out and "palavras PT" in out and "cw" in out
    _assert_no_personal_data(out)
