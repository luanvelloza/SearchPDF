"""LGPD fitness function: the approval script prints metrics only, never names or text."""

import os
import subprocess
import sys
from pathlib import Path

from tests.conftest import needs_windows_ocr
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["Maria José da Silva", "João Carlos Souza"]


@needs_windows_ocr
def test_approval_output_has_metrics_and_no_personal_data(tmp_path: Path):
    pdfs = tmp_path / "pdfs"
    make_scanned_pdf(pdfs / "ponto.pdf", [scanned_receipt("MARIA JOSÉ DA SILVA"),
                                          scanned_receipt("JOÃO CARLOS SOUZA")])
    gabarito = tmp_path / "gabarito.csv"
    gabarito.write_text("arquivo;pagina;nome\nponto.pdf;1;Maria José da Silva\n"
                        "ponto.pdf;2;João Carlos Souza\n", encoding="utf-8")
    before = sorted(p.name for p in tmp_path.rglob("*"))
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "ocr_approval.py"), str(pdfs),
                           str(gabarito)], capture_output=True, text=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=300)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out
    assert "windows" in out and "encontrados" in out and "2 (100%)" in out
    lowered = out.casefold()
    for name in NAMES:
        for part in name.casefold().split():
            if len(part) > 3:
                assert part not in lowered, f"personal data leaked: {part}"
    assert "recibo" not in lowered and "123.456" not in out       # no recognized text
    assert sorted(p.name for p in tmp_path.rglob("*")) == before  # nothing written
