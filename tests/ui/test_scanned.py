"""Preparing a folder and the text kept, on the screen (013 US5 T075, FR-022, FR-023)."""

from __future__ import annotations

import pytest

from spdf.extraction.ocr import registry
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

# The person chose to keep the text read (014): preparing a folder keeps it.
pytestmark = pytest.mark.usefixtures("keeps_text")


@pytest.fixture(scope="module")
def scanned(tmp_path_factory):
    root = tmp_path_factory.mktemp("escaneados") / "Ponto"
    for name in ("janeiro", "fevereiro"):
        make_scanned_pdf(root / f"{name}.pdf",
                         [scanned_receipt(f"Nome {name} {n}") for n in range(6)])
    return root


@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: fake)})
    return fake


@pytest.fixture
def aba(engine, janela, write_config):
    """The "Páginas escaneadas" tab, with the fake engine chosen in the preferences."""
    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\n')
    page = janela.page
    page.reload()
    page.wait_for_function("App.estado.opcoesLidas")
    page.locator("#aba-escaneadas").click()
    page.locator("#tabela-motores").wait_for()
    return janela


def _prepare(janela, folder):
    page = janela.page
    page.locator("#pasta-escaneadas").fill(str(folder))
    page.locator("#pasta-escaneadas").press("Enter")


def _question(janela) -> str:
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for(timeout=60_000)
    return dialog.inner_text()


def _result(janela) -> str:
    block = janela.page.locator("#resultado-preparo")
    block.wait_for(timeout=60_000)
    return block.inner_text()


def test_prepare_a_folder(aba, scanned):
    page = aba.page
    assert "em uso" in page.locator("#tabela-motores").inner_text()
    assert page.locator("#btn-apagar-cache").is_disabled()
    _prepare(aba, scanned)
    question = _question(aba)
    assert "páginas escaneadas?" in question and "menos de 1 min" in question
    assert aba.focused == "dialogo-b1"  # Continuar
    page.keyboard.press("Enter")
    assert "Pasta pronta" in _result(aba) and "12 páginas lidas" in _result(aba)
    page.wait_for_function("document.getElementById('tabela-motores').innerText.includes('12')")
    assert not page.locator("#btn-apagar-cache").is_disabled()

    _prepare(aba, scanned)  # nothing left: no question
    page.wait_for_function("document.getElementById('resultado-preparo')?.innerText"
                           ".includes('já lidas antes')", timeout=60_000)


def test_not_now_and_continue_later(aba, scanned):
    page = aba.page
    _prepare(aba, scanned)
    _question(aba)
    page.keyboard.press("Escape")  # "Agora não"
    assert "ainda não lidas" in _result(aba)
    assert aba.focused == "btn-continuar-preparo"
    page.keyboard.press("Enter")
    _question(aba)
    page.keyboard.press("Enter")
    page.wait_for_function("document.getElementById('resultado-preparo')?.innerText"
                           ".includes('Pasta pronta')", timeout=60_000)


def test_delete_the_text(aba, scanned):
    page = aba.page
    _prepare(aba, scanned)
    _question(aba)
    page.keyboard.press("Enter")
    _result(aba)
    page.wait_for_function("!document.getElementById('btn-apagar-cache').disabled")
    page.locator("#btn-apagar-cache").click()
    assert "Apagar o texto já lido?" in _question(aba)
    assert aba.focused == "dialogo-b0"  # Cancelar is the safe default
    page.keyboard.press("Escape")
    assert aba.focused == "btn-apagar-cache"
    page.keyboard.press("Enter")
    page.locator("#dialogo-b1").click()
    page.wait_for_function("document.getElementById('btn-apagar-cache').disabled")
    assert "Texto apagado" in page.locator(".mensagem-rapida").inner_text()


def test_errors(aba, engine, scanned, tmp_path):
    page = aba.page
    _prepare(aba, tmp_path / "nao existe")
    page.locator("#erro-pasta-escaneadas").wait_for()
    assert "não existe" in page.locator("#erro-pasta-escaneadas").inner_text()
    assert aba.focused == "pasta-escaneadas"

    engine.ready = False  # how to install, only when the OCR is asked for
    _prepare(aba, scanned)
    assert "depende dele" in _question(aba)
    page.keyboard.press("Enter")
    assert page.locator("#erro-pasta-escaneadas").count() == 0

    page.locator("#aba-procurar").click()
    assert page.locator("#termo").is_visible()
