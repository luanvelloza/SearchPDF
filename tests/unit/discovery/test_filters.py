from pathlib import Path

from spdf.discovery import discover
from tests.pdf_factory import filler, make_text_pdf

FILES = [
    "raiz.pdf",
    "2024/12/folha.pdf",
    "2025/03-Marco/folha.pdf",
    "2025/backup/folha.pdf",
    "2025/BACKUP2/ponto.pdf",
]


def _tree(root: Path) -> Path:
    for rel in FILES:
        make_text_pdf(root / rel, [filler(1)])
    return root


def _found(root: Path, **kw) -> set[str]:
    return {str(f.relative_path).replace("\\", "/") for f in discover(root, **kw)}


def test_no_recursive_only_first_level(tmp_path: Path):
    assert _found(_tree(tmp_path), recursive=False) == {"raiz.pdf"}


def test_include_crosses_separators(tmp_path: Path):
    assert _found(_tree(tmp_path), include=("*2025*",)) == {
        "2025/03-Marco/folha.pdf", "2025/backup/folha.pdf", "2025/BACKUP2/ponto.pdf"}


def test_exclude_is_case_insensitive_and_combines(tmp_path: Path):
    root = _tree(tmp_path)
    assert _found(root, include=("*2025*",), exclude=("*backup*",)) == {"2025/03-Marco/folha.pdf"}


def test_patterns_are_repeatable(tmp_path: Path):
    root = _tree(tmp_path)
    assert _found(root, include=("*2024*", "raiz*")) == {"raiz.pdf", "2024/12/folha.pdf"}
    assert _found(root, exclude=("*backup*", "*2024*")) == {"raiz.pdf", "2025/03-Marco/folha.pdf"}
