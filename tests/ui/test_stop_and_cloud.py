"""Progress, stop, the cloud question and closing, with the keyboard only (013 US2 T049)."""

from __future__ import annotations

import threading
import time

import pytest

from spdf.discovery import scanner
from spdf.extraction.ocr import registry
from spdf.search import worker
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, scanned_receipt


class SlowEngine(FakeEngine):
    def recognize(self, image):
        time.sleep(0.15)
        return super().recognize(image)


@pytest.fixture
def scanned(tmp_path, monkeypatch, write_config):
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", SlowEngine)})
    worker._engine.cache_clear()
    root = tmp_path / "RH"
    for name in ("a", "b", "c", "d"):
        (root / name).mkdir(parents=True)
        make_scanned_pdf(root / name / "ponto.pdf", [scanned_receipt()] * 6)
    yield root
    worker._engine.cache_clear()


@pytest.fixture
def janela_ocr(scanned, janela, write_config):
    """The window with the slow engine as the one in use and the OCR on."""
    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\nenabled = true\n')
    janela.page.reload()
    janela.page.wait_for_function("App.estado.opcoesLidas")
    assert janela.page.locator("#ocr").is_checked()
    return janela


def _text(janela) -> str:
    return janela.page.locator("body").inner_text()


def _reading(janela) -> None:
    janela.page.locator(".lendo-linha").first.wait_for(timeout=30_000)


@pytest.mark.usefixtures("keeps_text")  # 014: the person chose to keep the text read
def test_progress_by_page_and_stop_with_esc(janela_ocr, scanned, tmp_path):
    janela, page = janela_ocr, janela_ocr.page
    janela.fill("maria jose", scanned, tmp_path / "saida")
    page.keyboard.press("Enter")
    _reading(janela)
    assert "Verificando os PDFs" in _text(janela) and "de 4 PDFs" in _text(janela)
    assert "ponto.pdf" in page.locator(".lendo-linha").inner_text()
    assert "de 6" in page.locator(".lendo-linha").inner_text()
    assert janela.focused == "btn-parar"
    page.wait_for_function("parseFloat(document.querySelector('#barra-andamento i').style.width) > 25")
    # The structure is not redrawn while it runs: the button is the same element.
    page.evaluate("document.getElementById('btn-parar').dataset.marca = 'x'")
    before = page.locator(".lendo-linha").inner_text()
    page.wait_for_function("(t) => document.querySelector('.lendo-linha')?.innerText !== t",
                           arg=before)
    assert page.locator("#btn-parar").get_attribute("data-marca") == "x"

    page.keyboard.press("Escape")
    # "Parando…" is there at once, before the answer of Python (SC-004).
    assert page.evaluate("document.getElementById('btn-parar').innerText").strip() == "Parando…"
    assert janela.wait_summary() == "Execução interrompida"
    assert "execução interrompida" in page.locator("#nao-verificados").inner_text()
    assert page.locator("#gerados").is_visible()
    assert janela.focused == "btn-abrir-pasta"


def test_the_count_stays_in_its_place(janela):
    """PDFs being read come and go many times a second: the pages found so far must not move."""
    places = janela.page.evaluate("""() => {
        const x = App.novaExecucao("revisar", App.estado.form, { etapa: 1, total: 900 });
        App.estado.execucao = x; App.estado.tela = "andamento"; App.render();
        const onde = () => { const r = document.querySelector(".encontradas-ate-agora b")
            .getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)].join(); };
        const via = (i) => ({ pagina: 1, arquivo: { caminho: "RH/ponto " + i + ".pdf", paginas: 9 } });
        const lugares = [onde()];
        for (const n of [3, 0, 14, 1, 8, 0]) {
            x.vias = Array.from({ length: n }, (_, i) => via(i));
            x.feitos += 100;
            App.telas.atualizarAndamento(x);
            if (document.querySelectorAll(".lendo-linha").length !== n) lugares.push("sem a lista");
            lugares.push(onde());
        }
        App.estado.execucao = null;
        return lugares;
    }""")
    assert len(set(places)) == 1, places


def test_time_estimate(janela):
    """Only after some items and some seconds; then by the rhythm of this run."""
    estimate = """(x) => App.tempoRestante(Object.assign({ etapa: 1, ativa: true, vias: [], paginasLidas: 0 }, x,
        { inicio: Date.now() - x.segundos * 1000 }))"""
    run = janela.page.evaluate
    assert run(estimate, {"total": 100, "feitos": 2, "segundos": 60}) == "calculando o tempo…"
    assert run(estimate, {"total": 100, "feitos": 50, "segundos": 1}) == "calculando o tempo…"
    assert run(estimate, {"total": 100, "feitos": 50, "segundos": 10}) == "menos de 1 min"
    assert run(estimate, {"total": 100, "feitos": 10, "segundos": 60}) == "cerca de 9 min"
    assert run(estimate, {"total": 1000, "feitos": 10, "segundos": 120}) == "cerca de 3 h 18 min"


@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: True)


def _ask(janela, tree, tmp_path):
    janela.fill("maria jose", tree.root, tmp_path / "saida")
    janela.page.keyboard.press("Enter")
    janela.page.locator("[role=dialog]").wait_for()
    text = janela.page.locator("[role=dialog]").inner_text()
    assert "3 PDFs" in text and "KB" in text


def test_cloud_enter_downloads(janela, clean_tree, tmp_path, cloud):
    _ask(janela, clean_tree, tmp_path)
    janela.page.keyboard.press("Enter")  # "Baixar e verificar" is the default
    assert janela.wait_summary() == "3 páginas extraídas de 2 PDFs"


@pytest.mark.parametrize("keys", [("Tab", "Enter"), ("Escape",)], ids=["skip", "esc"])
def test_cloud_skip(janela, clean_tree, tmp_path, cloud, keys):
    _ask(janela, clean_tree, tmp_path)
    for key in keys:
        janela.page.keyboard.press(key)
    assert janela.wait_summary() == "Nenhuma página encontrada"
    lines = janela.page.locator("#nao-verificados li").all_inner_texts()
    assert len(lines) == 3 and all("só na nuvem" in line for line in lines)


@pytest.mark.usefixtures("keeps_text")
def test_closing_during_a_run(janela_ocr, scanned, tmp_path):
    janela, page = janela_ocr, janela_ocr.page
    closed = threading.Event()
    janela.api._close = closed.set
    janela.fill("maria jose", scanned, tmp_path / "saida")
    page.keyboard.press("Enter")
    _reading(janela)
    ask = "window.searchpdf.onCloseRequested()"  # what spdf.gui.app calls (T046)

    page.evaluate(ask)
    page.evaluate(ask)  # the person insists: still one box
    assert page.locator("[role=dialog]").count() == 1
    assert "Parar a busca e fechar?" in _text(janela)
    page.keyboard.press("Escape")
    assert page.locator("[role=dialog]").count() == 0 and janela.api._session.alive
    assert "confirm_close" not in janela.calls and janela.focused == "btn-parar"

    page.evaluate(ask)
    page.keyboard.press("Enter")  # "Continuar a busca" is the default
    assert janela.api._session.alive and "confirm_close" not in janela.calls

    page.evaluate(ask)
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_function("true")
    assert closed.wait(10) and not janela.api._session.alive


def test_closing_during_the_cloud_question_keeps_it(janela, clean_tree, tmp_path, cloud):
    _ask(janela, clean_tree, tmp_path)
    janela.page.evaluate("window.searchpdf.onCloseRequested()")
    assert "Parar a busca e fechar?" in _text(janela)
    janela.page.keyboard.press("Escape")
    assert "só na nuvem" in janela.page.locator("[role=dialog]").inner_text()
    janela.page.keyboard.press("Enter")
    assert janela.wait_summary() == "3 páginas extraídas de 2 PDFs"
