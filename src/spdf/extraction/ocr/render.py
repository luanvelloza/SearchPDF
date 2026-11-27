"""Page -> PageImage for OCR engines, and image coverage for --ocr-force (research R5, R6)."""

from __future__ import annotations

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from spdf.shared import MAX_IMAGE_SIDE, PageImage


def render_page(page: pdfium.PdfPage, dpi: int, max_dimension: int | None = None,
                rotation: int = 0) -> PageImage:
    """Render the page as tightly packed RGBA, rotated clockwise by ``rotation`` degrees.

    The longest side is capped at min(MAX_IMAGE_SIDE, max_dimension); the scale (and the
    effective dpi) is reduced proportionally when needed.
    """
    width_pt, height_pt = page.get_size()
    scale = dpi / 72
    limit = min(MAX_IMAGE_SIDE, max_dimension or MAX_IMAGE_SIDE)
    longest = max(width_pt, height_pt) * scale
    if longest > limit:
        # PDFium rounds dimensions up; keep a 1 px margin so the result never exceeds the limit.
        scale *= (limit - 1) / longest
    bitmap = page.render(scale=scale, rotation=rotation,
                         force_bitmap_format=pdfium_c.FPDFBitmap_BGRA, rev_byteorder=True)
    try:
        width, height, stride = bitmap.width, bitmap.height, bitmap.stride
        raw = bytes(bitmap.buffer)
    finally:
        bitmap.close()
    row = width * 4
    if stride != row:
        raw = b"".join(raw[y * stride: y * stride + row] for y in range(height))
    return PageImage(width=width, height=height, dpi=round(scale * 72), rgba=raw)


def image_coverage(page: pdfium.PdfPage) -> float:
    """Fraction of the page area covered by image objects (0.0 to 1.0)."""
    width_pt, height_pt = page.get_size()
    page_area = width_pt * height_pt
    if page_area <= 0:
        return 0.0
    covered = 0.0
    for obj in page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,)):
        left, bottom, right, top = obj.get_bounds()
        w = max(0.0, min(right, width_pt) - max(left, 0.0))
        h = max(0.0, min(top, height_pt) - max(bottom, 0.0))
        covered += w * h
    return min(1.0, covered / page_area)
