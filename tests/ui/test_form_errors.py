"""Form errors beside the field, with the focus on it; nothing starts (013 US1, FR-007)."""

import pytest


def _start_with_error(janela, field):
    """Click "Extrair páginas" and wait for the error of ``field``."""
    janela.page.locator("#btn-extrair").click()
    janela.page.wait_for_function(
        "(id) => document.activeElement.id === id && document.getElementById('erro-' + id)",
        arg=field)
    assert janela.page.locator("#btn-parar").count() == 0  # nothing started
    return janela.errors()[field]


def test_errors_at_the_start(janela, clean_tree, tmp_path):
    page = janela.page
    assert "Escolha a pasta" in _start_with_error(janela, "pasta")
    page.locator("#pasta").fill(str(clean_tree.root))
    assert "Digite o que procurar" in _start_with_error(janela, "termo")
    page.locator("#termo").fill("maria jose")
    page.locator("#destino").fill(str(clean_tree.root / "saida"))
    assert "não pode ficar dentro" in _start_with_error(janela, "destino")
    page.locator("#destino").fill("")
    assert "onde salvar" in _start_with_error(janela, "destino")
    assert not (clean_tree.root / "saida").exists()
    assert janela.store.history().termos == ()  # a refused search is not remembered


@pytest.mark.parametrize("value", ["101", "abc"])
def test_threshold_error_opens_more_options(janela, clean_tree, tmp_path, value):
    page = janela.page
    janela.fill("maria jose", clean_tree.root, tmp_path / "saida")
    page.locator("#btn-mais").click()
    page.locator("#aproximada").check()
    page.locator("#limiar").fill(value)
    assert "0 a 100" in _start_with_error(janela, "limiar")


def test_leaving_a_field_checks_only_that_field(janela, tmp_path):
    """The folder is wrong and the term still empty: only the folder is pointed out."""
    page = janela.page
    page.locator("#pasta").fill(str(tmp_path / "não existe"))
    page.locator("#destino").focus()
    page.locator("#erro-pasta").wait_for()
    assert set(janela.errors()) == {"pasta"}
    assert janela.focused == "destino"  # the check does not steal the focus
    page.locator("#pasta").press("End")
    page.keyboard.type("x")
    assert janela.errors() == {}  # typing takes the error away


def test_bad_regex_is_explained(janela):
    page = janela.page
    page.locator("#btn-mais").click()
    page.locator("#modo-regex").check()
    page.locator("#termo").fill("maria(")
    page.locator("#pasta").focus()
    page.locator("#erro-termo").wait_for()
    assert "expressão regular" in janela.errors()["termo"]


def test_leaving_a_field_by_clicking_extract_keeps_the_click(janela, clean_tree, tmp_path):
    page = janela.page
    page.locator("#termo").fill("maria jose")
    page.locator("#destino").fill(str(tmp_path / "saida"))
    page.locator("#pasta").fill(str(clean_tree.root))
    page.locator("#btn-extrair").click()
    assert janela.wait_summary() == "3 páginas extraídas de 2 PDFs"


def test_missing_engine_beside_the_switch(janela, monkeypatch):
    from spdf.extraction.ocr import registry

    monkeypatch.setattr(registry, "discover_engines", dict)
    page = janela.page
    page.reload()
    page.wait_for_function("App.estado.opcoesLidas")
    page.locator("label", has_text="Incluir páginas escaneadas").first.click()
    page.locator("#erro-ocr").wait_for()
    assert "não está pronto" in janela.errors()["ocr"]


def test_unexpected_error_offers_the_details(janela, clean_tree, tmp_path, monkeypatch):
    """T042: a simple message; "Ver detalhes" opens the record; no technical text."""
    def broken(*args, **kwargs):
        raise RuntimeError("falha técnica de teste")

    monkeypatch.setattr(janela.api._search_module(), "run_extract", broken)
    janela.fill("maria jose", clean_tree.root, tmp_path / "saida")
    page = janela.page
    page.keyboard.press("Enter")
    dialog = page.locator("[role=dialog]")
    dialog.wait_for()
    assert "Algo deu errado" in dialog.inner_text()
    assert "falha técnica" not in dialog.inner_text() and "RuntimeError" not in dialog.inner_text()
    dialog.get_by_text("Ver detalhes").click()
    page.wait_for_function("true")
    [details] = janela.opened
    assert "falha técnica de teste" in open(details, encoding="utf-8").read()
    page.keyboard.press("Escape")
    assert dialog.count() == 0 and page.locator("#termo").input_value() == "maria jose"


def test_unexpected_error_without_a_record_has_no_link(janela, clean_tree, tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("x")

    monkeypatch.setattr(janela.api._search_module(), "run_extract", broken)
    monkeypatch.setattr(janela.api._records, "error", lambda operation, exc: None)
    janela.fill("maria jose", clean_tree.root, tmp_path / "saida")
    janela.page.keyboard.press("Enter")
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for()
    assert "Ver detalhes" not in dialog.inner_text()
