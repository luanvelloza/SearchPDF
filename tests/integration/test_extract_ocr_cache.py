"""US2 acceptance scenarios of 002 (cache) with the default engine (windows)."""

from datetime import datetime

import pytest

import spdf.search.pipeline_common as pipeline  # process_file is called from here (007)
from spdf.extraction.ocr.cache import OcrCache
from spdf.search import run_extract
from spdf.shared import ExtractOptions, Verbosity
from tests.conftest import needs_windows_ocr, run_dirs

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

W = ("-w", "2")


def _run(run_spdf, tree, out, *extra):
    return run_spdf("e", "-t", "maria jose", "-i", str(tree.root), "-o", str(out), *W, "--ocr", *extra)


@needs_windows_ocr
def test_second_run_reuses_cache_and_no_cache_redoes(ocr_tree, run_spdf, tmp_path):
    first = _run(run_spdf, ocr_tree, tmp_path / "a")
    assert first.code == 0, first.stdout + first.stderr
    assert "2 páginas passaram pelo OCR (windows) · 0 reaproveitadas do cache" in first.stdout
    second = _run(run_spdf, ocr_tree, tmp_path / "b")
    assert "2 páginas passaram pelo OCR (windows) · 2 reaproveitadas do cache" in second.stdout
    a = {p.name for p in run_dirs(tmp_path / "a")[0].iterdir()}
    b = {p.name for p in run_dirs(tmp_path / "b")[0].iterdir()}
    assert a == b
    third = _run(run_spdf, ocr_tree, tmp_path / "c", "--no-cache")
    assert "0 reaproveitadas do cache" in third.stdout


@needs_windows_ocr
def test_dry_run_also_fills_the_cache(ocr_tree, run_spdf, tmp_path):
    _run(run_spdf, ocr_tree, tmp_path / "a", "--dry-run")
    assert not (tmp_path / "a").exists()
    assert "2 reaproveitadas do cache" in _run(run_spdf, ocr_tree, tmp_path / "b").stdout


@needs_windows_ocr
def test_ocr_clear_command(ocr_tree, run_spdf, tmp_path):
    _run(run_spdf, ocr_tree, tmp_path / "a")
    r = run_spdf("ocr", "clear")
    assert r.code == 0 and "Texto guardado apagado:" in r.stdout and "liberados" in r.stdout
    r = run_spdf("ocr", "clear")
    assert r.code == 0 and "Nenhum texto guardado." in r.stdout


@needs_windows_ocr
def test_pages_read_before_ctrl_c_are_kept(ocr_tree, tmp_path, monkeypatch, isolated_ocr_cache):
    real, calls = pipeline.process_file, {"n": 0}

    def interrupt_on_third(pdf_file, *args):
        calls["n"] += 1
        if calls["n"] == 3:
            raise KeyboardInterrupt
        return real(pdf_file, *args)

    monkeypatch.setattr(pipeline, "process_file", interrupt_on_third)
    options = ExtractOptions(target="maria jose", input_dir=ocr_tree.root, output_dir=tmp_path / "s",
                             started_at=datetime(2026, 11, 25, 9, 30), workers=1,
                             verbosity=Verbosity.QUIET, ocr=True)
    report = run_extract(options)
    assert report.interrupted and report.exit_code() == 3
    assert OcrCache(isolated_ocr_cache).stats().pages == 2   # ponto_marco.pdf, read before Ctrl+C


def test_cache_dir_inside_input_is_refused(ocr_tree, run_spdf, tmp_path, monkeypatch):
    monkeypatch.setenv("SPDF_CACHE_DIR", str(ocr_tree.root / "cache"))
    r = _run(run_spdf, ocr_tree, tmp_path / "a")
    assert r.code == 2 and "pasta de entrada" in r.stderr
    assert not (ocr_tree.root / "cache").exists()
