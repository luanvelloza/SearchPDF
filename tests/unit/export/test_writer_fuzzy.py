"""Approximate pages go to the "aproximados" subfolder (003 FR-009..FR-011, research R6)."""

from datetime import datetime
from pathlib import Path, PurePath

from spdf.export import Exporter
from spdf.shared import ExtractOptions, FileResult, InputGuard, Match, MatchKind, PdfFile
from tests.conftest import page_texts
from tests.pdf_factory import filler, make_text_pdf, maria

APPROX = MatchKind.APPROXIMATE


def _setup(tmp_path: Path, per_page: bool = False):
    rh = tmp_path / "RH"
    opts = ExtractOptions(target="maria jose", input_dir=rh, output_dir=tmp_path / "saida",
                          started_at=datetime(2026, 12, 10, 14, 30), per_page=per_page)
    return rh, Exporter(opts, InputGuard(rh))


def _result(rh: Path, rel: str, exact: list[int], approx: list[int], total: int = 5) -> FileResult:
    path = rh / rel
    if not path.exists():
        make_text_pdf(path, [maria(i) if i in exact + approx else filler(i)
                             for i in range(1, total + 1)])
    pdf = PdfFile(path=path, relative_path=PurePath(rel), size=path.stat().st_size)
    matches = sorted([Match(p, "MARIA JOSÉ") for p in exact]
                     + [Match(p, "MARlA JOSE", kind=APPROX, similarity=88) for p in approx],
                     key=lambda m: m.page_number)
    return FileResult(pdf, total, 0, tuple(matches))


def test_exact_and_approximate_pages_of_one_pdf_go_to_two_folders(tmp_path):
    rh, exporter = _setup(tmp_path)
    results = exporter.export_all([_result(rh, "2025/03/folha.pdf", [1], [3, 5])])
    run = exporter.run_dir
    main, approx = results
    assert (main.output_path, main.pages, main.approximate) == (
        run / "folha-maria-jose.pdf", (1,), False)
    assert (approx.output_path, approx.pages, approx.approximate) == (
        run / "aproximados" / "folha-maria-jose.pdf", (3, 5), True)
    assert len(page_texts(approx.output_path)) == 2


def test_no_subfolder_without_approximate(tmp_path):
    rh, exporter = _setup(tmp_path)
    exporter.export_all([_result(rh, "a.pdf", [1], [])])
    assert not (exporter.run_dir / "aproximados").exists()


def test_numbering_is_independent_per_folder(tmp_path):
    rh, exporter = _setup(tmp_path)
    results = exporter.export_all([
        _result(rh, "03/ponto.pdf", [1], []),
        _result(rh, "04/ponto.pdf", [], [2]),
        _result(rh, "05/ponto.pdf", [], [2]),
    ])
    names = sorted(str(r.output_path.relative_to(exporter.run_dir)) for r in results)
    assert names == ["aproximados\\ponto-maria-jose (2).pdf", "aproximados\\ponto-maria-jose.pdf",
                     "ponto-maria-jose.pdf"]


def test_per_page_in_both_folders(tmp_path):
    rh, exporter = _setup(tmp_path, per_page=True)
    results = exporter.export_all([_result(rh, "folha.pdf", [1], [3])])
    assert sorted(str(r.output_path.relative_to(exporter.run_dir)) for r in results) == [
        "aproximados\\folha-maria-jose-p003.pdf", "folha-maria-jose-p001.pdf"]


def test_only_approximate_still_creates_the_run_folder(tmp_path):
    rh, exporter = _setup(tmp_path)
    [r] = exporter.export_all([_result(rh, "x.pdf", [], [2])])
    assert r.approximate and r.output_path.parent.name == "aproximados"
    assert [p.name for p in exporter.run_dir.iterdir()] == ["aproximados"]
