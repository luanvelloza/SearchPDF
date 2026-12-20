"""Portrait scans with the landscape form rotated clockwise (the real archive's case)."""

import csv

import pytest

from tests.conftest import needs_windows_ocr, run_dirs, snapshot
from tests.pdf_factory import landscape_receipt, make_rotated_scan_pdf

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")


@pytest.fixture
def rotated_tree(tmp_path):
    root = tmp_path / "RH"
    make_rotated_scan_pdf(root / "2025/03/recibos.pdf",
                          [landscape_receipt("JOÃO CARLOS SOUZA"), landscape_receipt()], "cw")
    before = snapshot(root)
    yield root
    assert snapshot(root) == before, "a pasta de entrada foi alterada (Princípio I)"


def _run(run_spdf, root, out, *extra):
    return run_spdf("e", "-t", "maria jose", "-i", str(root), "-o", str(out), "-w", "2", "--ocr", *extra)


def _pages(out):
    [run] = run_dirs(out)
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        return [(row["pagina"], row["via_ocr"]) for row in csv.DictReader(fh, delimiter=";")
                if row["situacao"] == "ok"]


@needs_windows_ocr
def test_auto_and_cw_find_the_name_but_none_does_not(rotated_tree, run_spdf, tmp_path):
    r = _run(run_spdf, rotated_tree, tmp_path / "auto")
    assert r.code == 0, r.stdout + r.stderr
    assert _pages(tmp_path / "auto") == [("2", "windows")]
    r = _run(run_spdf, rotated_tree, tmp_path / "cw", "--ocr-rotate", "cw")
    assert r.code == 0 and _pages(tmp_path / "cw") == [("2", "windows")]
    r = _run(run_spdf, rotated_tree, tmp_path / "none", "--ocr-rotate", "none")
    assert r.code == 1 and not run_dirs(tmp_path / "none")


@needs_windows_ocr
def test_cached_text_is_tied_to_the_rotate_option(rotated_tree, run_spdf, tmp_path):
    _run(run_spdf, rotated_tree, tmp_path / "a", "--ocr-rotate", "none")
    r = _run(run_spdf, rotated_tree, tmp_path / "b")           # auto: must not reuse "none"
    assert "0 reaproveitadas do cache" in r.stdout and r.code == 0
    r = _run(run_spdf, rotated_tree, tmp_path / "c")           # auto again: reuses
    assert "2 reaproveitadas do cache" in r.stdout


def test_rotate_option_validation(rotated_tree, run_spdf, tmp_path):
    base = ("e", "-t", "x", "-i", str(rotated_tree), "-o", str(tmp_path / "o"))
    r = run_spdf(*base, "--ocr-rotate", "cw")
    assert r.code == 2 and "só pode ser usado junto com --ocr" in r.stderr
    r = run_spdf(*base, "--ocr", "--ocr-rotate", "xyz")
    assert r.code == 2 and "auto, cw, ccw, 180, none" in r.stderr
