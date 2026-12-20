"""The notice about the readable text of an older version (014, contracts/janela.md §4)."""

from tests.unit.extraction.ocr.test_legacy import leftovers, make_old_cache


def test_the_notice_appears_once(janela, isolated_ocr_cache):
    page = janela.page
    assert page.locator("#aviso-texto-antigo").count() == 0
    make_old_cache(isolated_ocr_cache, 3)
    janela.api._clean_legacy_data(janela.api._search_module())   # as a new opening does
    page.evaluate("async () => { App.aplicarOpcoes(await Ponte.chamar('options')); App.render(); }")
    notice = page.locator("#aviso-texto-antigo")
    assert "não era criptografado" in notice.inner_text()
    page.locator("#btn-entendi-texto-antigo").press("Enter")
    assert notice.count() == 0 and janela.focused == "termo"
    page.evaluate("async () => { App.aplicarOpcoes(await Ponte.chamar('options')); App.render(); }")
    assert notice.count() == 0                                   # not again in this window
    assert leftovers(isolated_ocr_cache) == []
