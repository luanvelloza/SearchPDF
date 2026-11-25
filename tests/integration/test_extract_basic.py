"""US1 acceptance scenarios (spec.md, User Story 1). Input integrity is checked by the
tree fixtures on teardown (SC-001)."""

from pathlib import Path

from tests.conftest import page_texts, run_dirs

W = ("-w", "2")


def _only_run_dir(out: Path) -> Path:
    dirs = run_dirs(out)
    assert len(dirs) == 1, dirs
    return dirs[0]


def test_help_lists_extract(run_spdf):
    r = run_spdf("--help")
    assert r.code == 0 and "extract" in r.stdout


def test_extracts_matching_pages_into_a_single_flat_folder(sample_tree, run_spdf, tmp_path):
    out = tmp_path / "saida"
    r = run_spdf("extract", "-t", "maria jose", "-i", str(sample_tree.root), "-o", str(out), *W)
    assert r.code == 3, r.stdout + r.stderr  # sample tree has encrypted + corrupt PDFs
    run = _only_run_dir(out)
    assert run.name.startswith("spdf_maria-jose_")
    assert not [p for p in run.iterdir() if p.is_dir()], "no subfolders expected"

    names = sorted(p.name for p in run.glob("*.pdf"))
    assert names == sorted([
        "vt_nov-maria-jose.pdf",
        "folha-maria-jose.pdf",          # 2025/03-Marco (first in source order)
        "folha-maria-jose (2).pdf",      # 2025/04-Abril
        "ponto_marco-maria-jose.pdf",    # name broken across two lines
        "folha_antiga-maria-jose.pdf",
        "raiz-maria-jose.pdf",
        "longo-maria-jose.pdf",
        "MAIUSCULO-maria-jose.pdf",
    ])
    marco = page_texts(run / "folha-maria-jose.pdf")
    assert len(marco) == 2 and "Página 1" in marco[0] and "Página 4" in marco[1]
    abril = page_texts(run / "folha-maria-jose (2).pdf")
    assert len(abril) == 1 and "Página 3" in abril[0]
    assert len(page_texts(run / "vt_nov-maria-jose.pdf")) == 1

    assert "senha.pdf" in r.stdout and "protegido por senha" in r.stdout
    assert "corrompido.pdf" in r.stdout
    assert r.stderr.strip() == "", f"unexpected stderr: {r.stderr}"  # no stray log lines
    assert "páginas sem texto" in r.stdout
    assert str(run) in r.stdout


def test_numbering_is_stable_across_runs(clean_tree, run_spdf, tmp_path):
    for out in (tmp_path / "a", tmp_path / "b"):
        r = run_spdf("extract", "-t", "maria jose", "-i", str(clean_tree.root), "-o", str(out), *W)
        assert r.code == 0, r.stdout + r.stderr
    a, b = _only_run_dir(tmp_path / "a"), _only_run_dir(tmp_path / "b")
    for name in ("folha-maria-jose.pdf", "folha-maria-jose (2).pdf"):
        assert page_texts(a / name) == page_texts(b / name)
    assert len(page_texts(a / "folha-maria-jose.pdf")) == 2  # março: pages 1 and 3


def test_default_output_is_current_directory(clean_tree, run_spdf, tmp_path):
    cwd = tmp_path / "Processos"
    cwd.mkdir()
    r = run_spdf("extract", "-t", "maria jose", "-i", str(clean_tree.root), *W, cwd=cwd)
    assert r.code == 0, r.stdout + r.stderr
    _only_run_dir(cwd)


def test_output_inside_input_is_refused(clean_tree, run_spdf, tmp_path):
    rh = clean_tree.root
    cases = [
        ((), rh),                                        # input and output = cwd
        (("-o", str(rh.parent / "RH" / "x")), rh),
        (("-o", str(rh).upper() + '\\"'), tmp_path),     # other case + trailing quote
    ]
    for extra, cwd in cases:
        args = ("extract", "-t", "maria") + (() if cwd == rh else ("-i", str(rh))) + extra
        r = run_spdf(*args, cwd=cwd)
        assert r.code == 2, (args, r.stdout, r.stderr)
        assert "somente leitura" in r.stderr
    assert not run_dirs(rh)


def test_not_found_creates_nothing(clean_tree, run_spdf, tmp_path):
    out = tmp_path / "saida"
    r = run_spdf("extract", "-t", "termo que nao existe", "-i", str(clean_tree.root), "-o", str(out), *W)
    assert r.code == 1, r.stdout + r.stderr
    assert "Nenhuma página encontrada" in r.stdout
    assert not out.exists()


def test_usage_errors(clean_tree, run_spdf, tmp_path):
    rh = str(clean_tree.root)
    assert run_spdf("extract", "-i", rh).code == 2                         # missing --target
    assert run_spdf("extract", "-t", "   ", "-i", rh).code == 2
    r = run_spdf("extract", "-t", "a", "-t", "b", "-i", rh, "-o", str(tmp_path))
    assert r.code == 2 and "apenas um --target" in r.stderr
    assert run_spdf("extract", "-t", "a", "-i", str(tmp_path / "nao_existe")).code == 2
    assert run_spdf("extract", "-t", "a", "-i", rh, "-w", "0").code == 2


def test_skip_cloud_is_accepted(clean_tree, run_spdf, tmp_path):
    r = run_spdf("extract", "-t", "maria jose", "-i", str(clean_tree.root), "-o", str(tmp_path / "s"),
                 "--skip-cloud", *W)
    assert r.code == 0, r.stdout + r.stderr  # no cloud-only files locally
