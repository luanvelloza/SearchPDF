"""Fuzzy search approval test (specs/003-fuzzy-search, SC-006) — prints METRICS ONLY.

Usage:
    .venv\\Scripts\\python scripts\\fuzzy_approval.py <pdf_folder> <gabarito.csv>
        [--rotate auto|cw|ccw|180|none] [--dpi 300]

Same folder and gabarito.csv as scripts/ocr_approval.py (UTF-8, ';' separated):
    arquivo;pagina;nome
    ponto_marco.pdf;2;Maria José da Silva

Every listed page is read by the default OCR engine (with the automatic orientation of
`spdf e --ocr`). For each name, the page is classified as found exactly, found only by the
fuzzy search (thresholds 80, 85 and 90) or not found. "Outros nomes" counts the pages where
another name of the gabarito, not listed for that page, was found by the fuzzy search:
possible false positives, which `spdf` would put in aproximados\\ for review.

The output contains only counts and percentages: no names, no recognized text, no images.
Nothing is written to disk. Share only this table (LGPD).
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pypdfium2 as pdfium  # noqa: E402

from spdf.extraction import engine_statuses, load_engine  # noqa: E402
from spdf.extraction.ocr.context import recognize_oriented  # noqa: E402
from spdf.extraction.ocr.orientation import MODES, OrientationChooser  # noqa: E402
from spdf.matching import build_fuzzy_matcher, fuzzy_applicable  # noqa: E402
from spdf.matching.normalize import NormalizedText, normalize  # noqa: E402
from spdf.shared import DEFAULT_ENGINE, to_extended  # noqa: E402

THRESHOLDS = (80, 85, 90)


def _read_gabarito(path: Path) -> list[tuple[str, int, str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [(row["arquivo"].strip(), int(row["pagina"]), row["nome"].strip())
                for row in csv.DictReader(fh, delimiter=";")]


def _read_pages(engine, folder: Path, rows, dpi: int, rotate: str) -> dict:
    """OCR text of every listed page (None when the page could not be read)."""
    chooser = OrientationChooser(rotate)
    texts: dict[tuple[str, int], str | None] = {}
    for file_name, page_number, _ in rows:
        key = (file_name, page_number)
        if key in texts:
            continue
        try:
            with open(to_extended(folder / file_name), "rb") as fh:
                doc = pdfium.PdfDocument(fh)
                try:
                    page = doc[page_number - 1]
                    texts[key] = recognize_oriented(page, engine, dpi, chooser).text
                    page.close()
                finally:
                    doc.close()
        except Exception:  # noqa: BLE001 - counted, never printed (could contain data)
            texts[key] = None
    return texts


def _found(name: str, page: NormalizedText, threshold: int) -> str:
    """"exato", "aproximado" or "" (not found)."""
    if normalize(name) in page.norm:
        return "exato"
    if fuzzy_applicable(name) and build_fuzzy_matcher(name, threshold).match(1, page):
        return "aproximado"
    return ""


def _pct(n: int, total: int) -> str:
    return f"{n} ({100 * n / total:.0f}%)" if total else "0"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Teste de aprovação da busca aproximada.")
    parser.add_argument("pasta", type=Path)
    parser.add_argument("gabarito", type=Path)
    parser.add_argument("--rotate", default="auto", choices=list(MODES))
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args(argv[1:])

    rows = _read_gabarito(args.gabarito)
    if not rows:
        print("O gabarito está vazio.")
        return 2
    ready = [s.name for s in engine_statuses() if s.ready]
    if not ready:
        print("Nenhum motor de OCR pronto. Veja: spdf check-ocr")
        return 1
    engine_name = DEFAULT_ENGINE if DEFAULT_ENGINE in ready else ready[0]
    texts = _read_pages(load_engine(engine_name), args.pasta, rows, args.dpi, args.rotate)
    pages = {key: NormalizedText.of(text) for key, text in texts.items() if text is not None}
    failures = sum(text is None for text in texts.values())
    names = sorted({name for _, _, name in rows})
    expected = {}
    for file_name, page_number, name in rows:
        expected.setdefault((file_name, page_number), set()).add(name)

    print(f"Motor: {engine_name} · Orientação: {args.rotate} · Resolução: {args.dpi} dpi")
    print(f"Linhas do gabarito: {len(rows)} · páginas: {len(texts)} · falhas de leitura: {failures}\n")
    print(f"{'limiar':>6}{'exatos':>12}{'aproximados':>14}{'não encontrados':>18}"
          f"{'outros nomes':>15}")
    total = len(rows)
    for threshold in THRESHOLDS:
        exact = approx = missing = others = 0
        for file_name, page_number, name in rows:
            page = pages.get((file_name, page_number))
            result = _found(name, page, threshold) if page is not None else ""
            exact += result == "exato"
            approx += result == "aproximado"
            missing += result == ""
        for key, page in pages.items():
            for name in names:
                if name not in expected[key] and _found(name, page, threshold) == "aproximado":
                    others += 1
        print(f"{threshold:>6}{_pct(exact, total):>12}{_pct(approx, total):>14}"
              f"{_pct(missing, total):>18}{others:>15}")

    print("\nExatos + aproximados = nomes que o spdf encontraria com --ocr --fuzzy.")
    print("Outros nomes = páginas em que outro nome do gabarito apareceu como aproximado")
    print("(possível falso positivo; ficaria em aproximados\\, para revisão).")
    print("Meta (SC-006): aproximados ≥ 80% dos nomes que a busca exata perdeu, no limiar 85.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
