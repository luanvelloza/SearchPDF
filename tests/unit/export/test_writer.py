from datetime import datetime
from pathlib import Path, PurePath

import pytest

from spdf.export import Exporter
from spdf.shared import (
    ExtractOptions,
    FileResult,
    GuardViolation,
    InputGuard,
    Match,
    PdfFile,
)
from tests.conftest import page_texts
from tests.pdf_factory import filler, maria, make_text_pdf


def _setup(tmp_path: Path, output: Path | None = None):
    rh = tmp_path / "RH"
    opts = ExtractOptions(
        target="maria jose",
        input_dir=rh,
        output_dir=output or tmp_path / "saida",
        started_at=datetime(2026, 11, 25, 9, 30),
    )
    return rh, Exporter(opts, InputGuard(rh))


def _result(rh: Path, rel: str, pages: list[int], total: int = 5) -> FileResult:
    path = rh / rel
    if not path.exists():
        make_text_pdf(path, [maria(i) if i in pages else filler(i) for i in range(1, total + 1)])
    pdf = PdfFile(path=path, relative_path=PurePath(rel), size=path.stat().st_size)
    return FileResult(pdf, total, 0, tuple(Match(p, "MARIA JOSÉ") for p in pages))


def test_run_dir_is_created_lazily_and_files_go_directly_in_it(tmp_path: Path):
    rh, exporter = _setup(tmp_path)
    assert exporter.run_dir is None
    [res] = exporter.export_all([_result(rh, "2025/03/folha.pdf", [1, 4])])
    assert exporter.run_dir == tmp_path / "saida" / "spdf_maria-jose_2026-11-25_0930"
    assert res.output_path == exporter.run_dir / "folha-maria-jose.pdf"
    assert res.pages == (1, 4)
    texts = page_texts(res.output_path)
    assert len(texts) == 2 and "Página 1" in texts[0] and "Página 4" in texts[1]


def test_nothing_to_export_creates_nothing(tmp_path: Path):
    rh, exporter = _setup(tmp_path)
    assert exporter.export_all([_result(rh, "a.pdf", [])]) == []
    assert not (tmp_path / "saida").exists()


def test_duplicate_names_are_numbered_by_source_order(tmp_path: Path):
    rh, exporter = _setup(tmp_path)
    abril = _result(rh, "2025/04-Abril/folha.pdf", [2])
    marco = _result(rh, "2025/03-Marco/folha.pdf", [1])
    results = exporter.export_all([abril, marco])  # delivered out of order on purpose
    by_name = {r.output_path.name: r.source for r in results}
    assert by_name == {
        "folha-maria-jose.pdf": PurePath("2025/03-Marco/folha.pdf"),
        "folha-maria-jose (2).pdf": PurePath("2025/04-Abril/folha.pdf"),
    }


def test_existing_run_dir_and_files_are_never_overwritten(tmp_path: Path):
    rh, exporter = _setup(tmp_path)
    existing = tmp_path / "saida" / "spdf_maria-jose_2026-11-25_0930"
    existing.mkdir(parents=True)
    (existing / "folha-maria-jose.pdf").write_bytes(b"nao mexer")
    [res] = exporter.export_all([_result(rh, "folha.pdf", [1])])
    assert exporter.run_dir == tmp_path / "saida" / "spdf_maria-jose_2026-11-25_0930 (2)"
    assert (existing / "folha-maria-jose.pdf").read_bytes() == b"nao mexer"
    assert res.output_path.parent == exporter.run_dir


def test_output_inside_input_is_refused_by_guard(tmp_path: Path):
    rh, exporter = _setup(tmp_path, output=tmp_path / "RH" / "saida")
    result = _result(rh, "folha.pdf", [1])
    with pytest.raises(GuardViolation):
        exporter.export(result)
    assert not (rh / "saida").exists()
