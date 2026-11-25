from datetime import datetime
from pathlib import Path, PurePath

from spdf.export import Exporter
from spdf.shared import ExtractOptions, FileResult, InputGuard, Match, MatchMode, PdfFile
from tests.conftest import page_texts
from tests.pdf_factory import filler, maria, make_text_pdf


def _exporter(tmp_path: Path, mode: MatchMode = MatchMode.NORMALIZED) -> Exporter:
    opts = ExtractOptions(
        target="maria jose" if mode is not MatchMode.REGEX else r"\d+",
        input_dir=tmp_path / "RH",
        output_dir=tmp_path / "saida",
        started_at=datetime(2026, 11, 25, 9, 30),
        mode=mode,
        per_page=True,
    )
    return Exporter(opts, InputGuard(opts.input_dir))


def _result(tmp_path: Path, rel: str, pages: list[int]) -> FileResult:
    path = tmp_path / "RH" / rel
    make_text_pdf(path, [maria(i) if i in pages else filler(i) for i in range(1, 6)])
    return FileResult(PdfFile(path, PurePath(rel), 1), 5, 0, tuple(Match(p, "x") for p in pages))


def test_one_file_per_page(tmp_path: Path):
    results = _exporter(tmp_path).export_all([_result(tmp_path, "folha_lote2.pdf", [1, 4])])
    assert [(r.output_path.name, r.pages) for r in results] == [
        ("folha_lote2-maria-jose-p001.pdf", (1,)),
        ("folha_lote2-maria-jose-p004.pdf", (4,)),
    ]
    assert all(len(page_texts(r.output_path)) == 1 for r in results)
    assert "Página 4" in page_texts(results[1].output_path)[0]


def test_duplicates_per_page_are_deterministic(tmp_path: Path):
    abril = _result(tmp_path, "2025/04/folha.pdf", [2])
    marco = _result(tmp_path, "2025/03/folha.pdf", [2])
    results = _exporter(tmp_path).export_all([abril, marco])
    assert {r.output_path.name: str(r.source).replace("\\", "/") for r in results} == {
        "folha-maria-jose-p002.pdf": "2025/03/folha.pdf",
        "folha-maria-jose-p002 (2).pdf": "2025/04/folha.pdf",
    }


def test_regex_names(tmp_path: Path):
    [r] = _exporter(tmp_path, MatchMode.REGEX).export_all([_result(tmp_path, "a.pdf", [3])])
    assert r.output_path.name == "a-regex-p003.pdf"
