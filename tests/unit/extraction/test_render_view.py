"""Drawing one page for the window, with the boxes of some characters (013 research R8, R9)."""

from __future__ import annotations

import io

import pypdfium2 as pdfium
import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from spdf.extraction import PageUnreadable, render_view
from tests.conftest import snapshot
from tests.pdf_factory import make_encrypted_pdf, make_text_pdf


@pytest.fixture
def pdf(tmp_path):
    return make_text_pdf(tmp_path / "RH" / "folha.pdf",
                         [["primeira"], ["abc MARIA JOSE xyz", "MARIA", "JOSE"]])


def _rotated(tmp_path, angle: int, crop: bool = False):
    """The word ALVO near the top left corner of the paper, on a rotated page."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 30)
    c.drawString(60, 780, "ALVO")
    c.showPage()
    c.save()
    doc = pdfium.PdfDocument(buf.getvalue())  # reportlab swaps the paper with the rotation
    page = doc[0]
    page.set_rotation(angle)
    if crop:
        page.set_cropbox(50, 400, 350, 820)
    path = tmp_path / f"girada{angle}.pdf"
    doc.save(path)
    doc.close()
    return path


def _dark(view, box) -> tuple[float, float]:
    """Share of dark pixels inside the box and in the whole image."""
    x0, y0, x1, y1 = (round(v * s) for v, s in zip(box, (view.width, view.height) * 2))

    def share(xs, ys):
        pixels = [view.rgb[(y * view.width + x) * 3] < 128 for y in ys for x in xs]
        return sum(pixels)

    inside = share(range(x0, x1), range(y0, y1))
    return inside, share(range(0, view.width), range(0, view.height))


def test_the_page_in_the_width_asked(pdf):
    view = render_view(pdf, 2, 800)
    assert view.width in (800, 801) and view.page_count == 2 and view.boxes == ()
    assert len(view.rgb) == view.width * view.height * 3
    assert abs(view.height / view.width - A4[1] / A4[0]) < 0.01


def test_the_longest_side_has_a_limit(pdf):
    view = render_view(pdf, 1, 4096)
    assert max(view.width, view.height) <= 4096 and view.height > 4000


def test_boxes_of_a_stretch_one_per_line(pdf):
    asked = []

    def stretch(text):
        asked.append(text)
        start = text.index("MARIA")
        second = text.index("MARIA", start + 1)
        return [(start, start + len("MARIA JOSE")), (second, len(text))]

    view = render_view(pdf, 2, 800, stretch)
    assert "abc MARIA JOSE xyz" in asked[0]
    assert len(view.boxes) == 3  # the second stretch takes two lines
    first, second, third = view.boxes
    assert all(0 <= v <= 1 for box in view.boxes for v in box)
    assert all(x0 < x1 and y0 < y1 for x0, y0, x1, y1 in view.boxes)
    assert first[0] > 50 / A4[0] and second[0] == pytest.approx(50 / A4[0], abs=0.01)
    assert first[1] < second[1] < third[1]  # top to bottom
    inside, _ = _dark(view, first)
    assert inside > 0


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("crop", [False, True], ids=["whole", "crop"])
def test_boxes_follow_the_rotation(tmp_path, angle, crop):
    view = render_view(_rotated(tmp_path, angle, crop), 1, 600, lambda text: [(0, 4)])
    [box] = view.boxes
    inside, total = _dark(view, box)
    assert total > 0 and inside > 0.9 * total  # every letter drawn is in the box
    assert (box[2] - box[0]) * (box[3] - box[1]) < 0.2


def test_nothing_found_gives_no_boxes(pdf):
    assert render_view(pdf, 1, 400, lambda text: []).boxes == ()


def test_unusable_files(tmp_path, pdf):
    with pytest.raises(FileNotFoundError):
        render_view(tmp_path / "sumiu.pdf", 1, 400)
    with pytest.raises(PageUnreadable):
        render_view(make_encrypted_pdf(tmp_path / "senha.pdf"), 1, 400)
    with pytest.raises(PageUnreadable):
        render_view(pdf, 3, 400)


def test_the_file_is_only_read(pdf):
    before = snapshot(pdf.parent)
    render_view(pdf, 2, 500, lambda text: [(0, 3)])
    assert snapshot(pdf.parent) == before
    pdf.rename(pdf.with_name("solto.pdf"))  # closed: Windows lets it be renamed
