"""OCR approval test (specs/002-ocr-cache, SC-001) — prints METRICS ONLY.

Usage:
    .venv\\Scripts\\python scripts\\ocr_approval.py <pdf_folder> <gabarito.csv>

gabarito.csv (UTF-8, ';' separated), one row per page where a person appears:
    arquivo;pagina;nome
    ponto_marco.pdf;2;Maria José da Silva

Every ready OCR engine reads every listed page. The output contains only counts,
percentages and timings: no names, no recognized text, no images. Nothing is written
to disk. Share only this table (LGPD).
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pypdfium2 as pdfium  # noqa: E402

from spdf.extraction import engine_statuses, load_engine  # noqa: E402
from spdf.extraction.ocr.render import render_page  # noqa: E402
from spdf.matching.normalize import normalize  # noqa: E402
from spdf.shared import to_extended  # noqa: E402


def _read_gabarito(path: Path) -> list[tuple[str, int, str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [(row["arquivo"].strip(), int(row["pagina"]), row["nome"].strip())
                for row in csv.DictReader(fh, delimiter=";")]


def _evaluate(engine, folder: Path, rows) -> dict:
    found = exact = failures = 0
    seconds = 0.0
    for file_name, page_number, name in rows:
        try:
            with open(to_extended(folder / file_name), "rb") as fh:
                doc = pdfium.PdfDocument(fh)
                try:
                    page = doc[page_number - 1]
                    image = render_page(page, 300, engine.max_dimension)
                    page.close()
                finally:
                    doc.close()
            start = time.perf_counter()
            text = engine.recognize(image)
            seconds += time.perf_counter() - start
        except Exception:  # noqa: BLE001 - counted, never printed (could contain data)
            failures += 1
            continue
        found += normalize(name) in normalize(text)
        exact += name.casefold() in text.casefold()
    done = max(1, len(rows) - failures)
    return {"pages": len(rows), "found": found, "exact": exact, "spp": seconds / done,
            "failures": failures}


def _pct(n: int, total: int) -> str:
    return f"{n} ({100 * n / total:.0f}%)" if total else "0"


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    folder, gabarito = Path(argv[1]), Path(argv[2])
    rows = _read_gabarito(gabarito)
    if not rows:
        print("O gabarito está vazio.")
        return 2
    ready = [s.name for s in engine_statuses() if s.ready]
    if not ready:
        print("Nenhum motor de OCR pronto. Veja: spdf check-ocr")
        return 1
    print(f"{'motor':<10}{'páginas':>8}{'encontrados':>14}{'acentos exatos':>16}{'s/página':>10}{'falhas':>8}")
    for name in ready:
        m = _evaluate(load_engine(name), folder, rows)
        print(f"{name:<10}{m['pages']:>8}{_pct(m['found'], m['pages']):>14}"
              f"{_pct(m['exact'], m['pages']):>16}{m['spp']:>10.2f}{m['failures']:>8}")
    print("\nMeta (SC-001): ≥ 90% de nomes encontrados com o motor padrão (windows).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
