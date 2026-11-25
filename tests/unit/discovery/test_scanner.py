import _winapi
from pathlib import Path, PurePath

from spdf.discovery import discover
from tests.pdf_factory import filler, make_text_pdf


def _make(root: Path, rel: str) -> Path:
    return make_text_pdf(root / rel, [filler(1)])


def test_finds_pdfs_at_any_depth_and_ignores_other_files(tmp_path: Path):
    _make(tmp_path, "a.pdf")
    _make(tmp_path, "2025/03/x.pdf")
    _make(tmp_path, "2025/03/fundo/mais/fundo/y.PDF")
    (tmp_path / "2025" / "notas.txt").write_text("x")
    found = {str(f.relative_path) for f in discover(tmp_path)}
    assert found == {"a.pdf", "2025\\03\\x.pdf", "2025\\03\\fundo\\mais\\fundo\\y.PDF"}


def test_fields_relative_path_and_size(tmp_path: Path):
    p = _make(tmp_path, "2025/x.pdf")
    [f] = list(discover(tmp_path))
    assert f.relative_path == PurePath("2025/x.pdf")
    assert f.path == tmp_path / "2025" / "x.pdf"
    assert f.size == p.stat().st_size
    assert f.cloud_only is False


def test_junctions_are_not_followed(tmp_path: Path):
    real = tmp_path / "real"
    _make(real, "dentro.pdf")
    entrada = tmp_path / "entrada"
    _make(entrada, "proprio.pdf")
    _winapi.CreateJunction(str(real), str(entrada / "atalho"))
    found = {str(f.relative_path) for f in discover(entrada)}
    assert found == {"proprio.pdf"}


def test_long_paths(tmp_path: Path):
    rel = "/".join(["pasta_bem_comprida_para_passar_do_limite"] * 7) + "/longo.pdf"
    _make(tmp_path, rel)
    [f] = list(discover(tmp_path))
    assert len(str(f.path)) > 260
    assert f.relative_path.name == "longo.pdf"


def test_unreadable_folder_is_reported_not_raised(tmp_path: Path):
    errors = []
    list(discover(tmp_path / "nao_existe", on_error=lambda rel, exc: errors.append(rel)))
    assert errors == [PurePath(".")]
