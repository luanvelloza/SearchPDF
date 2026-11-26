"""Create the manual test tree used by specs/001-extract-pages/quickstart.md.

Usage:  .venv\\Scripts\\python scripts\\make_sample.py C:\\spdf-teste\\RH
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.conftest import _sample_spec  # noqa: E402
from tests.pdf_factory import make_tree  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    target = Path(sys.argv[1])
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
