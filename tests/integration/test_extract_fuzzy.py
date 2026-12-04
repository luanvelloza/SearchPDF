"""spdf extract --fuzzy end to end (specs/003-fuzzy-search contracts)."""

import csv
from pathlib import Path

from tests.conftest import FUZZY_APPROX, FUZZY_TERM, run_dirs


def _rows(run: Path) -> list[dict]:
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _pages(rows, tipo):
    found: dict[str, list[int]] = {}
    for row in rows:
        if row["tipo"] == tipo:
            rel = Path(row["arquivo_origem"]).as_posix().split("/RH/", 1)[1]
            found.setdefault(rel, []).append(int(row["pagina"]))
    return found


# -- US1 (T010) -------------------------------------------------------------------------
def test_fuzzy_separates_approximate_pages(fuzzy_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "-o", str(tmp_path / "o"),
                 "--fuzzy")
    assert r.code == 0, r.stdout + r.stderr
    [run] = run_dirs(tmp_path / "o")
    rows = _rows(run)
    assert _pages(rows, "exato") == {"2025/03-Marco/folha.pdf": [1]}
    us1 = {k: v for k, v in FUZZY_APPROX.items() if "conectivo" not in k}  # connectors: US3
    assert {k: v for k, v in _pages(rows, "aproximado").items() if "conectivo" not in k} == us1
    assert all(row["arquivo_gerado"].startswith("aproximados\\")
               for row in rows if row["tipo"] == "aproximado")
    names = sorted(p.name for p in (run / "aproximados").iterdir() if "conectivo" not in p.name)
    assert names == ["espacos-maria-jose-da-silva.pdf",
                     "folha-maria-jose-da-silva.pdf", "isca-maria-jose-da-silva.pdf",
                     "ponto-maria-jose-da-silva (2).pdf", "ponto-maria-jose-da-silva.pdf"]
    assert (run / "folha-maria-jose-da-silva.pdf").exists()  # same source, exact page
    assert "✔ 1 páginas exatas em 1 PDFs" in r.stdout
    assert "páginas aproximadas em" in r.stdout and "revisar em aproximados\\" in r.stdout


def test_without_fuzzy_nothing_changes(fuzzy_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "-o", str(tmp_path / "o"))
    assert r.code == 0, r.stdout + r.stderr
    [run] = run_dirs(tmp_path / "o")
    assert not (run / "aproximados").exists()
    rows = _rows(run)
    assert [(row["tipo"], row["similaridade"]) for row in rows] == [("exato", "100%")]
    assert "✔ 1 páginas encontradas em 1 PDFs" in r.stdout


def test_only_approximate_exits_0(fuzzy_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root / "2025" / "04-Abril"),
                 "-o", str(tmp_path / "o"), "--fuzzy")
    assert r.code == 0 and "✖ Nenhuma página exata" in r.stdout


def test_fuzzy_does_not_combine_with_exact_or_regex(fuzzy_tree, run_spdf, tmp_path):
    for option in ("--exact", "--regex"):
        r = run_spdf("e", "-t", "x", "-i", str(fuzzy_tree.root), "-o", str(tmp_path / "o"),
                     "--fuzzy", option)
        assert r.code == 2 and f"--fuzzy e {option} não podem ser usados juntos." in r.stderr
    assert not run_dirs(tmp_path / "o")


# -- US2 (T019) -------------------------------------------------------------------------
def test_cpf_with_fuzzy_is_exact_only_and_silent(fuzzy_tree, run_spdf, write_config, tmp_path):
    for i, extra in enumerate((["--fuzzy"], [])):
        if not extra:
            write_config("[fuzzy]\nenabled = true\n")
        out = tmp_path / f"o{i}"
        r = run_spdf("e", "-t", "123.456.789-09", "-i", str(fuzzy_tree.root), "-o", str(out),
                     *extra)
        assert r.code == 0, r.stdout + r.stderr
        [run] = run_dirs(out)
        assert not (run / "aproximados").exists()
        assert sorted(_pages(_rows(run), "exato")) == ["2025/03-Marco/folha.pdf",
                                                       "2025/10-Outubro/cpf.pdf"]
        assert "não se aplica" not in r.stdout


def test_short_term_shows_a_notice(fuzzy_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", "jo", "-i", str(fuzzy_tree.root), "-o", str(tmp_path / "o"),
                 "--fuzzy", "-q")
    assert "ℹ Busca aproximada não se aplica a termos com menos de 3 letras" in r.stdout


# -- US3 (T023) -------------------------------------------------------------------------
def test_spaces_and_connectors_are_approximate_at_100(fuzzy_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "-o", str(tmp_path / "o"),
                 "--fuzzy")
    [run] = run_dirs(tmp_path / "o")
    rows = _rows(run)
    assert _pages(rows, "aproximado") == FUZZY_APPROX
    for row in rows:
        if "espacos" in row["arquivo_origem"] or "conectivo" in row["arquivo_origem"]:
            assert (row["tipo"], row["similaridade"]) == ("aproximado", "100%")


def test_double_space_is_still_exact_without_fuzzy(tmp_path, run_spdf):
    from tests.pdf_factory import make_text_pdf

    root = tmp_path / "RH"
    make_text_pdf(root / "a.pdf", [["Funcionário: Maria  José", "da   Silva"]])
    r = run_spdf("e", "-t", FUZZY_TERM, "-i", str(root), "-o", str(tmp_path / "o"))
    assert r.code == 0 and "1 páginas encontradas" in r.stdout
