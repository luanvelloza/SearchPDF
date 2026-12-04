"""Create the manual test tree used by the quickstarts.

Usage:  .venv\\Scripts\\python scripts\\make_sample.py C:\\spdf-teste\\RH [--fuzzy]

With --fuzzy, also writes the 003 tree (misread names, connectors, broken spaces, decoys,
CPFs and IDs) under the subfolder "busca-aproximada".
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.conftest import FUZZY_APPROX, FUZZY_TERM, _fuzzy_spec, _sample_spec  # noqa: E402
from tests.pdf_factory import make_tree  # noqa: E402


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--fuzzy"]
    fuzzy = "--fuzzy" in sys.argv[1:]
    if len(args) != 1:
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
