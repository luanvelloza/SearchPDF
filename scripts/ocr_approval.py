"""OCR approval test (specs/002-ocr-cache, SC-001) — prints METRICS ONLY.

Usage:
    .venv\\Scripts\\python scripts\\ocr_approval.py <pdf_folder> <gabarito.csv>
        [--rotate auto|cw|ccw|180|none] [--dpi 300] [--diagnostico]

gabarito.csv (UTF-8, ';' separated), one row per page where a person appears:
    arquivo;pagina;nome
    ponto_marco.pdf;2;Maria José da Silva

Every ready OCR engine reads every listed page, with the same automatic orientation as
`spdf e --ocr`. The output contains only counts, percentages and timings: no names, no
recognized text, no images. Nothing is written to disk. Share only these tables (LGPD).

--diagnostico adds one line per gabarito row (numbers only): characters read, known
Portuguese words, chosen orientation, best similarity to the name and whether the first
name and the last name were found.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pypdfium2 as pdfium  # noqa: E402

from spdf.extraction import engine_statuses, load_engine  # noqa: E402
from spdf.extraction.ocr.context import recognize_oriented  # noqa: E402
from spdf.extraction.ocr.orientation import MODES, OrientationChooser  # noqa: E402
from spdf.matching.normalize import normalize  # noqa: E402
from spdf.shared import to_extended  # noqa: E402

ROTATION_LABEL = {rotation: mode for mode, rotation in MODES.items() if rotation is not None}


def _read_gabarito(path: Path) -> list[tuple[str, int, str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [(row["arquivo"].strip(), int(row["pagina"]), row["nome"].strip())
                for row in csv.DictReader(fh, delimiter=";")]


def _similarity(name: str, text: str) -> int:
    """Best similarity (0-100) between the name and any same-length window of the text."""
    n, t = normalize(name), normalize(text)
    if not n:
        return 0
    if n in t:
        return 100
    width = len(n)
    best = 0.0
    for start in range(0, max(1, len(t) - width + 1)):
        best = max(best, SequenceMatcher(None, n, t[start:start + width]).ratio())
    return round(best * 100)


def _evaluate(engine, folder: Path, rows, dpi: int, rotate: str):
    chooser = OrientationChooser(rotate)
    found = exact = failures = 0
    seconds = 0.0
    details = []
    for index, (file_name, page_number, name) in enumerate(rows, 1):
        try:
            with open(to_extended(folder / file_name), "rb") as fh:
                doc = pdfium.PdfDocument(fh)
                try:
                    page = doc[page_number - 1]
                    start = time.perf_counter()
                    result = recognize_oriented(page, engine, dpi, chooser)
                    seconds += time.perf_counter() - start
                    page.close()
                finally:
                    doc.close()
        except Exception:  # noqa: BLE001 - counted, never printed (could contain data)
            failures += 1
            details.append((index, None))
            continue
        text = result.text
        ok = normalize(name) in normalize(text)
        found += ok
        exact += name.casefold() in text.casefold()
        parts = normalize(name).split()
        norm_text = normalize(text)
        details.append((index, {
            "chars": len(text.strip()),
            "score": result.score,
            "rotation": ROTATION_LABEL.get(result.rotation, str(result.rotation)),
            "attempts": result.attempts,
            "similarity": 100 if ok else _similarity(name, text),
            "first": bool(parts) and parts[0] in norm_text,
            "last": bool(parts) and parts[-1] in norm_text,
        }))
    done = max(1, len(rows) - failures)
    summary = {"pages": len(rows), "found": found, "exact": exact, "spp": seconds / done,
               "failures": failures}
    return summary, details


def _pct(n: int, total: int) -> str:
    return f"{n} ({100 * n / total:.0f}%)" if total else "0"


def _yes(value: bool) -> str:
    return "sim" if value else "não"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Teste de aprovação do OCR (só métricas).")
    parser.add_argument("pasta", type=Path)
    parser.add_argument("gabarito", type=Path)
    parser.add_argument("--rotate", default="auto", choices=list(MODES))
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--diagnostico", action="store_true")
    args = parser.parse_args(argv[1:])

    rows = _read_gabarito(args.gabarito)
    if not rows:
        print("O gabarito está vazio.")
        return 2
    ready = [s.name for s in engine_statuses() if s.ready]
    if not ready:
        print("Nenhum motor de OCR pronto. Veja: spdf check-ocr")
        return 1

    print(f"Orientação: {args.rotate} · Resolução: {args.dpi} dpi\n")
    print(f"{'motor':<10}{'páginas':>8}{'encontrados':>14}{'acentos exatos':>16}{'s/página':>10}{'falhas':>8}")
    all_details = {}
    for name in ready:
        summary, details = _evaluate(load_engine(name), args.pasta, rows, args.dpi, args.rotate)
        all_details[name] = details
        print(f"{name:<10}{summary['pages']:>8}{_pct(summary['found'], summary['pages']):>14}"
              f"{_pct(summary['exact'], summary['pages']):>16}{summary['spp']:>10.2f}"
              f"{summary['failures']:>8}")

    if args.diagnostico:
        print(f"\n{'linha':>5}  {'motor':<9}{'caracteres':>11}{'palavras PT':>12}{'orientação':>11}"
              f"{'tentativas':>11}{'semelhança':>11}{'1º nome':>9}{'sobrenome':>10}")
        for name, details in all_details.items():
            for index, d in details:
                if d is None:
                    print(f"{index:>5}  {name:<9}{'falha ao ler a página':>40}")
                    continue
                print(f"{index:>5}  {name:<9}{d['chars']:>11}{d['score']:>12}{d['rotation']:>11}"
                      f"{d['attempts']:>11}{d['similarity']:>10}%{_yes(d['first']):>9}"
                      f"{_yes(d['last']):>10}")
        print("\nLinha = número da linha do gabarito (sem contar o cabeçalho). Semelhança alta (≥ 85%)")
        print("com o nome não encontrado indica erro pequeno de leitura (a busca aproximada resolve).")

    print("\nMeta (SC-001): ≥ 90% de nomes encontrados com o motor padrão (windows).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
