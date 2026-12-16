"""The page found, beside the list and enlarged, on the screen (013 US4 T071, FR-020, FR-021)."""

from __future__ import annotations

import time

import pytest

IMAGE = '.vista-caixa[data-vista="{view}"] .folha img'


def _image(janela, view="previa", number=None, timeout=20_000) -> dict:
    """Wait for the page of the current row and tell how it is shown."""
    page = janela.page
    if number is not None:
        page.locator(f'{IMAGE.format(view=view)}[alt^="Página {number} de "]').wait_for(
            timeout=timeout)
    image = page.locator(IMAGE.format(view=view))
    image.wait_for(timeout=timeout)
    return image.evaluate("""async (img) => { await img.decode(); const r = img.getBoundingClientRect();
        return { alt: img.alt, pixels: img.naturalWidth, width: r.width, height: r.height }; }""")


def _marks(janela, view="previa") -> list[dict]:
    """The highlights, and whether each one is inside the visible part of the view."""
    return janela.page.evaluate("""(vista) => {
        const caixa = document.querySelector(`.vista-caixa[data-vista="${vista}"]`);
        const c = caixa.getBoundingClientRect();
        return Array.from(caixa.querySelectorAll('.destaque')).map((d) => {
          const r = d.getBoundingClientRect();
          return { width: r.width, height: r.height, visivel: r.top >= c.top && r.bottom <= c.bottom };
        }); }""", view)


def _zoom(janela, view="previa") -> int:
    return int(janela.page.locator(f'.zoom-valor[data-vista="{view}"]').inner_text().strip("%"))


def _current(janela) -> str:
    return janela.page.locator("#lista-corpo .atual").get_attribute("id")


def _wait_sharper(janela, view, pixels, timeout=2_000) -> None:
    janela.page.wait_for_function(
        "([seletor, antes]) => document.querySelector(seletor).naturalWidth > antes",
        arg=[IMAGE.format(view=view), pixels], timeout=timeout)


def test_the_page_is_an_image_with_the_term_marked(revisao):
    janela, page = revisao, revisao.page
    shown = _image(janela)
    assert shown["alt"] == "Página 1 de folha.pdf"
    assert shown["height"] > shown["width"] > 100  # A4, standing
    assert page.locator('[id="previa-zoom-ajustar"]').get_attribute("aria-pressed") == "true"
    marks = _marks(janela)
    assert marks and all(m["width"] > 5 and m["height"] > 3 for m in marks)
    assert marks[0]["visivel"]


def test_an_approximate_page_shows_what_was_read(revisao):
    janela = revisao
    janela.page.keyboard.press("ArrowDown")
    assert _image(janela, number=3)["alt"] == "Página 3 de folha.pdf"
    assert _marks(janela)
    assert janela.focused == "lista-tabela"


def test_zoom_with_the_buttons_and_the_keys(revisao):
    janela, page = revisao, revisao.page
    before = _image(janela)
    start = _zoom(janela)
    page.locator("#previa-zoom-mais").click()
    assert _zoom(janela) > start and janela.focused == "previa-zoom-mais"
    assert _image(janela)["width"] > before["width"]  # at once, before the new image

    page.locator("#lista-tabela").focus()
    for _ in range(12):
        page.keyboard.press("+")
    assert _zoom(janela) == 400
    assert page.locator("#previa-zoom-mais").get_attribute("aria-disabled") == "true"
    _wait_sharper(janela, "previa", before["pixels"])  # the new image arrives in up to 2 s
    for _ in range(12):
        page.keyboard.press("-")
    assert _zoom(janela) == 25
    page.keyboard.press("0")
    assert _zoom(janela) == start
    assert page.locator("#previa-zoom-ajustar").get_attribute("aria-pressed") == "true"


def test_ctrl_wheel_and_drag(revisao):
    janela, page = revisao, revisao.page
    _image(janela)
    start = _zoom(janela)
    box = page.locator("#vista-previa").bounding_box()
    middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.move(*middle)
    page.keyboard.down("Control")
    for _ in range(6):
        page.mouse.wheel(0, -100)
    page.keyboard.up("Control")
    page.wait_for_function("(antes) => parseInt(document.querySelector('.zoom-valor').textContent) > antes",
                           arg=start)
    position = "() => { const c = document.getElementById('vista-previa'); return [c.scrollLeft, c.scrollTop]; }"
    before = page.evaluate(position)
    page.mouse.down()
    page.mouse.move(middle[0] - 40, middle[1] - 30)
    page.mouse.up()
    after = page.evaluate(position)
    assert (after[0] - before[0], after[1] - before[1]) == pytest.approx((40, 30), abs=2)


def test_enlarge_walk_and_come_back_to_the_same_point(revisao):
    janela, page = revisao, revisao.page
    _image(janela)
    started = time.perf_counter()
    page.keyboard.press("Enter")
    page.locator(".visualizador").wait_for()
    _image(janela, "ampliada", 1, timeout=2_000)
    assert time.perf_counter() - started < 2
    assert janela.focused == "vista-ampliada"
    assert page.locator("#amp-anterior").is_disabled()
    assert any(m["visivel"] for m in _marks(janela, "ampliada"))

    page.keyboard.press("ArrowRight")
    _image(janela, "ampliada", 3)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowLeft")
    assert _current(janela) == "linha-1"
    _image(janela, "ampliada", 3)

    page.locator("#amp-marcar").click()  # counts on the list
    assert not page.locator("#amp-marcar").is_checked() and janela.focused == "amp-marcar"
    for _ in range(12):  # the focus stays inside
        page.keyboard.press("Tab")
        assert page.evaluate("!!document.activeElement.closest('.visualizador')")

    page.keyboard.press("Escape")
    assert page.locator(".visualizador").count() == 0
    assert janela.focused == "lista-tabela" and _current(janela) == "linha-1"
    assert not page.locator("#linha-1 input").is_checked()


def test_enlarged_page_by_mouse(revisao):
    janela, page = revisao, revisao.page
    _image(janela)
    page.locator("#vista-previa").dblclick()
    _image(janela, "ampliada")
    start = _zoom(janela, "ampliada")
    page.locator("#amp-zoom-mais").click()
    assert _zoom(janela, "ampliada") > start
    page.mouse.click(5, 300)  # outside
    assert page.locator(".visualizador").count() == 0


def test_open_the_pdf_and_a_file_that_is_gone(revisao, fuzzy_tree):
    janela, page = revisao, revisao.page
    _image(janela)
    page.locator("#btn-abrir-pdf").click()
    page.wait_for_function("() => true")
    assert janela.opened == [str(fuzzy_tree.root / "2025/03-Marco/folha.pdf")]

    gone = fuzzy_tree.root / "2025/04-Abril/Ponto/ponto.pdf"
    aside = gone.with_suffix(".fora")
    gone.rename(aside)
    try:
        page.locator("#linha-2").click()
        warning = page.locator("#vista-previa .vista-aviso[role=alert]")
        warning.wait_for(timeout=10_000)
        assert "não está mais na pasta" in warning.inner_text()
    finally:
        aside.rename(gone)


def test_the_summary_shows_the_pages_only_to_see(janela, fuzzy_tree, tmp_path, write_config):
    page = janela.page
    write_config("[run]\nworkers = 1\n[fuzzy]\nenabled = true\n")
    page.reload()
    page.wait_for_function("App.estado.opcoesLidas")
    janela.fill("maria jose da silva", fuzzy_tree.root, tmp_path / "saida")
    page.keyboard.press("Enter")
    janela.wait_summary()

    page.locator("#btn-ver-aprox").click()
    _image(janela)
    assert page.locator("#lista-corpo input").count() == 0  # nothing to mark here
    assert page.locator("#filtro-aprox").get_attribute("aria-pressed") == "true"
    page.locator("#btn-voltar-resumo").click()
    assert janela.focused == "btn-ver-aprox"

    page.locator("#btn-ver-paginas").click()
    assert "folha.pdf" in page.locator("#linha-0").inner_text()
    page.keyboard.press("Enter")
    _image(janela, "ampliada", 1)
    assert page.locator("#amp-marcar").count() == 0
    page.keyboard.press("Escape")
    page.locator("#btn-voltar-resumo").click()
    assert janela.focused == "btn-ver-paginas"


def test_rotate_the_enlarged_page(revisao):
    """A page scanned sideways: turned on the screen only, with the term still marked on it."""
    janela, page = revisao, revisao.page
    _image(janela)
    page.keyboard.press("Enter")
    standing = _image(janela, "ampliada")
    footer = page.evaluate("""() => [...document.querySelectorAll('.vis-pe button')]
        .map((b) => Math.round(b.getBoundingClientRect().top))""")
    assert max(footer) - min(footer) < 8  # one line of buttons in the window's usual size
    assert standing["height"] > standing["width"]
    page.locator("#amp-girar").click()
    sideways = _image(janela, "ampliada")
    assert sideways["width"] > sideways["height"] and janela.focused == "amp-girar"
    page.wait_for_function("""() => { const c = document.querySelector('[data-vista=ampliada]');
        return c.scrollWidth <= c.clientWidth + 1; }""")  # fitted to the width
    marks = _marks(janela, "ampliada")
    assert marks and marks[0]["visivel"] and marks[0]["height"] > marks[0]["width"]
    inside = page.evaluate("""() => { const f = document.querySelector('[data-vista=ampliada] .folha')
        .getBoundingClientRect(), i = document.querySelector('[data-vista=ampliada] img')
        .getBoundingClientRect(); return Math.abs(f.width - i.width) + Math.abs(f.height - i.height)
        + Math.abs(f.left - i.left) + Math.abs(f.top - i.top); }""")
    assert inside < 3  # the image fills exactly the sheet

    page.locator("#amp-proxima").click()  # the other page of the same PDF: turned too
    other = _image(janela, "ampliada", number=3)
    assert other["width"] > other["height"]
    page.locator("#vista-ampliada").focus()
    for _ in range(3):
        page.keyboard.press("r")  # all the way around
    assert _image(janela, "ampliada")["height"] > _image(janela, "ampliada")["width"]
    page.keyboard.press("r")
    page.keyboard.press("Escape")
    beside = _image(janela, "previa")
    assert beside["width"] > beside["height"]


def test_rotate_beside_the_list(revisao):
    """The same button on the small page; what it turned stays turned when enlarged."""
    janela, page = revisao, revisao.page
    _image(janela)
    tops = page.evaluate("""() => [...document.querySelectorAll('.vista-barra button')]
        .map((b) => { const r = b.getBoundingClientRect(); return Math.round(r.top + r.height / 2); })""")
    assert len(tops) == 5 and max(tops) - min(tops) < 3  # all on one line
    order = "(s) => [...document.querySelectorAll(s)].map((b) => b.id)"
    assert page.evaluate(order, ".vista-barra .zoom button") == [
        "previa-zoom-menos", "previa-zoom-mais", "previa-girar", "previa-zoom-ajustar"]
    page.locator("#previa-girar").click()
    beside = _image(janela)
    assert beside["width"] > beside["height"] and janela.focused == "previa-girar"
    assert _marks(janela)[0]["visivel"]
    page.locator("#btn-ampliar").click()
    large = _image(janela, "ampliada")
    assert large["width"] > large["height"]
    assert page.evaluate(order, ".vis-pe .zoom button") == [
        "amp-zoom-menos", "amp-zoom-mais", "amp-girar", "amp-zoom-ajustar"]
