"""US3 acceptance scenarios (spec.md, User Story 3)."""

from tests.conftest import page_texts, run_dirs

W = ("-w", "2")


def _names(out) -> set[str]:
    [run] = run_dirs(out)
    return {p.name for p in run.glob("*.pdf")}


def _run(run_spdf, tree, out, *extra, target="maria jose"):
    return run_spdf("extract", "-t", target, "-i", str(tree.root), "-o", str(out), *W, *extra)


def test_no_recursive(sample_tree, run_spdf, tmp_path):
    r = _run(run_spdf, sample_tree, tmp_path / "s", "-n")
    assert r.code == 0, r.stdout + r.stderr  # failing PDFs live in subfolders
    assert _names(tmp_path / "s") == {"raiz-maria-jose.pdf"}


def test_include_exclude(sample_tree, run_spdf, tmp_path):
    _run(run_spdf, sample_tree, tmp_path / "s", "--include", "*2025*", "--exclude", "*backup*")
    assert _names(tmp_path / "s") == {
        "folha-maria-jose.pdf", "folha-maria-jose (2).pdf", "ponto_marco-maria-jose.pdf"}


def test_no_recursive_combined_with_include(sample_tree, run_spdf, tmp_path):
    r = _run(run_spdf, sample_tree, tmp_path / "s", "-n", "--include", "nada*")
    assert r.code == 1
    assert not run_dirs(tmp_path / "s")


def test_exact(clean_tree, run_spdf, tmp_path):
    assert _run(run_spdf, clean_tree, tmp_path / "a", "--exact", target="Maria Jose").code == 1
    r = _run(run_spdf, clean_tree, tmp_path / "b", "--exact", target="MARIA JOSÉ")
    assert r.code == 0
    assert "folha-MARIA-JOSÉ.pdf" in _names(tmp_path / "b")


def test_regex_cpf(sample_tree, run_spdf, tmp_path):
    _run(run_spdf, sample_tree, tmp_path / "s", "--regex", "--include", "*raiz*",
         target=r"987\.654\.321-\d{2}")
    names = _names(tmp_path / "s")
    assert names == {"raiz-regex.pdf"}
    [run] = run_dirs(tmp_path / "s")
    assert len(page_texts(run / "raiz-regex.pdf")) == 1


def test_per_page(sample_tree, run_spdf, tmp_path):
    _run(run_spdf, sample_tree, tmp_path / "s", "--per-page", "--include", "*03-Marco*Folha*")
    assert _names(tmp_path / "s") == {"folha-maria-jose-p001.pdf", "folha-maria-jose-p004.pdf"}


def test_validations(clean_tree, run_spdf, tmp_path):
    rh = str(clean_tree.root)
    both = run_spdf("extract", "-t", "x", "-i", rh, "-o", str(tmp_path), "--exact", "--regex")
    assert both.code == 2 and "não podem ser usados juntos" in both.stderr
    bad = run_spdf("extract", "-t", "(sem fechar", "-i", rh, "-o", str(tmp_path), "--regex")
    assert bad.code == 2 and "Expressão regular inválida" in bad.stderr
    assert run_spdf("extract", "-t", "x", "-i", rh, "-o", str(tmp_path), "--flat").code == 2
    assert not run_dirs(tmp_path)
