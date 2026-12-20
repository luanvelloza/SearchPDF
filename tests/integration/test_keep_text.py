"""The terminal asks once whether the text read may stay on the computer (014, contracts/cli.md
§2 to §4, FR-014 to FR-016)."""

import sys
import types

import pytest
from typer.testing import CliRunner

import spdf.cli.common as common
from spdf.cli.app import app
from spdf.extraction.ocr import registry
from spdf.extraction.ocr.cache import DB_NAME
from spdf.search import get_setting
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, make_text_pdf, maria, scanned_receipt

QUESTION = ("O texto lido das páginas escaneadas pode ficar guardado neste computador,\n"
            "criptografado, para as próximas buscas serem mais rápidas.\n"
            "O SearchPDF não envia seus documentos a ninguém.\n"
            "Guardar? [s/n]: ")
PROMPT = "Guardar? [s/n]: "
LATER = "Para mudar depois: spdf config set ocr.keep_text yes|no"
NOT_CHOSEN = ("ℹ O texto lido não será guardado: ainda não foi escolhido se ele pode ficar neste "
              "computador.\n  Para escolher: spdf config set ocr.keep_text yes (ou no)")
NOT_KEPT = ("✖ Preparar uma pasta serve para guardar o texto lido, e a opção atual é não guardar.\n"
            "  Para guardar: spdf config set ocr.keep_text yes")


@pytest.fixture(autouse=True)
def fake_ocr(monkeypatch):
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


@pytest.fixture
def scanned(tmp_path):
    root = tmp_path / "RH"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 2)
    make_text_pdf(root / "t.pdf", [maria(1)])
    return root


@pytest.fixture
def terminal(monkeypatch):
    """Someone at the keyboard: a terminal on the input and on the error output."""
    monkeypatch.setattr(common, "has_terminal", lambda: True)


def _cli(*args, answers=None):
    result = CliRunner().invoke(app, [*args, "-w", "1"], input=answers)
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        raise result.exception
    return result


def _find(root, *more, answers=None):
    return _cli("find", "-t", "maria jose", "-i", str(root), "--ocr", "--ocr-engine", "fake", *more,
                answers=answers)


def _kept(cache_dir):
    return (cache_dir / DB_NAME).exists()


def _choice():
    return get_setting("ocr.keep_text").value


# -- when it asks ---------------------------------------------------------------------------
@pytest.mark.parametrize("reply, value", [("s", "yes"), ("sim", "yes"), ("S", "yes"),
                                          ("n", "no"), ("não", "no"), ("nao", "no"),
                                          ("NÃO", "no")])
def test_the_answer_is_saved(terminal, scanned, isolated_ocr_cache, reply, value):
    r = _find(scanned, answers=f"{reply}\n")
    assert r.exit_code == 0
    assert r.stderr.startswith(QUESTION) and LATER in r.stderr
    assert _choice() == value
    assert _kept(isolated_ocr_cache) is (value == "yes")
    assert QUESTION not in _find(scanned).stderr  # asked once


def test_another_reply_asks_again(terminal, scanned):
    r = _find(scanned, answers="talvez\n\nn\n")
    assert r.stderr.count(PROMPT) == 3 and _choice() == "no"


def test_also_with_quiet(terminal, scanned):
    assert QUESTION in _find(scanned, "-q", answers="s\n").stderr


@pytest.mark.parametrize("config", ['[ocr]\nkeep_text = "yes"\n', '[ocr]\nkeep_text = "no"\n'])
def test_not_when_chosen(terminal, scanned, write_config, config):
    write_config(config)
    r = _find(scanned)
    assert QUESTION not in r.stderr and NOT_CHOSEN not in r.stderr and r.exit_code == 0


def test_not_without_ocr(terminal, scanned, isolated_ocr_cache):
    r = _cli("find", "-t", "maria jose", "-i", str(scanned))
    assert QUESTION not in r.stderr and _choice() == "ask"


def test_after_checking_the_options(terminal, scanned):
    r = _cli("find", "-t", "maria jose", "-i", str(scanned), "--ocr", "--ocr-engine", "nenhum",
             answers="s\n")
    assert r.exit_code == 2 and QUESTION not in r.stderr and _choice() == "ask"


def test_ctrl_c_saves_nothing(terminal, scanned, tmp_path, isolated_ocr_cache, monkeypatch):
    class Interrupted:
        def readline(self):
            raise KeyboardInterrupt

    monkeypatch.setattr(common, "sys", types.SimpleNamespace(stdin=Interrupted()))
    out = tmp_path / "saida"
    r = _cli("extract", "-t", "maria jose", "-i", str(scanned), "-o", str(out), "--ocr",
             "--ocr-engine", "fake")
    assert r.exit_code == 3 and "Interrompido" in r.stderr
    assert _choice() == "ask" and not out.exists() and not _kept(isolated_ocr_cache)


def test_the_end_of_the_input_is_an_interruption(terminal, scanned):
    r = _find(scanned, answers="")
    assert r.exit_code == 3 and _choice() == "ask"


# -- the commands ---------------------------------------------------------------------------
def test_extract(terminal, scanned, tmp_path):
    r = _cli("extract", "-t", "maria jose", "-i", str(scanned), "-o", str(tmp_path / "saida"),
             "--ocr", "--ocr-engine", "fake", answers="n\n")
    assert QUESTION in r.stderr and r.exit_code == 0 and _choice() == "no"


def test_extract_from_a_list_with_scanned_pages(terminal, scanned, tmp_path, write_config):
    lista = tmp_path / "lista.csv"
    write_config('[ocr]\nkeep_text = "yes"\n')
    assert _find(scanned, "--csv", str(lista)).exit_code == 0
    write_config("")
    r = _cli("extract", "--from-csv", str(lista), "-o", str(tmp_path / "saida"), answers="n\n")
    assert QUESTION in r.stderr and r.exit_code == 0 and _choice() == "no"


def test_a_list_without_scanned_pages_does_not_ask(terminal, scanned, tmp_path):
    lista = tmp_path / "lista.csv"
    assert _cli("find", "-t", "maria jose", "-i", str(scanned), "--csv", str(lista)).exit_code == 0
    r = _cli("extract", "--from-csv", str(lista), "-o", str(tmp_path / "saida"))
    assert QUESTION not in r.stderr and r.exit_code == 0


@pytest.mark.parametrize("dry_run", [(), ("--dry-run",)])
def test_fill_asks_too(terminal, scanned, isolated_ocr_cache, dry_run):
    """--dry-run as well: the text of its time sample is kept."""
    r = _cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake", *dry_run, answers="s\n")
    assert QUESTION in r.stderr and r.exit_code == 0 and _kept(isolated_ocr_cache)


@pytest.mark.parametrize("dry_run", [(), ("--dry-run",)])
def test_fill_answered_no(terminal, scanned, isolated_ocr_cache, dry_run):
    r = _cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake", *dry_run, answers="n\n")
    assert r.exit_code == 2 and NOT_KEPT in r.stderr and _choice() == "no"
    assert not _kept(isolated_ocr_cache)


# -- without a terminal -----------------------------------------------------------------------
def test_without_a_terminal_it_does_not_wait(run_spdf, scanned, isolated_ocr_cache):
    r = run_spdf("find", "-t", "maria jose", "-i", str(scanned), "--ocr", "-w", "1")
    assert QUESTION not in r.stderr and NOT_CHOSEN in r.stderr
    assert not _kept(isolated_ocr_cache) and _choice() == "ask"


def test_without_a_terminal_and_quiet(scanned, isolated_ocr_cache):
    r = _find(scanned, "-q")
    assert r.stderr == "" and r.exit_code == 0 and not _kept(isolated_ocr_cache)


def test_without_a_terminal_the_fill_stops(scanned, isolated_ocr_cache):
    r = _cli("ocr", "fill", "-i", str(scanned), "--ocr-engine", "fake")
    assert r.exit_code == 2 and NOT_KEPT in r.stderr and _choice() == "ask"
    assert not _kept(isolated_ocr_cache)


class _Stream:
    def __init__(self, tty):
        self.tty = tty

    def isatty(self):
        return self.tty


@pytest.mark.parametrize("stdin, stderr, expected", [(True, True, True), (True, False, False),
                                                     (False, True, False)])
def test_a_terminal_on_both(monkeypatch, stdin, stderr, expected):
    monkeypatch.setattr(sys, "stdin", _Stream(stdin))
    monkeypatch.setattr(sys, "stderr", _Stream(stderr))
    assert common.has_terminal() is expected


# -- the key -------------------------------------------------------------------------------
def test_choosing_no_with_text_kept(run_spdf, scanned, write_config):
    write_config('[ocr]\nkeep_text = "yes"\n')
    _find(scanned)
    r = run_spdf("config", "set", "ocr.keep_text", "no")
    assert "Há 2 páginas guardadas. Para apagar: spdf ocr clear" in r.stdout
    assert "  Guardar: não" in run_spdf("ocr").stdout


def test_choosing_no_without_text(run_spdf):
    r = run_spdf("config", "set", "ocr.keep_text", "no")
    assert r.code == 0 and "guardadas" not in r.stdout
