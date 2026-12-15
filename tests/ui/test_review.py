"""Review before extracting and saved lists, on the screen (013 US3 T059, FR-016 to FR-018)."""

from __future__ import annotations

import pytest

from tests.conftest import FUZZY_TERM


@pytest.fixture
def revisao(janela, fuzzy_tree, tmp_path, write_config):
    """The list of a review with exact and approximate pages."""
    write_config("[run]\nworkers = 1\n[fuzzy]\nenabled = true\n")
    janela.page.reload()
    janela.page.wait_for_function("App.estado.opcoesLidas")
    janela.fill(FUZZY_TERM, fuzzy_tree.root, tmp_path / "saida")
    janela.tab_to("btn-revisar")
    janela.page.keyboard.press("Enter")
    janela.page.locator("#lista-tabela").wait_for(timeout=60_000)
    return janela


def _rows(janela) -> list[dict]:
    """What the state has and what the screen shows, row by row."""
    return janela.page.evaluate("""() => Array.from(document.querySelectorAll('#lista-corpo [role=row]'))
        .map((r) => ({ id: r.id, atual: r.classList.contains('atual'),
                       marcada: r.querySelector('input').checked, texto: r.innerText }))""")


def _count(janela) -> str:
    return janela.page.locator("#lista-contagem").inner_text()


def _button(janela) -> str:
    return janela.page.locator("#btn-extrair-marcadas").inner_text()


def test_every_page_comes_marked_and_the_keyboard_walks(revisao):
    janela, page = revisao, revisao.page
    rows = _rows(janela)
    total = len(rows)
    assert total > 3 and all(r["marcada"] for r in rows)
    assert janela.focused == "lista-tabela"
    assert _count(janela) == f"{total} de {total} marcadas"
    assert _button(janela) == f"Extrair as {total} páginas marcadas"
    assert "folha.pdf" in rows[0]["texto"] and "exato" in rows[0]["texto"]
    assert any("aprox." in r["texto"] and "%" in r["texto"] for r in rows)

    keyboard = page.keyboard
    keyboard.press("ArrowDown")
    assert [r["atual"] for r in _rows(janela)].index(True) == 1
    assert page.locator("#lista-tabela").get_attribute("aria-activedescendant") == "linha-1"
    keyboard.press("Space")
    assert _rows(janela)[1]["marcada"] is False
    assert _button(janela) == f"Extrair as {total - 1} páginas marcadas"
    keyboard.press("End")
    assert _rows(janela)[-1]["atual"]
    keyboard.press("Home")
    assert _rows(janela)[0]["atual"] and janela.focused == "lista-tabela"


def test_mark_all_none_and_the_approximate_ones(revisao):
    janela, page = revisao, revisao.page
    total = len(_rows(janela))
    page.locator("#btn-desmarcar-aprox").click()
    rows = _rows(janela)
    assert all(r["marcada"] == ("aprox." not in r["texto"]) for r in rows)
    exact = sum(r["marcada"] for r in rows)
    assert _count(janela) == f"{exact} de {total} marcadas"

    page.locator("#btn-desmarcar-todas").click()
    assert _button(janela) == "Nenhuma página marcada"
    button = page.locator("#btn-extrair-marcadas")
    assert button.get_attribute("aria-disabled") == "true"
    assert "Marque ao menos uma página" in page.locator("#dica-marcar").inner_text()
    button.click(force=True)
    assert page.locator("#lista-tabela").is_visible() and "start_run" in janela.calls
    assert janela.calls.count("start_run") == 1

    page.locator("#btn-marcar-todas").click()
    page.locator("#filtro-aprox").click()
    rows = _rows(janela)
    assert len(rows) == total - exact and all("aprox." in r["texto"] for r in rows)
    assert _count(janela) == f"{total} de {total} marcadas"


def test_a_click_on_the_box_marks_and_on_the_row_only_chooses(revisao):
    janela, page = revisao, revisao.page
    page.locator("#linha-2 input").click()
    assert _rows(janela)[2] == {**_rows(janela)[2], "marcada": False, "atual": True}
    page.locator("#linha-1 .arquivo").click()
    rows = _rows(janela)
    assert rows[1]["atual"] and rows[1]["marcada"] and janela.focused == "lista-tabela"


def test_extract_the_marked_pages(revisao, tmp_path):
    janela, page = revisao, revisao.page
    page.keyboard.press("Space")  # the first one is out
    left = len(_rows(janela)) - 1
    janela.tab_to("btn-extrair-marcadas")
    page.keyboard.press("Enter")
    assert janela.wait_summary().startswith(f"{left} páginas extraídas de ")
    assert "não incluídas" not in page.locator(".numeros").inner_text()
    assert list((tmp_path / "saida").rglob("relatorio.csv"))

    page.locator("#btn-lista").click()  # the list is still there, with the marks
    assert _count(janela).startswith(f"{left} de ")
    page.locator("#btn-fechar-lista").click()  # extracted: nothing to lose, no question
    assert janela.focused == "termo"


def test_an_output_inside_the_input_is_fixed_without_leaving_the_list(revisao, fuzzy_tree,
                                                                      tmp_path):
    janela, page = revisao, revisao.page
    janela.dialogs.answer = str(fuzzy_tree.root)
    page.locator("#btn-trocar-destino").click()
    page.wait_for_function("(p) => document.getElementById('lista-destino').innerText === p",
                           arg=str(fuzzy_tree.root))
    page.locator("#btn-extrair-marcadas").click()
    dialog = page.locator("[role=dialog]")
    dialog.wait_for()
    assert "dentro da pasta dos PDFs" in dialog.inner_text()
    janela.dialogs.answer = str(tmp_path / "outra")
    page.keyboard.press("Enter")  # "Escolher a pasta…"
    assert "extraídas" in janela.wait_summary()
    assert list((tmp_path / "outra").rglob("*.pdf"))


def test_closing_a_review_asks_first(revisao):
    janela, page = revisao, revisao.page
    page.locator("#btn-fechar-lista").click()
    assert "Fechar a lista sem extrair?" in page.locator("[role=dialog]").inner_text()
    page.keyboard.press("Enter")  # "Continuar na lista" is the default
    assert page.locator("#lista-tabela").is_visible()
    page.locator("#btn-fechar-lista").click()
    page.locator("[role=dialog] button", has_text="Fechar a lista").click()
    assert janela.focused == "termo"


def test_the_other_tabs_come_back_to_the_list(revisao):
    page = revisao.page
    page.keyboard.press("Space")
    before = _count(revisao)
    page.locator("#aba-escaneadas").click()
    page.locator("#aba-procurar").click()
    assert _count(revisao) == before


def test_save_and_open_again(revisao, tmp_path):
    janela, page = revisao, revisao.page
    page.keyboard.press("Space")
    left = len(_rows(janela)) - 1
    saved = tmp_path / "minha lista.csv"
    janela.dialogs.answer = str(saved)
    page.locator("#btn-salvar-lista").click()
    page.locator(".mensagem-rapida", has_text="Lista salva").wait_for()
    assert len(saved.read_text(encoding="utf-8-sig").splitlines()) == left + 1
    page.locator("#btn-salvar-lista").click()  # the same name again
    dialog = page.locator("[role=dialog]")
    dialog.wait_for()
    assert "Já existe um arquivo" in dialog.inner_text()
    page.keyboard.press("Enter")

    text = saved.read_text(encoding="utf-8-sig").splitlines()
    text[1] = text[1].replace(";exato;", ";talvez;").replace(";aproximado;", ";talvez;")
    saved.write_bytes("\r\n".join([*text, ""]).encode("utf-8-sig"))
    page.locator("#btn-fechar-lista").click()  # saved: no question
    page.locator("#btn-abrir-lista").click()
    page.locator("#aviso-lista").wait_for(timeout=60_000)
    assert page.locator("#titulo-lista").inner_text() == "Lista: minha lista.csv"
    notice = page.locator("#aviso-lista").inner_text()
    assert "1 linha da lista não será extraída" in notice and "linha 2" in notice
    rows = _rows(janela)
    assert len(rows) == left - 1 and all(r["marcada"] for r in rows)
    page.locator("#btn-fechar-lista").click()  # nothing changed: no question
    assert janela.focused == "termo"


def test_an_unusable_list(janela, tmp_path):
    (tmp_path / "ruim.csv").write_text("nome;caminho\nx;y\n", encoding="utf-8")
    janela.dialogs.answer = str(tmp_path / "ruim.csv")
    janela.page.locator("#btn-abrir-lista").click()
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for()
    text = dialog.inner_text()
    assert "Esta lista não pode ser usada" in text and "colunas obrigatórias" in text
    assert "spdf" not in text


def test_a_review_that_finds_nothing_shows_the_summary(janela, clean_tree, tmp_path):
    janela.fill("ninguem com este nome", clean_tree.root, tmp_path / "saida")
    janela.page.locator("#btn-revisar").click()
    assert janela.wait_summary() == "Nenhuma página encontrada"


def test_pdfs_not_verified_are_on_the_list(janela, sample_tree, tmp_path):
    """Principle III: the review says what it could not read, before extracting."""
    janela.fill("maria jose", sample_tree.root, tmp_path / "saida")
    janela.page.locator("#btn-revisar").click()
    janela.page.locator("#lista-tabela").wait_for(timeout=60_000)
    notices = janela.page.locator("#lista-avisos").inner_text()
    assert "PDFs não verificados" in notices and "protegido por senha" in notices
    assert "sem texto" in notices
    assert janela.page.locator("#lista-tabela").bounding_box()["height"] > 150
