"""US1 acceptance scenarios of 002 with the default engine (windows)."""

import csv

from tests.conftest import needs_rapidocr, needs_windows_ocr, page_texts, run_dirs

W = ("-w", "2")


def _run(run_spdf, tree, out, *extra):
    return run_spdf("e", "-t", "maria jose", "-i", str(tree.root), "-o", str(out), *W, *extra)


def _rows(out):
    [run] = run_dirs(out)
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        return run, list(csv.DictReader(fh, delimiter=";"))


@needs_windows_ocr
def test_scanned_page_is_found_with_ocr(ocr_tree, run_spdf, tmp_path):
    r = _run(run_spdf, ocr_tree, tmp_path / "s", "--ocr")
    assert r.code == 0, r.stdout + r.stderr
    run, rows = _rows(tmp_path / "s")
    by_file = {row["arquivo_gerado"]: row for row in rows}
    assert by_file["ponto_marco-maria-jose.pdf"]["pagina"] == "2"
    assert by_file["ponto_marco-maria-jose.pdf"]["via_ocr"] == "windows"
    assert by_file["folha-maria-jose.pdf"]["via_ocr"] == "não"
    assert len(page_texts(run / "ponto_marco-maria-jose.pdf")) == 1
    assert "2 páginas passaram pelo OCR (windows)" in r.stdout  # text pages were not OCR'd
    assert "ponto_ruim" not in {row["arquivo_gerado"] for row in rows}  # bad layer, no --ocr-force


def test_without_ocr_behaves_like_0_2_0(ocr_tree, run_spdf, tmp_path):
    r = _run(run_spdf, ocr_tree, tmp_path / "s")
    assert r.code == 0, r.stdout + r.stderr
    _, rows = _rows(tmp_path / "s")
    assert [row["arquivo_gerado"] for row in rows] == ["folha-maria-jose.pdf"]
    assert rows[0]["via_ocr"] == "não"
    assert list(rows[0])[:5] == ["arquivo_origem", "pagina", "trecho_encontrado", "arquivo_gerado", "situacao"]
    assert "Use --ocr para incluí-las" in r.stdout


@needs_windows_ocr
def test_ocr_force_reads_page_with_bad_text_layer(ocr_tree, run_spdf, tmp_path):
    r = _run(run_spdf, ocr_tree, tmp_path / "s", "--ocr", "--ocr-force")
    assert r.code == 0, r.stdout + r.stderr
    _, rows = _rows(tmp_path / "s")
    assert "ponto_ruim-maria-jose.pdf" in {row["arquivo_gerado"] for row in rows}
    assert "3 páginas passaram pelo OCR" in r.stdout


def test_ocr_options_require_ocr_and_valid_ranges(ocr_tree, run_spdf, tmp_path):
    base = ("e", "-t", "x", "-i", str(ocr_tree.root), "-o", str(tmp_path / "o"))
    for extra in (("--ocr-force",), ("--ocr-min-chars", "10"), ("--ocr-dpi", "200"), ("--no-cache",),
                  ("--ocr-engine", "windows")):
        r = run_spdf(*base, *extra)
        assert r.code == 2 and "só pode ser usado junto com --ocr" in r.stderr, extra
    for extra in (("--ocr-min-chars", "-1"), ("--ocr-dpi", "50"), ("--ocr-dpi", "601")):
        r = run_spdf(*base, "--ocr", *extra)
        assert r.code == 2 and "fora da faixa" in r.stderr, extra
    assert not run_dirs(tmp_path / "o")


# -- moved from test_check_ocr.py (011) ---------------------------------------------------
@needs_rapidocr
def test_rapidocr_engine_finds_the_scanned_page(ocr_tree, run_spdf, tmp_path):
    r = run_spdf("e", "-t", "maria jose", "-i", str(ocr_tree.root), "-o", str(tmp_path / "s"),
                 "--include", "*ponto_marco*", "--ocr", "--ocr-engine", "rapidocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "passaram pelo OCR (rapidocr)" in r.stdout
    [run] = run_dirs(tmp_path / "s")
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    assert [(row["pagina"], row["via_ocr"]) for row in rows] == [("2", "rapidocr")]
