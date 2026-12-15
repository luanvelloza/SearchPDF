"""Extract with the keyboard only, from the term to the result folder (013 US1, SC-011)."""

from pathlib import Path


def test_extract_with_the_keyboard_only(janela, clean_tree, tmp_path):
    out = tmp_path / "saida"
    janela.fill("maria jose", clean_tree.root, out)
    janela.page.keyboard.press("Enter")  # Enter in any field extracts
    assert janela.wait_summary() == "3 páginas extraídas de 2 PDFs"
    assert janela.focused == "btn-abrir-pasta"
    janela.page.keyboard.press("Enter")
    [run_dir] = out.iterdir()
    janela.page.wait_for_function("true")
    assert janela.opened == [str(run_dir)]
    assert {p.suffix for p in run_dir.iterdir()} == {".pdf", ".csv"}

    janela.tab_to("btn-relatorio")
    janela.page.keyboard.press("Enter")
    janela.tab_to("gerado-0")
    janela.page.keyboard.press("Enter")
    janela.page.wait_for_function("true")
    assert [Path(p).suffix for p in janela.opened] == ["", ".csv", ".pdf"]


def test_history_suggestions_with_the_keyboard(janela, clean_tree, tmp_path):
    janela.fill("maria jose", clean_tree.root, tmp_path / "saida")
    janela.page.keyboard.press("Enter")
    janela.wait_summary()
    janela.tab_to("btn-nova")
    janela.page.keyboard.press("Enter")
    assert janela.focused == "termo"
    janela.page.keyboard.press("Delete")
    janela.page.keyboard.press("ArrowDown")  # open
    janela.page.keyboard.press("ArrowDown")  # first
    janela.page.keyboard.press("Enter")      # choose, without starting a search
    assert janela.page.locator("#termo").input_value() == "maria jose"
    assert janela.calls.count("start_run") == 1


def test_missing_folders_cannot_be_chosen(janela, clean_tree, tmp_path):
    gone = tmp_path / "sumiu"
    gone.mkdir()
    janela.store.remember_run(str(gone), str(tmp_path / "saida"), "ana")
    janela.store.remember_run(str(clean_tree.root), str(tmp_path / "saida"), "ana")
    gone.rmdir()
    janela.page.reload()
    page = janela.page
    page.locator("#pasta").wait_for()
    assert page.locator("#pasta").input_value() == str(clean_tree.root)  # the last one
    page.locator("#btn-ultimas-pastas").click()
    option = page.locator("#sug-pasta [role=option]", has_text="sumiu")
    assert option.get_attribute("aria-disabled") == "true" and "não encontrada" in option.inner_text()
    option.click(force=True)
    assert page.locator("#pasta").input_value() == str(clean_tree.root)


def test_help_opens_and_closes_with_the_keyboard(janela):
    janela.page.locator("#termo").focus()
    janela.tab_to("ajuda-ocr")
    janela.page.keyboard.press("Enter")
    assert janela.page.locator("#balao-ocr").is_visible()
    janela.page.keyboard.press("Escape")
    assert janela.page.locator("#balao-ocr").count() == 0 and janela.focused == "ajuda-ocr"


def test_changed_options_are_counted(janela):
    page = janela.page
    assert page.locator(".etiqueta").count() == 0
    page.locator("#btn-mais").click()
    page.locator("#porPagina").check()
    page.locator("#modo-exata").check()
    page.locator("#btn-mais").click()  # closed, the label still shows
    assert page.locator(".etiqueta").inner_text() == "2 alteradas"


def test_drop_fills_the_field(janela, clean_tree, tmp_path):
    page = janela.page

    def drop(*paths):
        page.evaluate("(paths) => window.searchpdf.onDrop({ paths })", [str(p) for p in paths])

    drop(clean_tree.root)
    assert page.locator("#pasta").input_value() == str(clean_tree.root)
    drop(clean_tree.root, tmp_path)
    assert "uma pasta só" in page.locator(".mensagem-rapida").inner_text()
    drop()
    assert "Escolher" in page.locator(".mensagem-rapida").inner_text()
    drop(clean_tree.root / "2025/03-Marco/folha.pdf")
    page.locator("#erro-pasta").wait_for()
    assert "não uma pasta" in janela.errors()["pasta"]
