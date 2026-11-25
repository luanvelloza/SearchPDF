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
        if content == BLANK:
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
