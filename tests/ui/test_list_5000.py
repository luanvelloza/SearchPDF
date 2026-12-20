"""A list of 5,000 pages scrolls, marks and walks in less than 0.5 s (013 T059, SC-005)."""

from __future__ import annotations

import time

import pytest

from spdf.extraction.ocr import registry
from spdf.search import worker
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, make_text_pdf, scanned_receipt

PAGES = 5000
LIMIT_MS = 500

# The time until the frame after the action is drawn, as the person sees it.
TIMED = """async (acao) => {
  const antes = performance.now();
  eval(acao);
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  return performance.now() - antes;
}"""
KEY = "document.getElementById('lista-tabela').dispatchEvent(new KeyboardEvent('keydown', " \
      "{ key: '%s', bubbles: true, cancelable: true }))"
ACTIONS = {
    "scroll": "document.getElementById('lista-tabela').scrollTop = 80000",
    "arrow": KEY % "ArrowDown",
    "page": KEY % "PageDown",
    "end": KEY % "End",
    "space": KEY % " ",
    "none": "document.getElementById('btn-desmarcar-todas').click()",
    "all": "document.getElementById('btn-marcar-todas').click()",
}


class SlowEngine(FakeEngine):
    def recognize(self, image):
        time.sleep(0.1)
        return super().recognize(image)


@pytest.fixture
def lista_grande(janela, tmp_path):
    root = tmp_path / "RH"
    root.mkdir()
    make_text_pdf(root / "folha.pdf", [["MARIA JOSE DA SILVA"]] * PAGES)
    janela.fill("maria jose", root, tmp_path / "saida")
    janela.page.locator("#btn-revisar").click()
    janela.page.locator("#lista-tabela").wait_for(timeout=180_000)
    return janela


def _measure(janela) -> dict[str, float]:
    return {name: janela.page.evaluate(TIMED, action) for name, action in ACTIONS.items()}


@pytest.mark.usefixtures("keeps_text")  # 014: the list is checked with the OCR
def test_5000_pages(lista_grande, tmp_path, monkeypatch, write_config):
    janela, page = lista_grande, lista_grande.page
    assert page.locator("#lista-contagem").inner_text() == "5.000 de 5.000 marcadas"
    assert page.locator("#lista-corpo [role=row]").count() < 80  # only the rows in sight

    times = _measure(janela)
    assert max(times.values()) < LIMIT_MS, times
    assert page.locator("#linha-4999.atual").is_visible()  # End, and the view followed

    # The same with a run alive: a saved list being checked with a slow OCR engine.
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", SlowEngine)})
    worker._engine.cache_clear()
    scanned = tmp_path / "ponto.pdf"
    make_scanned_pdf(scanned, [scanned_receipt()] * 40)
    (tmp_path / "l.csv").write_bytes("\r\n".join(
        ["termo;arquivo;pagina;via_ocr"]
        + [f"maria jose;{scanned};{n};fake" for n in range(1, 41)]).encode("utf-8-sig"))
    started = janela.api.start_run("check_list", {"path": str(tmp_path / "l.csv")})
    assert "run_id" in started, started
    times = _measure(janela)
    assert janela.api._session.alive, "the check must still be running"
    worker._engine.cache_clear()
    assert max(times.values()) < LIMIT_MS, times
