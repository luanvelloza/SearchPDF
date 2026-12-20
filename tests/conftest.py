"""Shared fixtures: sample trees, input-integrity snapshot and a CLI runner."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from spdf.shared.paths import strip_extended, to_extended
from tests.pdf_factory import (
    BAD_LAYER,
    BLANK,
    CORRUPT,
    ENCRYPTED,
    Scanned,
    filler,
    make_tree,
    maria,
    scanned_receipt,
)

LONG_DIR = "/".join(["pasta_com_nome_bem_comprido_para_testar_caminhos_longos"] * 5)


def snapshot(root: Path) -> dict[str, str]:
    """Map every file and folder under ``root`` to its SHA-256 (folders map to '<dir>')."""
    result: dict[str, str] = {}
    base = to_extended(root)
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = os.path.relpath(dirpath, base)
        for d in dirnames:
            result[os.path.normpath(os.path.join(rel_dir, d))] = "<dir>"
        for f in filenames:
            with open(os.path.join(dirpath, f), "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            result[os.path.normpath(os.path.join(rel_dir, f))] = digest
    return result


@dataclass
class Tree:
    root: Path
    expected: dict[str, list[int]]


def _build(tmp_path: Path, spec: dict[str, object]) -> Tree:
    root = tmp_path / "RH"
    root.mkdir()
    return Tree(root=root, expected=make_tree(root, spec))


def _sample_spec() -> dict[str, object]:
    return {
        "2024/11-Novembro/Vale Transporte/vt_nov.pdf": (
            [filler(i) if i != 8 else maria(i) for i in range(1, 11)], [8]),
        "2025/03-Marco/Folha de Pagamento/folha.pdf": (
            [maria(1), filler(2), filler(3), maria(4), filler(5)], [1, 4]),
        "2025/04-Abril/Folha de Pagamento/folha.pdf": (
            [filler(1), filler(2), maria(3)], [3]),
        "2025/03-Marco/Recibo de Ponto/ponto_marco.pdf": (
            [["Recibo de ponto do funcionário Maria", "José, referente a março."],
             ["Recibo de ponto de outra pessoa."]], [1]),
        "2025/03-Marco/Recibo de Ponto/escaneado.pdf": BLANK,
        "2025/backup/folha_antiga.pdf": ([maria(1)], [1]),
        "raiz.pdf": ([maria(1, cpf="987.654.321-00"), filler(2)], [1]),
        f"{LONG_DIR}/longo.pdf": ([filler(1), maria(2)], [2]),
        "2023/senha.pdf": ENCRYPTED,
        "2023/corrompido.pdf": CORRUPT,
        "2023/anotacoes.txt": b"MARIA JOSE em arquivo que nao e PDF",
        "2023/MAIUSCULO.PDF": ([maria(1)], [1]),
        # Scanned (002): found only with --ocr (page 2), and only with --ocr-force (bad layer).
        "2025/03-Marco/Recibo de Ponto/ponto_escaneado.pdf": Scanned(
            [scanned_receipt("JOÃO CARLOS SOUZA"), scanned_receipt()], ocr_hits=[2]),
        "2025/04-Abril/Recibo de Ponto/ponto_ruim.pdf": Scanned(
            [scanned_receipt()], layer_text=BAD_LAYER, ocr_hits=[1]),
    }


def _clean_spec() -> dict[str, object]:
    return {
        "2025/03-Marco/folha.pdf": ([maria(1), filler(2), maria(3)], [1, 3]),
        "2025/04-Abril/folha.pdf": ([filler(1), maria(2)], [2]),
        "2025/04-Abril/ponto.pdf": ([filler(1)], []),
    }


FUZZY_TERM = "maria jose da silva"


def _page(*lines: str) -> list[str]:
    return ["RECIBO DE PAGAMENTO", *lines, "Verba 01  Salário base   R$ 3.100,00"]


def _fuzzy_spec() -> dict[str, object]:
    """Text PDFs for 003 (fuzzy search). Expected pages are the EXACT ones for FUZZY_TERM;
    the approximate ones are in FUZZY_APPROX."""
    return {
        "2025/03-Marco/folha.pdf": (
            [_page("Funcionário: MARIA JOSÉ DA SILVA", "CPF 123.456.789-09"), filler(2),
             _page("Funcionário: MARlA JOSE DA SlLVA")], [1]),
        "2025/04-Abril/Ponto/ponto.pdf": ([_page("Funcionário: Mraia Jose da Silva")], []),
        "2025/05-Maio/Ponto/ponto.pdf": ([_page("Funcionário: MARlA JOSE DA SlLVA")], []),
        "2025/06-Junho/conectivo.pdf": (
            [_page("Funcionário: Maria José Silva"), _page("Funcionário: Maria José de Silva")], []),
        "2025/07-Julho/espacos.pdf": (
            [_page("Funcionário: MariaJose da Silva"), _page("Funcionário: Ma ria Jose da Silva")],
            []),
        "2025/08-Agosto/outras.pdf": (
            [_page("Funcionário: MARIA JOSE DA SOUZA"), _page("Funcionário: Maria Josefa Lima")],
            []),
        "2025/09-Setembro/isca.pdf": (
            [_page("Dependente: MARIA JOSEFA DA SILVA", "Funcionário: MARlA JOSE DA SlLVA")], []),
        "2025/10-Outubro/cpf.pdf": ([_page("CPF 123.456.789-09"), _page("CPF 123.456.789-08")], []),
        "2025/11-Novembro/matricula.pdf": (
            [_page("Funcionário: MARlA JOSE 4471"), _page("Funcionário: MARIA JOSE 4472")], []),
    }


# Pages found only approximately for FUZZY_TERM with the default threshold (85).
FUZZY_APPROX = {
    "2025/03-Marco/folha.pdf": [3],
    "2025/04-Abril/Ponto/ponto.pdf": [1],
    "2025/05-Maio/Ponto/ponto.pdf": [1],
    "2025/06-Junho/conectivo.pdf": [1, 2],
    "2025/07-Julho/espacos.pdf": [1, 2],
    "2025/09-Setembro/isca.pdf": [1],
}


@pytest.fixture
def fuzzy_tree(tmp_path: Path):
    """Text PDFs with misread names, connectors, broken spaces, decoys, CPFs and IDs (003).

    Integrity of the input is checked on teardown.
    """
    tree = _build(tmp_path, _fuzzy_spec())
    before = snapshot(tree.root)
    yield tree
    assert snapshot(tree.root) == before, "a pasta de entrada foi alterada (Princípio I)"


@pytest.fixture
def sample_tree(tmp_path: Path):
    """RH-like tree with matches, a line-broken name, repeated names, a blank PDF,
    an encrypted and a corrupt PDF, a backup folder, a long path and a non-PDF file.

    The input integrity check (SC-001) runs on teardown.
    """
    tree = _build(tmp_path, _sample_spec())
    before = snapshot(tree.root)
    yield tree
    assert snapshot(tree.root) == before, "a pasta de entrada foi alterada (Princípio I)"


@pytest.fixture
def clean_tree(tmp_path: Path):
    """Small tree with no failures (exit codes 0/1). Integrity checked on teardown."""
    tree = _build(tmp_path, _clean_spec())
    before = snapshot(tree.root)
    yield tree
    assert snapshot(tree.root) == before, "a pasta de entrada foi alterada (Princípio I)"


@dataclass
class RunResult:
    code: int
    stdout: str
    stderr: str


@pytest.fixture(autouse=True)
def isolated_ocr_cache(tmp_path_factory, monkeypatch):
    """Every test uses its own OCR cache folder, never the user's real cache."""
    cache_dir = tmp_path_factory.mktemp("ocr-cache")
    monkeypatch.setenv("SPDF_CACHE_DIR", str(cache_dir))
    return cache_dir


@pytest.fixture(autouse=True)
def isolated_config(tmp_path_factory, monkeypatch):
    """Every test uses its own, empty configuration folder, never the user's real one
    (specs/009-config, research R10). The run_spdf subprocess inherits it via os.environ."""
    config_dir = tmp_path_factory.mktemp("config")
    monkeypatch.setenv("SPDF_CONFIG_DIR", str(config_dir))
    return config_dir


@pytest.fixture(autouse=True)
def isolated_window(tmp_path_factory, monkeypatch):
    """Every test uses its own folder for the data of the window, never the user's real one:
    the terminal also converts the history of older versions (014)."""
    folder = tmp_path_factory.mktemp("window") / "janela"
    monkeypatch.setenv("SPDF_GUI_DIR", str(folder))
    return folder


KEEPS_TEXT = 'keep_text = "yes"  # keeps_text'  # what write_config keeps


def _with_keep(text: str) -> str:
    """``text`` (a config.toml) with KEEPS_TEXT in its [ocr] table."""
    if "[ocr]\n" in text:
        return text.replace("[ocr]\n", f"[ocr]\n{KEEPS_TEXT}\n", 1)
    return f"[ocr]\n{KEEPS_TEXT}\n" + text


@pytest.fixture
def write_config(isolated_config):
    """Write a hand-edited config.toml into the isolated configuration folder."""

    def _write(text: str) -> Path:
        path = isolated_config / "config.toml"
        kept = path.exists() and KEEPS_TEXT in path.read_text(encoding="utf-8")
        if kept and "keep_text" not in text:  # keeps_text stays, in the [ocr] of the new text
            text = _with_keep(text)
        path.write_text(text, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def keeps_text(isolated_config):
    """The person answered "Guardar" (ocr.keep_text = yes, 014): without it, the text read is
    not kept, as for someone who has not chosen yet. For the tests about the text kept."""
    path = isolated_config / "config.toml"
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(_with_keep(old), encoding="utf-8")
    return path


@pytest.fixture
def executable_edition(tmp_path_factory, monkeypatch):
    """Simulate the executable (005, research R9): an edition.json with only the Windows engine,
    pointed to by SPDF_EDITION_FILE. The run_spdf subprocess inherits it via os.environ."""
    import json

    from spdf.shared import current_edition

    path = tmp_path_factory.mktemp("edition") / "edition.json"
    path.write_text(json.dumps({"name": "executável", "engines": ["windows"]}), encoding="utf-8")
    monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
    current_edition.cache_clear()
    yield path
    current_edition.cache_clear()


def windows_ocr_ready() -> bool:
    try:
        from spdf.extraction.ocr.engines.windows import WindowsOcrEngine
    except Exception:  # noqa: BLE001
        return False
    return WindowsOcrEngine().check()[0]


def rapidocr_ready() -> bool:
    try:
        from spdf.extraction.ocr.engines.rapidocr import RapidOcrEngine
    except Exception:  # noqa: BLE001
        return False
    return RapidOcrEngine().check()[0]


needs_windows_ocr = pytest.mark.skipif(not windows_ocr_ready(), reason="OCR do Windows (pt-BR) indisponível")
needs_rapidocr = pytest.mark.skipif(not rapidocr_ready(), reason="rapidocr não instalado")


@pytest.fixture
def ocr_tree(tmp_path: Path):
    """Text PDF + scanned PDF (name on page 2) + scanned page with a bad text layer.

    Integrity of the input is checked on teardown.
    """
    from tests.pdf_factory import BAD_LAYER, make_scanned_pdf, make_text_pdf, scanned_receipt

    root = tmp_path / "RH"
    make_text_pdf(root / "2025/03-Marco/Folha/folha.pdf", [maria(1), filler(2)])
    make_scanned_pdf(root / "2025/03-Marco/Ponto/ponto_marco.pdf",
                     [scanned_receipt("JOÃO CARLOS SOUZA"), scanned_receipt()])
    make_scanned_pdf(root / "2025/04-Abril/Ponto/ponto_ruim.pdf", [scanned_receipt()],
                     layer_text=BAD_LAYER)
    tree = Tree(root=root, expected={})
    before = snapshot(root)
    yield tree
    assert snapshot(root) == before, "a pasta de entrada foi alterada (Princípio I)"


@pytest.fixture
def run_spdf():
    """Run ``python -m spdf`` in a subprocess and capture its output."""

    def _run(*args: str, cwd: Path | None = None) -> RunResult:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="200")
        proc = subprocess.run(
            [sys.executable, "-m", "spdf", *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=300,
        )
        return RunResult(proc.returncode, proc.stdout, proc.stderr)

    return _run


def run_dirs(output: Path) -> list[Path]:
    """Run folders created by spdf under ``output``."""
    if not output.exists():
        return []
    return sorted(p for p in output.iterdir() if p.is_dir() and p.name.startswith("spdf_"))


def page_texts(pdf: Path) -> list[str]:
    """Texts of every page of a generated PDF (used to check which pages were copied)."""
    import pypdfium2 as pdfium

    with open(to_extended(pdf), "rb") as fh:
        doc = pdfium.PdfDocument(fh)
        try:
            texts = []
            for i in range(len(doc)):
                page = doc[i]
                tp = page.get_textpage()
                texts.append(tp.get_text_bounded())
                tp.close()
                page.close()
            return texts
        finally:
            doc.close()


__all__ = ["page_texts", "run_dirs", "snapshot", "strip_extended"]
