"""The divider between the list and the page beside it (013 FR-020, session of 2026-12-16)."""

from __future__ import annotations

import pytest

from tests.ui.test_preview import _image, _marks, _wait_sharper, _zoom


def _width(janela) -> float:
    return janela.page.locator("#previa").bounding_box()["width"]


def _drag(janela, dx: float) -> None:
    box = janela.page.locator("#divisoria").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + 100
    mouse = janela.page.mouse
    mouse.move(x, y)
    mouse.down()
    mouse.move(x + dx / 2, y)
    mouse.move(x + dx, y + 30, steps=4)
    mouse.up()


def _saved(janela, expected) -> None:
    janela.page.wait_for_function("(v) => Math.abs(App.estado.prefs.previa - v) < 0.2", arg=expected)
    for _ in range(40):
        if janela.store.prefs().previa_largura == pytest.approx(expected, abs=0.2):
            return
        janela.page.wait_for_timeout(50)
    raise AssertionError(janela.store.prefs())


def test_drag_makes_the_page_wider_and_sharper(revisao):
    janela, page = revisao, revisao.page
    before = _image(janela)
    assert _width(janela) == pytest.approx(330, abs=1)
    list_width = page.locator("#lista-tabela").bounding_box()["width"]
    page.locator("#lista-tabela").focus()

    _drag(janela, -120)
    assert _width(janela) == pytest.approx(450, abs=2)
    assert page.locator("#lista-tabela").bounding_box()["width"] == pytest.approx(
        list_width - 120, abs=2)
    _wait_sharper(janela, "previa", before["pixels"])
    after = _image(janela)
    assert after["width"] == pytest.approx(before["width"] + 120, abs=3)  # fitted to the width
    assert _marks(janela)[0]["visivel"]
    assert janela.focused == "lista-tabela"  # the arrows still walk on the list
    _saved(janela, 450 / 1024 * 100)


def test_limits_and_double_click(revisao):
    janela, page = revisao, revisao.page
    _image(janela)
    _drag(janela, -600)
    assert _width(janela) == pytest.approx(512, abs=1)  # never more than half of the window
    assert page.evaluate("""() => { const t = document.getElementById('lista-tabela');
        return t.scrollWidth <= t.clientWidth; }""")
    names = page.evaluate("""() => [...document.querySelectorAll('#lista-corpo .arquivo span:last-child')]
        .filter((n) => n.scrollWidth > n.clientWidth + 1).map((n) => n.innerText)""")
    assert names == []  # the list gave up the folder, not the name of the file
    _saved(janela, 50)
    _drag(janela, 600)
    assert _width(janela) == pytest.approx(330, abs=1)  # never less than the usual width
    _saved(janela, 0)
    _drag(janela, -100)
    page.locator("#divisoria").dblclick(position={"x": 4, "y": 60})
    assert _width(janela) == pytest.approx(330, abs=1)
    _saved(janela, 0)


def test_a_click_changes_nothing(revisao):
    janela = revisao
    _image(janela)
    janela.page.locator("#divisoria").click(position={"x": 8, "y": 60})
    assert _width(janela) == pytest.approx(330, abs=1)
    assert "window_prefs" not in janela.calls


def test_with_the_keyboard(revisao):
    janela, page = revisao, revisao.page
    _image(janela)
    janela.tab_to("divisoria")
    start = int(page.locator("#divisoria").get_attribute("aria-valuenow"))
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    assert int(page.locator("#divisoria").get_attribute("aria-valuenow")) == start + 4
    page.keyboard.press("ArrowRight")
    assert _width(janela) == pytest.approx(330 + 0.02 * 1024, abs=2)
    page.keyboard.press("End")
    assert _width(janela) == pytest.approx(512, abs=1)
    _saved(janela, 50)
    page.keyboard.press("Home")
    assert _width(janela) == pytest.approx(330, abs=1)
    _saved(janela, 0)


def test_a_zoom_chosen_by_hand_stays(revisao):
    janela = revisao
    _image(janela)
    janela.page.locator("#previa-zoom-mais").click()
    zoom, size = _zoom(janela), _image(janela)["width"]
    _drag(janela, -150)
    assert _zoom(janela) == zoom and _image(janela)["width"] == pytest.approx(size, abs=1)


def test_the_width_is_remembered(revisao, fuzzy_tree, tmp_path):
    """In the next page, in the next list and the next time the window opens."""
    janela, page = revisao, revisao.page
    _image(janela)
    _drag(janela, -150)
    wide = _width(janela)
    page.locator("#lista-tabela").focus()
    page.keyboard.press("ArrowDown")
    _image(janela, number=3)
    assert _width(janela) == pytest.approx(wide, abs=1)
    _saved(janela, wide / 1024 * 100)

    page.reload()  # as if it had been closed and opened
    page.wait_for_function("App.estado.opcoesLidas")
    janela.fill("maria jose", fuzzy_tree.root, tmp_path / "outra")
    page.keyboard.press("Enter")
    janela.wait_summary()
    page.locator("#btn-ver-paginas").click()  # the pages of a summary, only to see
    page.locator("#lista-tabela").wait_for()
    assert _width(janela) == pytest.approx(wide, abs=1)

    page.set_viewport_size({"width": 740, "height": 600})  # no page beside the list: no divider
    assert not page.locator("#divisoria").is_visible()
    page.set_viewport_size({"width": 1400, "height": 800})
    assert _width(janela) == pytest.approx(wide / 1024 * 1400, abs=3)
