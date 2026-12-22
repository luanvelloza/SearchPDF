"""The "Preferências" tab, on the screen (013 US6 T079, FR-024, FR-027, FR-032 to FR-034)."""

from __future__ import annotations

import pytest

from spdf.extraction.ocr import registry
from spdf.search import default_workers, list_settings
from tests.fake_ocr import FakeEngine, FakeEntryPoint


@pytest.fixture(autouse=True)
def engines(monkeypatch):
    found = {"windows": FakeEntryPoint("windows", FakeEngine),
             "fake": FakeEntryPoint("fake", lambda: FakeEngine(ready=False))}
    monkeypatch.setattr(registry, "discover_engines", lambda: found)


def _value(name: str):
    return next(v.value for v in list_settings().settings if v.key.name == name)


def _open(janela):
    janela.page.locator("#aba-preferencias").click()
    janela.page.locator("#pref-ocr-dpi").wait_for()
    return janela.page


def _reload(janela):
    janela.page.reload()
    janela.page.wait_for_function("App.estado.opcoesLidas")


def test_an_invalid_value_is_refused_beside_the_field(janela):
    page = _open(janela)
    field = page.locator("#pref-ocr-dpi")
    field.fill("9999")
    field.press("Enter")
    error = page.locator("#erro-pref-ocr-dpi")
    error.wait_for()
    assert "72 a 600" in error.inner_text()
    assert "valor anterior continua valendo" in error.inner_text()
    assert field.input_value() == "9999" and field.get_attribute("aria-invalid") == "true"
    assert _value("ocr.dpi") == 300

    field.fill("200")
    field.press("Enter")
    page.locator("#pref-ocr-dpi-padrao").wait_for()
    assert error.count() == 0
    assert _value("ocr.dpi") == 200


def test_back_to_the_default(janela):
    page = _open(janela)
    page.locator("#pref-ocr-rotate").select_option("cw")
    back = page.locator("#pref-ocr-rotate-padrao")
    back.wait_for()
    assert _value("ocr.rotate") == "cw"
    back.focus()
    page.keyboard.press("Enter")
    back.wait_for(state="detached")
    assert _value("ocr.rotate") == "auto"
    assert page.locator("#pref-ocr-rotate").input_value() == "auto"
    assert janela.focused == "pref-ocr-rotate"


def test_a_new_default_reaches_the_search_form(janela):
    page = _open(janela)
    page.locator("#pref-fuzzy-enabled").press("Space")
    page.locator("#pref-fuzzy-enabled-padrao").wait_for()
    assert _value("fuzzy.enabled") is True
    page.wait_for_function("App.estado.form.aproximada === true")


def test_workers(janela):
    page = _open(janela)
    workers = page.locator("#pref-run-workers")
    assert workers.input_value() == "1"  # the configuration of these tests
    assert "Automático (" in workers.locator("option").first.inner_text()
    workers.select_option("auto")
    page.locator("#pref-run-workers-padrao").wait_for(state="detached")
    assert _value("run.workers") == "auto"
    workers.select_option("1")
    page.locator("#pref-run-workers-padrao").wait_for()
    assert default_workers() == 1


def test_an_engine_that_is_not_ready_says_how_to_fix_it(janela):
    page = _open(janela)
    page.locator("#pref-ocr-engine").select_option("fake")
    page.locator("#pref-ocr-engine-padrao").wait_for()
    assert "não está pronto" in page.locator(".pref-linha", has=page.locator(
        "#pref-ocr-engine")).locator(".descricao").inner_text()


def test_the_theme_is_applied_at_once(janela, store):
    page = _open(janela)
    background = "getComputedStyle(document.querySelector('.app')).backgroundColor"
    before = page.evaluate(background)
    page.locator("#tema-escuro").click()
    page.wait_for_function("document.getElementById('tema-escuro').ariaPressed === 'true'")
    assert page.evaluate(background) != before
    assert store.prefs().tema == "escuro"
    _reload(janela)
    assert page.evaluate(background) != before


def test_history(janela, store, tmp_path):
    store.remember_run(str(tmp_path), None, "Maria")
    _reload(janela)
    page = _open(janela)
    remember = page.locator("#pref-lembrarTermos")
    assert remember.is_checked()
    remember.press("Space")
    page.wait_for_function("App.estado.prefs.lembrarTermos === false")
    assert store.history().termos == () and store.history().pastas_pdf
    page.locator("#btn-apagar-historico").click()
    page.locator("[role=dialog]").wait_for()
    assert janela.focused == "dialogo-b0"  # Cancelar
    page.locator("#dialogo-b1").click()
    page.locator("#btn-apagar-historico[disabled]").wait_for()
    assert store.history().pastas_pdf == ()


def test_technical_records(janela, store):
    janela.api._records.error("teste", RuntimeError("falhou"))
    page = _open(janela)
    page.locator("#pref-log").press("Space")
    page.wait_for_function("App.estado.prefs.log === true")
    assert store.prefs().log_completo
    page.locator("#btn-apagar-registros").click()
    page.locator("#dialogo-b1").click()
    page.locator("#btn-apagar-registros[disabled]").wait_for()
    assert janela.api.records() == {"bytes": 0, "files": 0}


def test_an_unreadable_file_warns_and_can_start_again(janela, write_config, isolated_config):
    write_config("isto não é = [toml")
    _reload(janela)
    page = janela.page
    notice = page.locator("#aviso-preferencias")
    assert "não puderam ser lidas" in notice.inner_text()
    page.locator("#btn-ver-preferencias").click()
    page.locator("#problema-preferencias").wait_for()
    # Nothing is written over the file without asking.
    page.locator("#pref-ocr-dpi").fill("200")
    page.locator("#pref-ocr-dpi").press("Enter")
    page.locator("[role=dialog]").wait_for()
    assert "nada foi mudado" in page.locator("[role=dialog]").inner_text()
    page.keyboard.press("Escape")
    page.locator("#btn-recomecar-prefs").click()
    page.locator("#problema-preferencias").wait_for(state="detached")
    assert list(isolated_config.glob("*.bak"))
    page.locator("#aba-procurar").click()
    assert notice.count() == 0


def test_invalid_keys_are_named_and_the_notice_can_be_closed(janela, write_config):
    write_config("[ocr]\ndpi = 9999\n")
    _reload(janela)
    page = janela.page
    page.locator("#btn-fechar-aviso-prefs").click()
    assert page.locator("#aviso-preferencias").count() == 0
    _open(janela)
    assert "Resolução da leitura" in page.locator("#problema-preferencias").inner_text()


# -- "Sobre" (014 FR-019, contracts/janela.md §2) ----------------------------------------------
def test_about_shows_the_version_and_opens_the_links_by_name(janela):
    from spdf import __version__
    from spdf.shared import links

    page = _open(janela)
    assert __version__ in page.locator("#versao-app").inner_text()
    page.locator("#link-privacy").click()
    page.wait_for_function("document.activeElement && document.activeElement.id === 'link-privacy'")
    page.locator("#link-project").click()
    for _ in range(50):
        if len(janela.opened) >= 2:
            break
        page.wait_for_timeout(100)
    assert janela.opened[-2:] == [links.PRIVACY_POLICY, links.PROJECT_PAGE]
    assert page.locator("#endereco-link").count() == 0
    assert "não são criptografados" in page.locator(".tela").inner_text()


def test_a_link_the_browser_does_not_open_shows_the_address_to_copy(janela):
    from spdf.shared import links

    def fails(_address):
        raise OSError("sem navegador")

    janela.api._startfile = fails
    page = _open(janela)
    page.locator("#link-privacy").click()
    field = page.locator("#endereco-link")
    field.wait_for()
    assert field.input_value() == links.PRIVACY_POLICY
    assert field.evaluate("el => el === document.activeElement && el.readOnly")
    assert "O navegador não abriu" in page.locator(".endereco-link").inner_text()
