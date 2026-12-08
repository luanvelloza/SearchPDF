"""Create the manual test tree used by the quickstarts.

Usage:  .venv\\Scripts\\python scripts\\make_sample.py C:\\spdf-teste\\RH [--fuzzy] [--scanned N]

With --fuzzy, also writes the 003 tree (misread names, connectors, broken spaces, decoys,
CPFs and IDs) under the subfolder "busca-aproximada".

With --scanned N, also writes N scanned pages (no text layer) spread over several PDFs under
the subfolder "escaneados", for the OCR cache prefill of 011 (quickstart and benchmark).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.conftest import FUZZY_APPROX, FUZZY_TERM, _fuzzy_spec, _sample_spec  # noqa: E402
from tests.pdf_factory import make_scanned_pdf, make_tree, scanned_receipt  # noqa: E402

SCANNED_PER_PDF = 10
NAMES = ("MARIA JOSÉ DA SILVA", "JOÃO PEREIRA", "ANA CAROLINA SOUZA", "PEDRO HENRIQUE LIMA",
         "LUCIANA MARTINS", "CARLOS EDUARDO ROCHA", "FERNANDA OLIVEIRA")


def make_scanned(root: Path, total: int) -> list[Path]:
    """``total`` scanned pages, at most SCANNED_PER_PDF per PDF, names cycling over NAMES."""
    paths: list[Path] = []
    done = 0
    while done < total:
        count = min(SCANNED_PER_PDF, total - done)
        pages = [scanned_receipt(NAMES[(done + i) % len(NAMES)]) for i in range(count)]
        root.mkdir(parents=True, exist_ok=True)
        paths.append(make_scanned_pdf(root / f"lote_{len(paths) + 1:03d}.pdf", pages))
        done += count
    return paths


def main() -> int:
    argv = sys.argv[1:]
    fuzzy = "--fuzzy" in argv
    scanned = 0
    if "--scanned" in argv:
        at = argv.index("--scanned")
        try:
            scanned = int(argv[at + 1])
        except (IndexError, ValueError):
            print("--scanned precisa de um número de páginas, por exemplo: --scanned 60")
            return 2
        del argv[at:at + 2]
    args = [a for a in argv if a != "--fuzzy"]
    if len(args) != 1 or scanned < 0:
        print(__doc__)
        return 2
    target = Path(args[0])
    if target.exists() and any(target.iterdir()):
        print(f"A pasta {target} já existe e não está vazia; escolha outra.")
        return 2
    expected = make_tree(target, _sample_spec())
    print(f"Massa de teste criada em {target}\n")
    print("Páginas esperadas para \"maria jose\":")
    for rel, pages in sorted(expected.items()):
        print(f"  {rel}: {', '.join(map(str, pages))}")
    print("\nCom --ocr, também: 2025\\03-Marco\\Recibo de Ponto\\ponto_escaneado.pdf: 2")
    print("Com --ocr --ocr-force, também: 2025\\04-Abril\\Recibo de Ponto\\ponto_ruim.pdf: 1")
    print("\nTambém contém: 1 PDF sem texto, 1 com senha, 1 corrompido, 1 arquivo .txt,")
    print("uma pasta 'backup', dois 'folha.pdf' em pastas diferentes, um caminho > 260 caracteres,")
    print("um PDF escaneado e uma página escaneada com camada de texto ruim.")
    if fuzzy:
        fuzzy_root = target / "busca-aproximada"
        exact = make_tree(fuzzy_root, _fuzzy_spec())
        print(f"\nBusca aproximada (003) em {fuzzy_root}, termo \"{FUZZY_TERM}\":")
        for rel, pages in sorted(exact.items()):
            print(f"  exata      {rel}: {', '.join(map(str, pages))}")
        for rel, pages in sorted(FUZZY_APPROX.items()):
            print(f"  aproximada {rel}: {', '.join(map(str, pages))}")
        print("  Fora: MARIA JOSE DA SOUZA, Maria Josefa (outras pessoas).")
    if scanned:
        scanned_root = target / "escaneados"
        files = make_scanned(scanned_root, scanned)
        print(f"\nPáginas escaneadas (011) em {scanned_root}: {scanned} páginas em {len(files)} PDFs,")
        print("sem camada de texto (todas passam pelo OCR).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
