import sys
from pathlib import Path

import pypdfium2 as pdfium

from spdf.extraction.ocr.engines.rapidocr import RapidOcrEngine
from spdf.extraction.ocr.render import render_page
from tests.conftest import needs_rapidocr
from tests.pdf_factory import make_scanned_pdf, scanned_receipt


def test_declared_limits():
    engine = RapidOcrEngine()
    assert engine.name == "rapidocr" and engine.api_version == 1
    assert engine.max_workers == 4 and engine.max_dimension is None


def test_not_installed_is_explained(monkeypatch):
    monkeypatch.setitem(sys.modules, "rapidocr", None)  # makes "import rapidocr" fail
    ready, reason = RapidOcrEngine().check()
    assert not ready
    assert reason == 'não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).'


@needs_rapidocr
def test_recognizes_a_scanned_page(tmp_path: Path):
    doc = pdfium.PdfDocument(str(make_scanned_pdf(tmp_path / "s.pdf", [scanned_receipt()])))
    text = RapidOcrEngine().recognize(render_page(doc[0], dpi=300))
    doc.close()
    assert "MARIA JOSÉ DA SILVA" in text or "MARIA JOSE DA SILVA" in text
