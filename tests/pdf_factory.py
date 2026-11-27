"""Builds PDF fixtures for tests and for scripts/make_sample.py (uses reportlab, dev-only)."""

from __future__ import annotations

import io
import os
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from spdf.shared.paths import to_extended

# A page is a list of text lines. These markers build special files.
BLANK = "<blank>"          # pages with drawings only, no text layer
ENCRYPTED = "<encrypted>"  # password-protected PDF
CORRUPT = "<corrupt>"      # truncated, unreadable PDF


def _write_bytes(path: Path, data: bytes) -> None:
    os.makedirs(to_extended(path.parent), exist_ok=True)
    with open(to_extended(path), "wb") as fh:
        fh.write(data)


def _render(pages: list[list[str]], *, encrypt: str | None = None) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, encrypt=encrypt)
    for lines in pages:
        y = 800
        for line in lines:
            c.drawString(50, y, line)
            y -= 18
        c.showPage()
    c.save()
    return buf.getvalue()


def make_text_pdf(path: Path, pages: list[list[str]]) -> Path:
    """PDF whose pages contain the given lines (accents supported)."""
    _write_bytes(path, _render(pages))
    return path


def make_blank_pdf(path: Path, n: int = 1) -> Path:
    """PDF with ``n`` pages that have no text layer."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for _ in range(n):
        c.rect(50, 50, 400, 600, fill=1)
        c.showPage()
    c.save()
    _write_bytes(path, buf.getvalue())
    return path


def make_encrypted_pdf(path: Path, password: str = "segredo") -> Path:
    _write_bytes(path, _render([["Conteúdo protegido MARIA JOSÉ"]], encrypt=password))
    return path


def make_corrupt_pdf(path: Path) -> Path:
    data = _render([["MARIA JOSÉ DA SILVA"] * 30] * 20)
    _write_bytes(path, data[:5000])
    return path


class Scanned:
    """A make_tree entry for a scanned PDF (found only with --ocr; not in ``expected``)."""

    def __init__(self, pages: list[list[str]], layer_text: str | None = None,
                 ocr_hits: list[int] | None = None) -> None:
        self.pages = pages
        self.layer_text = layer_text
        self.ocr_hits = ocr_hits or []


def make_tree(root: Path, spec: dict[str, object]) -> dict[str, list[int]]:
    """Create files under ``root`` from ``spec`` and return the expected matching pages.

    ``spec`` maps a relative path to one of:
      * a list of pages (each page a list of lines) plus, optionally, the expected
        matching pages, as ``(pages, [1, 3])``;
      * ``BLANK``, ``ENCRYPTED`` or ``CORRUPT``;
      * ``bytes`` (written as-is, for non-PDF files).
    """
    expected: dict[str, list[int]] = {}
    for rel, content in spec.items():
        path = root / rel
        if isinstance(content, Scanned):
            make_scanned_pdf(path, content.pages, layer_text=content.layer_text)
        elif content == BLANK:
            make_blank_pdf(path, 2)
        elif content == ENCRYPTED:
            make_encrypted_pdf(path)
        elif content == CORRUPT:
            make_corrupt_pdf(path)
        elif isinstance(content, bytes):
            _write_bytes(path, content)
        else:
            pages, hits = content  # type: ignore[misc]
            make_text_pdf(path, pages)
            if hits:
                expected[rel] = list(hits)
    return expected


def _scan_image(lines: list[str], seed: int):
    """Render lines at 300 dpi and degrade them like a scanner (needs pillow, a dev dependency)."""
    import random

    import pypdfium2 as pdfium
    from PIL import ImageFilter

    pdf = pdfium.PdfDocument(_render([lines]))
    try:
        img = pdf[0].render(scale=300 / 72).to_pil().convert("L")
    finally:
        pdf.close()
    rnd = random.Random(seed)
    img = img.rotate(rnd.uniform(-1.0, 1.0), expand=False, fillcolor=255)
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    px = img.load()
    for _ in range(15000):
        px[rnd.randrange(img.width), rnd.randrange(img.height)] = rnd.choice((0, 255))
    return img.convert("RGB")


def make_scanned_pdf(path: Path, pages: list[list[str]], layer_text: str | None = None) -> Path:
    """PDF whose pages are images of the given lines (no text layer).

    With ``layer_text``, each page also gets a small, real text layer (e.g. bad scanner OCR
    that does not contain the name), so it has text but is mostly an image.
    """
    from reportlab.lib.utils import ImageReader

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for i, lines in enumerate(pages):
        img = _scan_image(lines, seed=i)
        png = io.BytesIO()
        img.save(png, "PNG")
        c.drawImage(ImageReader(io.BytesIO(png.getvalue())), 0, 0, *A4)
        if layer_text:
            c.setFont("Helvetica", 6)
            c.drawString(20, 12, layer_text)
        c.showPage()
    c.save()
    _write_bytes(path, buf.getvalue())
    return path


def make_rotated_scan_pdf(path: Path, pages: list[list[str]], direction: str = "cw") -> Path:
    """Portrait scan of a LANDSCAPE form whose content is rotated 90° inside the page.

    direction="cw": the top of the form is on the right side of the sheet (the case seen in
    the real archive); "ccw": on the left side.
    """
    import random

    import pypdfium2 as pdfium
    from PIL import ImageFilter
    from reportlab.lib.pagesizes import landscape
    from reportlab.lib.utils import ImageReader

    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=A4)
    for i, lines in enumerate(pages):
        buf = io.BytesIO()
        form = canvas.Canvas(buf, pagesize=landscape(A4))
        y = 540
        for line in lines:
            form.setFont("Helvetica", 14)
            form.drawString(50, y, line)
            y -= 28
        form.showPage()
        form.save()
        pdf = pdfium.PdfDocument(buf.getvalue())
        try:
            img = pdf[0].render(scale=300 / 72).to_pil().convert("L")
        finally:
            pdf.close()
        img = img.rotate(-90 if direction == "cw" else 90, expand=True)  # PIL: negative = clockwise
        rnd = random.Random(i)
        img = img.rotate(rnd.uniform(-0.8, 0.8), fillcolor=255).filter(ImageFilter.GaussianBlur(0.6))
        png = io.BytesIO()
        img.convert("RGB").save(png, "PNG")
        c.drawImage(ImageReader(io.BytesIO(png.getvalue())), 0, 0, *A4)
        c.showPage()
    c.save()
    _write_bytes(path, out.getvalue())
    return path


def landscape_receipt(name: str = "MARIA JOSÉ DA SILVA") -> list[str]:
    """Lines of a landscape payment receipt, like the real archive."""
    return [
        "RECIBO DE PAGAMENTO - CONDOMÍNIO RESIDENCIAL JARDIM",
        f"Colaborador: {name}",
        "Condomínio: Edifício Primavera - Bloco B",
        "Função: Porteiro   Período: 03/2025",
        "Salário base   R$ 1.850,00   Adicional noturno   R$ 210,00",
    ]


def scanned_receipt(name: str = "MARIA JOSÉ DA SILVA") -> list[str]:
    """Lines of a typical scanned time-sheet receipt."""
    return [
        "RECIBO DE PONTO - MARÇO/2025",
        f"Funcionário: {name}",
        "CPF: 123.456.789-00",
        "Período: 01/03/2025 a 31/03/2025",
        "Assinatura do empregado: ____________",
    ]


BAD_LAYER = "digitalizado pelo scanner xyz em 01/03/2025 lote 0042 pagina 0001 qualidade ruim"


def filler(i: int) -> list[str]:
    """A generic page about some other employee."""
    return [
        f"FOLHA DE PAGAMENTO - Página {i}",
        f"Nome: FUNCIONÁRIO NÚMERO {i}",
        "CPF: 000.000.000-00   Cargo: Auxiliar Administrativo",
        "Verba 01  Salário base   R$ 2.500,00",
    ]


def maria(i: int, cpf: str = "123.456.789-00") -> list[str]:
    """A page about the target employee."""
    return [
        f"FOLHA DE PAGAMENTO - Página {i}",
        "Nome: MARIA JOSÉ DA SILVA",
        f"CPF: {cpf}   Cargo: Analista",
        "Verba 01  Salário base   R$ 3.100,00",
    ]
