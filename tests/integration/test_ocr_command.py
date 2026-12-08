"""`spdf ocr`, `spdf ocr clear` and `spdf ocr fill` (contract: specs/011-ocr-command/contracts/cli-ocr.md)."""

import pytest

from tests.conftest import needs_rapidocr, needs_windows_ocr, snapshot


# -- ocr fill: refused options and usage errors ---------------------------------------------
@pytest.mark.parametrize("args", [("-t", "maria"), ("--target", "maria"), ("-o", "x"),
                                  ("--fuzzy",), ("--csv", "l.csv"), ("--from-csv", "l.csv"),
                                  ("--no-ocr",), ("--per-page",)])
def test_search_and_output_options_are_explained(run_spdf, tmp_path, args):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path), *args)
    assert r.code == 2
    assert f"{args[0]} não existe no spdf ocr fill" in r.stderr
    assert "não procura termos nem gera arquivos" in r.stderr
    assert "spdf find -t TERMO -i PASTA --ocr" in r.stderr


def test_ocr_option_is_not_needed(run_spdf, tmp_path):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path), "--ocr")
    assert r.code == 2 and "o OCR é sempre ligado nele" in r.stderr


def test_usage_errors(run_spdf, ocr_tree, tmp_path, write_config):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path / "nao-existe"))
    assert r.code == 2 and "A pasta de entrada não existe" in r.stderr
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--log", str(ocr_tree.root / "x.log"))
    assert r.code == 2
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--ocr-engine", "windows,rapidocr")
    assert r.code == 2 and "um motor de OCR por execução" in r.stderr
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "-q", "-v")
    assert r.code == 2
    write_config('[ocr]\nengine = "naoexiste"\n')
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root))
    assert r.code == 2 and "desconhecido: naoexiste" in r.stderr
    assert "spdf config set ocr.engine" in r.stderr


@needs_windows_ocr
@needs_rapidocr
def test_engine_from_config_and_the_option_wins(run_spdf, ocr_tree, tmp_path, write_config):
    write_config('[ocr]\nengine = "rapidocr"\n')
    log = tmp_path / "fill.log"
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "--log", str(log))
    assert r.code == 0, r.stdout + r.stderr
    assert "engine=rapidocr" in log.read_text(encoding="utf-8")
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "--ocr-engine", "windows",
                 "--log", str(log))
    assert r.code == 0, r.stdout + r.stderr
    starts = [line for line in log.read_text(encoding="utf-8").splitlines() if "start fill" in line]
    assert "engine=rapidocr" in starts[0] and "engine=windows" in starts[1]


# -- ocr fill with the Windows engine ---------------------------------------------------------
@needs_windows_ocr
def test_fill_then_find_reads_nothing_again(run_spdf, ocr_tree, tmp_path):
    work = tmp_path / "trabalho"
    work.mkdir()
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "-w", "1", cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    assert "páginas para o OCR (windows)" in r.stdout and "Tempo estimado" in r.stdout
    assert "Simulação: só as" in r.stdout
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    r = run_spdf("find", "-t", "maria jose", "-i", str(ocr_tree.root), "--ocr", cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    assert "✔ 2 páginas passaram pelo OCR (windows) · 2 reaproveitadas do cache" in r.stdout
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), cwd=work)
    assert r.code == 0 and "Nenhuma página precisava de OCR" in r.stdout
    assert list(work.iterdir()) == []


@needs_windows_ocr
def test_fill_with_force_reads_the_bad_layer_scan(run_spdf, ocr_tree):
    before = snapshot(ocr_tree.root)
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--ocr-force")
    assert r.code == 0, r.stdout + r.stderr
    assert "3 páginas passaram pelo OCR (windows)" in r.stdout
    assert snapshot(ocr_tree.root) == before
