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
