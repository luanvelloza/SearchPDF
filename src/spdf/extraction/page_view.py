"""One page drawn for the window, with the boxes of some of its characters (013 research R8, R9).

The file is opened read-only and closed at the end; nothing is written. ``find`` says which
stretches of the page text to box, so this filter does not know the matching.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from spdf.shared import to_extended

MAX_SIDE = 4096  # pixels of the longest side
_DEVICE = 1_000_000  # units of FPDF_PageToDevice, to get fractions of the page

Box = tuple[float, float, float, float]  # x0, y0, x1, y1 in fractions (0 to 1), top left origin


class PageUnreadable(Exception):
    """The page cannot be drawn: password, damaged file, no permission, no such page."""


@dataclass(frozen=True, slots=True)
class ViewImage:
    width: int
    height: int
    rgb: bytes  # 3 bytes per pixel, no padding
    page_count: int
    boxes: tuple[Box, ...] = ()


def _char_index(textpage: pdfium.PdfTextPage, text: str, position: int) -> int:
    """The PDFium character at a position of get_text_range(), which counts UTF-16 units and
    leaves out some characters."""
    units = len(text[:position].encode("utf-16-le", "surrogatepass")) // 2
    return pdfium_c.FPDFText_GetCharIndexFromTextIndex(textpage, units)


def _fraction(page: pdfium.PdfPage, x: float, y: float) -> tuple[float, float]:
    """A point of the paper as a fraction of the page as drawn (crop and rotation applied)."""
    dx, dy = ctypes.c_int(), ctypes.c_int()
    pdfium_c.FPDF_PageToDevice(page, 0, 0, _DEVICE, _DEVICE, 0, x, y, dx, dy)
    return tuple(min(1.0, max(0.0, v.value / _DEVICE)) for v in (dx, dy))


def char_boxes(page: pdfium.PdfPage, textpage: pdfium.PdfTextPage, text: str,
               spans: Iterable[tuple[int, int]]) -> tuple[Box, ...]:
    """The boxes of the stretches of ``text`` (get_text_range()), one per line of each."""
    boxes = []
    for start, end in spans:
        first = _char_index(textpage, text, start)
        last = _char_index(textpage, text, end - 1)
        if first < 0 or last < first:
            continue
        for i in range(textpage.count_rects(first, last - first + 1)):
            left, bottom, right, top = textpage.get_rect(i)
            xa, ya = _fraction(page, left, bottom)
            xb, yb = _fraction(page, right, top)
            box = (min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
            if box[0] < box[2] and box[1] < box[3]:
                boxes.append(box)
    return tuple(boxes)


def render_view(path: Path, page_number: int, width_px: int,
                find: Callable[[str], Iterable[tuple[int, int]]] | None = None) -> ViewImage:
    """Draw a page (1-based) ``width_px`` wide, the longest side limited to MAX_SIDE.

    Raises FileNotFoundError and PageUnreadable.
    """
    try:
        return _render_view(path, page_number, width_px, find)
    except FileNotFoundError:
        raise
    except (OSError, pdfium.PdfiumError) as exc:
        raise PageUnreadable(str(exc)) from exc


def _render_view(path: Path, page_number: int, width_px: int, find: Callable | None) -> ViewImage:
    with open(to_extended(path), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            total = len(doc)
            if not 1 <= page_number <= total:
                raise PageUnreadable(f"página {page_number} de {total}")
            page = doc[page_number - 1]
            try:
                boxes = _boxes(page, find) if find is not None else ()
                width, height, rgb = _draw(page, width_px)
            finally:
                page.close()
        finally:
            doc.close()
    return ViewImage(width, height, rgb, total, boxes)


def _boxes(page: pdfium.PdfPage, find: Callable) -> tuple[Box, ...]:
    textpage = page.get_textpage()
    try:
        text = textpage.get_text_range()
        return char_boxes(page, textpage, text, find(text))
    finally:
        textpage.close()


def _draw(page: pdfium.PdfPage, width_px: int) -> tuple[int, int, bytes]:
    width_pt, height_pt = page.get_size()
    scale = width_px / width_pt
    longest = max(width_pt, height_pt) * scale
    if longest > MAX_SIDE:
        scale *= (MAX_SIDE - 1) / longest  # PDFium rounds up: never above the limit
    bitmap = page.render(scale=scale, force_bitmap_format=pdfium_c.FPDFBitmap_BGR,
                         rev_byteorder=True)
    try:
        width, height, stride = bitmap.width, bitmap.height, bitmap.stride
        raw = bytes(bitmap.buffer)
    finally:
        bitmap.close()
    row = width * 3
    if stride != row:
        raw = b"".join(raw[y * stride: y * stride + row] for y in range(height))
    return width, height, raw
