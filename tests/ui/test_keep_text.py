"""Keep the text read? on the screen (014, contracts/janela.md §1 to §3): asked before the
first reading of scanned pages, changed in the Preferences, and preparing a folder with "Não"."""

from __future__ import annotations

import pytest

from spdf.extraction.ocr import registry
from spdf.extraction.ocr.cache import DB_NAME
from spdf.search import get_setting
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

TITLE = "Guardar o texto das páginas escaneadas?"


@pytest.fixture
def scanned(tmp_path):
    root = tmp_path / "RH"
    make_scanned_pdf(root / "ponto.pdf", [scanned_receipt()] * 3)
    return root


@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: fake)})
    return fake


def _open(janela, write_config, keep=None):
    keep_line = f'keep_text = "{keep}"\n' if keep else ""
    write_config(f'[run]\nworkers = 1\n[ocr]\nengine = "fake"\nenabled = true\n{keep_line}')
    janela.page.reload()
    janela.page.wait_for_function("App.estado.opcoesLidas")
    return janela


@pytest.fixture
def janela_ocr(engine, janela, write_config, scanned, tmp_path):
    """The window with the OCR on, the form filled and nobody chose yet."""
    _open(janela, write_config)
    janela.fill("maria jose", scanned, tmp_path / "saida")
    return janela


def _extract(janela):
    janela.page.locator("#btn-extrair").focus()
    janela.page.keyboard.press("Enter")
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for()
    return dialog


def _choice():
    return get_setting("ocr.keep_text").value


def test_asked_before_the_search(janela_ocr, engine, isolated_ocr_cache):
    page = janela_ocr.page
    dialog = _extract(janela_ocr)
    text = dialog.inner_text()
    assert TITLE in text and "não envia seus documentos" in text and "nas Preferências" in text
    assert janela_ocr.focused == "dialogo-titulo"   # no answer is chosen by Enter alone
    page.keyboard.press("Enter")
    assert dialog.is_visible() and engine.calls == []
    labels = [page.locator(f"#dialogo-b{i}").inner_text() for i in (0, 1)]
    assert labels == ["Guardar", "Não guardar"]
    classes = [page.locator(f"#dialogo-b{i}").get_attribute("class") for i in (0, 1)]
    assert classes[0] == classes[1]                  # the same weight


def test_guardar_with_the_keyboard(janela_ocr, isolated_ocr_cache):
    page = janela_ocr.page
    _extract(janela_ocr)
    janela_ocr.tab_to("dialogo-b0")
    page.keyboard.press("Enter")
    assert "3 páginas extraídas" in janela_ocr.wait_summary()
    assert _choice() == "yes" and (isolated_ocr_cache / DB_NAME).exists()


def test_nao_guardar(janela_ocr, isolated_ocr_cache):
    _extract(janela_ocr)
    janela_ocr.page.locator("#dialogo-b1").click()
    janela_ocr.wait_summary()
    assert _choice() == "no" and list(isolated_ocr_cache.iterdir()) == []


@pytest.mark.parametrize("how", ["esc", "x", "outside"])
def test_giving_up_starts_nothing(janela_ocr, engine, how):
    page = janela_ocr.page
    dialog = _extract(janela_ocr)
    if how == "esc":
        page.keyboard.press("Escape")
    elif how == "x":
        page.locator("#dialogo-x").click()
    else:
        page.locator(".veu").click(position={"x": 5, "y": 5})
    assert dialog.count() == 0 and engine.calls == [] and _choice() == "ask"
    assert janela_ocr.focused == "btn-extrair"
    assert page.evaluate("App.estado.tela") == "procurar"


def test_asked_once(janela_ocr, engine):
    page = janela_ocr.page
    _extract(janela_ocr)
    page.locator("#dialogo-b1").click()
    janela_ocr.wait_summary()
    page.evaluate("App.irPara('procurar', 'procurar')")
    page.locator("#btn-extrair").focus()
    page.keyboard.press("Enter")
    page.locator("#titulo-resumo").wait_for(state="detached")
    janela_ocr.wait_summary()
    assert janela_ocr.calls.count("set_keep_text") == 1
    assert janela_ocr.calls.count("start_run") == 3  # refused once, then two searches


# -- the Preferences (§2) ----------------------------------------------------------------------
def _preferences(janela):
    janela.page.locator("#aba-preferencias").click()
    janela.page.locator("#pref-ocr-keep_text").wait_for()
    return janela.page.locator("#pref-ocr-keep_text")


def _keep_three_pages(janela, scanned):
    janela.api.set_keep_text("yes")
    from spdf.search import SearchRequest, prepare_fill, run_fill

    run_fill(prepare_fill(SearchRequest(term="", input_dir=str(scanned), workers=1)).options)
    janela.page.evaluate("async () => App.aplicarOpcoes(await Ponte.chamar('options'))")


def test_the_option_in_the_preferences(engine, janela, write_config):
    _open(janela, write_config)
    select = _preferences(janela)
    assert select.input_value() == "ask"
    assert [o.strip() for o in select.locator("option").all_inner_texts()] == ["Perguntar", "Sim", "Não"]
    select.select_option("yes")
    janela.page.wait_for_function("App.estado.guardarTexto === 'yes'")
    assert _choice() == "yes"


@pytest.mark.parametrize("button, kept", [("Manter", 3), ("Apagar", 0)])
def test_changing_to_no_with_text_kept(engine, janela, write_config, scanned, button, kept):
    _open(janela, write_config, keep="yes")
    _keep_three_pages(janela, scanned)
    select = _preferences(janela)
    select.select_option("no")
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for()
    assert "Apagar também o que já está guardado (3 páginas)?" in dialog.inner_text()
    dialog.get_by_role("button", name=button).click()
    janela.page.wait_for_function("App.estado.guardarTexto === 'no'")
    assert _choice() == "no" and janela.api.options()["kept_pages"] == kept
    assert janela.focused == "pref-ocr-keep_text"


def test_esc_keeps_the_value_before(engine, janela, write_config, scanned):
    _open(janela, write_config, keep="yes")
    _keep_three_pages(janela, scanned)
    _preferences(janela).select_option("no")
    janela.page.locator("[role=dialog]").wait_for()
    janela.page.keyboard.press("Escape")
    assert _choice() == "yes" and janela.page.locator("#pref-ocr-keep_text").input_value() == "yes"


# -- preparing a folder with "Não" (§3) ---------------------------------------------------------
def test_preparing_with_no(engine, janela, write_config, scanned):
    _open(janela, write_config, keep="no")
    page = janela.page
    page.locator("#aba-escaneadas").click()
    page.locator("#pasta-escaneadas").fill(str(scanned))
    page.locator("#pasta-escaneadas").press("Enter")
    dialog = page.locator("[role=dialog]")
    dialog.wait_for()
    assert "você escolheu não guardar" in dialog.inner_text() and engine.calls == []
    dialog.get_by_role("button", name="Passar a guardar").click()
    question = page.get_by_role("button", name="Continuar")  # the pages after the time sample
    question.wait_for(timeout=60_000)
    question.click()
    page.locator("#resultado-preparo").wait_for(timeout=60_000)
    assert _choice() == "yes" and janela.api.options()["kept_pages"] == 3


def test_preparing_with_no_and_cancel(engine, janela, write_config, scanned):
    _open(janela, write_config, keep="no")
    page = janela.page
    page.locator("#aba-escaneadas").click()
    page.locator("#pasta-escaneadas").fill(str(scanned))
    page.locator("#pasta-escaneadas").press("Enter")
    page.locator("[role=dialog]").get_by_role("button", name="Cancelar").click()
    assert page.locator("[role=dialog]").count() == 0 and _choice() == "no"
    assert engine.calls == [] and janela.focused == "pasta-escaneadas"
