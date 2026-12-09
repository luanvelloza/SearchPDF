import sys
from pathlib import Path

import pypdfium2 as pdfium

from spdf.extraction.ocr.engines import windows as win_module
from spdf.extraction.ocr.engines.windows import WindowsOcrEngine
from spdf.extraction.ocr.render import render_page
from tests.conftest import needs_windows_ocr
from tests.pdf_factory import make_scanned_pdf, scanned_receipt


def test_declared_limits():
    engine = WindowsOcrEngine()
    assert engine.name == "windows" and engine.api_version == 1
    assert engine.max_dimension == 10_000 and engine.max_workers is None


@needs_windows_ocr
def test_recognizes_a_scanned_page(tmp_path: Path):
    doc = pdfium.PdfDocument(str(make_scanned_pdf(tmp_path / "s.pdf", [scanned_receipt()])))
    text = WindowsOcrEngine().recognize(render_page(doc[0], dpi=300, max_dimension=10_000))
    doc.close()
    assert "MARIA JOSÉ DA SILVA" in text or "MARIA JOSE DA SILVA" in text


def test_not_installed_points_to_the_guide(monkeypatch):
    monkeypatch.setitem(sys.modules, "winrt.windows.graphics.imaging", None)  # import fails
    ready, reason = WindowsOcrEngine().check()
    assert not ready
    assert reason == 'não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).'


def test_missing_portuguese_language_is_explained(monkeypatch):
    monkeypatch.setattr(win_module, "_available_languages", lambda: ["en-US"])
    ready, reason = WindowsOcrEngine().check()
    assert not ready
    assert "Português" in reason and "--ocr-engine rapidocr" in reason
