"""US3 acceptance scenarios of 002: engines, check-ocr and --ocr-engine."""

import csv

from tests.conftest import needs_rapidocr, needs_windows_ocr, run_dirs


@needs_windows_ocr
def test_check_ocr_lists_engines_default_and_cache(run_spdf):
    r = run_spdf("check-ocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "Motores de OCR:" in r.stdout
    lines = r.stdout.splitlines()
    windows = next(line for line in lines if " windows " in line)
    assert "✔" in windows and "(padrão)" in windows
    assert any(" rapidocr " in line for line in lines)
    assert "Texto guardado:" in r.stdout and "de 1,0 GB" in r.stdout
    assert "dados pessoais" in r.stdout and "spdf clear-cache" in r.stdout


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


def test_engine_selection_errors(ocr_tree, run_spdf, tmp_path):
    base = ("e", "-t", "x", "-i", str(ocr_tree.root), "-o", str(tmp_path / "o"))
    r = run_spdf(*base, "--ocr", "--ocr-engine", "xyz")
    assert r.code == 2 and "desconhecido: xyz" in r.stderr and "windows" in r.stderr
    r = run_spdf(*base, "--ocr-engine", "rapidocr")
    assert r.code == 2 and "só pode ser usado junto com --ocr" in r.stderr
    assert not run_dirs(tmp_path / "o")


def test_ocr_admin_commands_have_no_alias(run_spdf):
    for name in ("c", "cc"):
        assert run_spdf(name).code == 2
