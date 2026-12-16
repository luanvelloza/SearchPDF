"""Small screens, the dark theme and the Windows text size (013 T083, FR-029, FR-030, SC-010)."""

from __future__ import annotations

import pytest

from spdf.gui import winsys
from tests.conftest import FUZZY_TERM

# Cut or hidden content: an element wider than its box, or a button outside the window.
CUT = """() => {
  const ruins = [];
  const nome = (el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + "." + el.className;
  const largura = document.documentElement.clientWidth;
  const altura = document.documentElement.clientHeight;
  if (document.documentElement.scrollWidth > largura) ruins.push("a página rola para o lado");
  document.querySelectorAll("[data-rolagem], .tela-corpo, .barra-acoes, .abas").forEach((el) => {
    if (!el.closest(".vista-caixa") && !el.matches(".vista-caixa") && el.scrollWidth > el.clientWidth + 1)
      ruins.push(`rola para o lado: ${nome(el)} ${el.scrollWidth} > ${el.clientWidth}`);
  });
  document.querySelectorAll("button, select, label, h1, h2, .mensagem-erro").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (!r.width || el.closest(".so-leitor")) return;
    if (r.right > largura + 1 || r.left < -1) ruins.push(`fora da janela: ${nome(el)}`);
    if (el.matches("button") && el.scrollWidth > el.clientWidth + 1 && !el.querySelector(".balao"))
      ruins.push(`texto cortado: ${nome(el)}`);
  });
  document.querySelectorAll(".barra-acoes button").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.bottom > altura + 1) ruins.push(`abaixo da janela: ${nome(el)}`);
  });
  return ruins;
}"""

# (window, Windows text size); 911 x 480: what is left of 1366 x 768 at 150%.
SIZES = {"911x480": ((911, 480), 1.0), "760x480": ((760, 480), 1.0),
         "text-150": ((1024, 680), 1.5), "911x480-text-150": ((911, 480), 1.5),
         "text-225": ((1024, 680), 2.25)}


@pytest.fixture(params=SIZES, ids=list(SIZES))
def tela(request, janela, monkeypatch):
    (width, height), scale = SIZES[request.param]
    monkeypatch.setattr(winsys, "text_scale", lambda: scale)
    janela.page.set_viewport_size({"width": width, "height": height})
    janela.page.reload()
    janela.page.wait_for_function("App.estado.opcoesLidas")
    size = janela.page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
    assert size == pytest.approx(14 * scale, abs=0.1)  # the size chosen in Windows (FR-030)
    return janela


@pytest.fixture
def check(tela):
    """Look at the screen now; every problem found is reported together at the end."""
    problems: dict[str, list[str]] = {}

    def look(where: str) -> None:
        if found := tela.page.evaluate(CUT):
            problems[where] = found

    yield look
    assert problems == {}


def test_every_screen_fits(tela, check, fuzzy_tree, tmp_path):
    page = tela.page
    check("procurar")
    page.locator("#btn-mais").click()
    check("mais opções")
    for tab, ready in (("escaneadas", "#tabela-motores"), ("preferencias", "#pref-ocr-dpi")):
        page.locator(f"#aba-{tab}").click()
        page.locator(ready).wait_for()
        check(tab)
    page.locator("#btn-apagar-historico").scroll_into_view_if_needed()
    page.locator("#aba-procurar").click()

    page.locator("#btn-extrair").click()  # empty: the errors beside the fields
    page.locator(".mensagem-erro").first.wait_for()
    check("erros")
    page.locator("#termo").fill(FUZZY_TERM)
    page.locator("#pasta").fill(str(fuzzy_tree.root))
    page.locator("#destino").fill(str(tmp_path / "saida"))
    page.locator("#btn-revisar").click()
    page.locator("#lista-tabela").wait_for(timeout=60_000)
    check("lista")
    assert page.evaluate("""() => { const b = document.querySelector('.vista-barra');
        return b.scrollWidth <= b.clientWidth; }""")  # zoom, rotate and enlarge fit
    rows = page.evaluate("""() => document.getElementById("lista-tabela").clientHeight
        / document.querySelector(".linha.cabeca").getBoundingClientRect().height""")
    assert rows >= 4.9  # the header and four pages, however tall the text is
    page.locator("#btn-fechar-lista").scroll_into_view_if_needed()
    if page.locator("#divisoria").is_visible():
        page.locator("#divisoria").press("End")  # the widest page, the narrowest list
        check("lista com a página larga")
        page.locator("#divisoria").press("Home")
    # The page can be opened with the mouse, with the preview beside the list or without it.
    page.locator("#btn-ampliar:visible, #btn-ver-pagina:visible").click()
    page.locator("[data-vista=ampliada] img").wait_for(timeout=30_000)
    check("página ampliada")
    page.keyboard.press("Escape")
    page.locator("#btn-extrair-marcadas").click()
    tela.wait_summary()
    check("resumo")


def test_the_dark_theme_reaches_every_screen(janela, store):
    store.update_prefs(tema="escuro")
    page = janela.page
    page.reload()
    page.wait_for_function("App.estado.opcoesLidas")
    for tab in ("procurar", "escaneadas", "preferencias"):
        page.locator(f"#aba-{tab}").click()
        page.wait_for_timeout(100)
        light = page.evaluate("""() => Array.from(document.querySelectorAll(
            ".app, .abas, .tela, .cartao, .barra-acoes, .entrada")).filter((el) => {
              const cor = getComputedStyle(el).backgroundColor.match(/[\\d.]+/g).map(Number);
              return (cor[3] ?? 1) > 0 && (cor[0] + cor[1] + cor[2]) / 3 > 128;
            }).map((el) => el.className)""")
        assert light == [], tab
