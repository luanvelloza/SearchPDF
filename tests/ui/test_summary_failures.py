"""The summary: every PDF that was not verified appears with the reason (013 US1, SC-006)."""

import re

import pytest

from spdf.discovery import scanner
from spdf.shared.contracts import FailureReason


def _run(janela, source, out, term="maria jose"):
    janela.fill(term, source, out)
    janela.page.keyboard.press("Enter")


def _listed(janela) -> list[str]:
    more = janela.page.locator("#ver-todos-naoVerificados")
    if more.count():
        more.click()
    return janela.page.locator("#nao-verificados li").all_inner_texts()


def test_failures_are_the_same_as_the_cli(janela, sample_tree, tmp_path, run_spdf):
    _run(janela, sample_tree.root, tmp_path / "saida")
    assert janela.wait_summary() == "9 páginas extraídas de 8 PDFs"
    shown = {line.split(" — ")[0] for line in _listed(janela)}
    cli = run_spdf("extract", "-t", "maria jose", "-i", str(sample_tree.root), "-o",
                   str(tmp_path / "cli"), "--workers", "1")
    listed = set(re.findall(r"(?m)^\s{4}(\S.*?\.pdf) — ", cli.stdout + cli.stderr))
    assert shown == listed == {r"2023\senha.pdf", r"2023\corrompido.pdf"}
    page = janela.page
    text = page.locator("#nao-verificados").inner_text()
    assert "protegido por senha" in text and "corrompido" in text
    # OCR is off and there are scanned pages: the notice offers the search with them.
    assert "sem texto não foram verificadas" in page.locator("#aviso-escaneadas").inner_text()
    assert janela.focused == "btn-de-novo-ocr"


def test_cloud_files_skipped(janela, sample_tree, tmp_path, monkeypatch):
    real = scanner.is_cloud_only
    calls = []

    def only_first(attributes):
        calls.append(attributes)
        return len(calls) == 1 or real(attributes)

    monkeypatch.setattr(scanner, "is_cloud_only", only_first)
    _run(janela, sample_tree.root, tmp_path / "saida")
    dialog = janela.page.locator("[role=dialog]")
    dialog.wait_for()
    assert "1 PDF" in dialog.inner_text()
    dialog.get_by_text("Pular", exact=True).click()
    janela.wait_summary()
    lines = _listed(janela)
    assert len(lines) == 3 and sum("só na nuvem" in line for line in lines) == 1


def test_folder_without_pdfs(janela, tmp_path):
    source = tmp_path / "vazia"
    (source / "sub").mkdir(parents=True)
    _run(janela, source, tmp_path / "saida")
    assert janela.wait_summary() == "Nenhum PDF nesta pasta"
    assert "Confira se escolheu a pasta certa" in janela.page.locator(".tela-corpo").inner_text()
    assert not (tmp_path / "saida").exists()


def test_folder_without_pdfs_offers_the_subfolders(janela, clean_tree, tmp_path):
    page = janela.page
    page.locator("#btn-mais").click()
    page.locator("#subpastas").uncheck()
    _run(janela, clean_tree.root, tmp_path / "saida")
    assert janela.wait_summary() == "Nenhum PDF nesta pasta"
    assert janela.focused == "btn-subpastas"
    page.keyboard.press("Enter")
    page.locator("#btn-abrir-pasta").wait_for(timeout=120_000)
    assert janela.wait_summary() == "3 páginas extraídas de 2 PDFs"


def test_nothing_found(janela, clean_tree, tmp_path):
    _run(janela, clean_tree.root, tmp_path / "saida", term="zulmira inexistente")
    assert janela.wait_summary() == "Nenhuma página encontrada"
    body = janela.page.locator(".tela-corpo").inner_text()
    assert "PDFs verificados · 6 páginas" in body and "Confira a grafia" in body


def test_output_that_cannot_be_written(janela, clean_tree, tmp_path, monkeypatch):
    from spdf.export import writer

    def denied(*args, **kwargs):
        raise PermissionError("acesso negado")

    monkeypatch.setattr(writer.os, "makedirs", denied)
    _run(janela, clean_tree.root, tmp_path / "saida")
    assert janela.wait_summary() == "Nenhuma página pôde ser gravada"
    assert "escolha outra pasta" in janela.page.locator("#nao-verificados").inner_text()
    assert janela.page.locator("#btn-abrir-pasta").count() == 0


def test_approximate_pages_ask_for_a_review(janela, fuzzy_tree, tmp_path):
    page = janela.page
    page.locator("#btn-mais").click()
    page.locator("#aproximada").check()
    _run(janela, fuzzy_tree.root, tmp_path / "saida", term="maria jose da silva")
    janela.wait_summary()
    notice = page.locator("#aviso-aproximadas").inner_text()
    assert "revise" in notice and "aproximados" in notice
    assert "exatas," in page.locator(".numeros").inner_text()


@pytest.mark.parametrize("reason", list(FailureReason), ids=lambda r: r.name)
def test_every_reason_has_its_text_on_the_screen(janela, reason):
    assert janela.page.evaluate("(r) => Textos.motivos[r]", reason.name)
