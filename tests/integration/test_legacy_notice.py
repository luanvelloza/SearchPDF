"""The first run of the new version deletes the readable data of older ones and says so once
(014, contracts/cli.md §5, FR-012)."""

import json

import pytest

from tests.unit.extraction.ocr.test_legacy import leftovers, make_old_cache

NOTICE = ("ℹ O texto guardado pela versão anterior (12 páginas) não era criptografado e foi "
          "apagado.\n  As páginas escaneadas serão lidas de novo quando forem necessárias.")


def test_the_notice_appears_once(run_spdf, isolated_ocr_cache):
    make_old_cache(isolated_ocr_cache, 12)
    first = run_spdf("ocr")
    assert NOTICE in first.stderr and "criptografado e foi apagado" not in first.stdout
    assert leftovers(isolated_ocr_cache) == []
    assert "foi apagado" not in run_spdf("ocr").stderr


def test_also_when_quiet(run_spdf, isolated_ocr_cache, clean_tree):
    """Data was deleted: -q does not hide it."""
    make_old_cache(isolated_ocr_cache, 1)
    r = run_spdf("find", "-t", "MARIA", "-i", str(clean_tree.root), "-q", "-w", "1")
    assert "(1 página)" in r.stderr and leftovers(isolated_ocr_cache) == []


@pytest.mark.parametrize("args", [("--version",), ("-V",), ("--help",), ("extract", "--help"), ()])
def test_version_and_help_touch_nothing(run_spdf, isolated_ocr_cache, args):
    make_old_cache(isolated_ocr_cache, 1)
    r = run_spdf(*args)
    assert r.code == 0 and "foi apagado" not in r.stderr
    assert leftovers(isolated_ocr_cache)


def test_nothing_is_said_without_text(run_spdf, isolated_ocr_cache):
    make_old_cache(isolated_ocr_cache, 0)
    assert "foi apagado" not in run_spdf("ocr").stderr
    assert leftovers(isolated_ocr_cache) == []


def test_the_history_of_the_window_is_converted_in_silence(run_spdf, isolated_window):
    """Who only uses the terminal after the update must not keep the readable history either."""
    from spdf.gui.store import WindowStore

    isolated_window.mkdir()
    old = isolated_window / "historico.json"
    old.write_text(json.dumps({"versao": 1, "termos": ["Maria"]}), encoding="utf-8")
    r = run_spdf("ocr")
    assert not old.exists() and "histórico" not in r.stderr
    assert b"Maria" not in (isolated_window / "historico.dat").read_bytes()
    assert WindowStore(isolated_window).history().termos == ("Maria",)
