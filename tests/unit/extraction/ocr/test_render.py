from pathlib import Path

import pypdfium2 as pdfium
from reportlab.pdfgen import canvas

from spdf.extraction.ocr.render import image_coverage, render_page
from spdf.shared import MAX_IMAGE_SIDE
from tests.pdf_factory import filler, make_scanned_pdf, make_text_pdf, scanned_receipt


def _page(path: Path):
    doc = pdfium.PdfDocument(str(path))
    return doc, doc[0]


def test_dimensions_follow_dpi_and_rgba_is_packed(tmp_path: Path):
    doc, page = _page(make_text_pdf(tmp_path / "a.pdf", [filler(1)]))
    img = render_page(page, dpi=150)
    w_pt, h_pt = page.get_size()
    assert abs(img.width - round(w_pt * 150 / 72)) <= 1
    assert abs(img.height - round(h_pt * 150 / 72)) <= 1
    assert len(img.rgba) == img.width * img.height * 4
    assert img.dpi == 150
    doc.close()


def test_engine_max_dimension_reduces_scale(tmp_path: Path):
    doc, page = _page(make_text_pdf(tmp_path / "a.pdf", [filler(1)]))
    img = render_page(page, dpi=300, max_dimension=1000)
    assert max(img.width, img.height) <= 1000
    assert img.dpi < 300
    doc.close()


def test_global_cap_applies_to_huge_pages_without_engine_limit(tmp_path: Path):
    path = tmp_path / "a0.pdf"
    c = canvas.Canvas(str(path), pagesize=(2384, 3370))  # A0 in points
    c.drawString(100, 100, "planta"); c.showPage(); c.save()
    doc, page = _page(path)
    img = render_page(page, dpi=300, max_dimension=None)
    assert max(img.width, img.height) <= MAX_IMAGE_SIDE
    doc.close()


def test_image_coverage(tmp_path: Path):
    doc, page = _page(make_scanned_pdf(tmp_path / "s.pdf", [scanned_receipt()]))
    assert image_coverage(page) >= 0.8
    doc.close()
    doc, page = _page(make_text_pdf(tmp_path / "t.pdf", [filler(1)]))
    assert image_coverage(page) == 0.0
    doc.close()
