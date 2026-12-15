"""The screen of the window in Edge, with the real GuiApi behind it (013 research R17).

``janela`` opens web/index.html by file:// (as the window does) and connects
window.pywebview.api to a GuiApi: same form, same runs, same files on disk. Only what belongs
to Windows is a double: the folder box and os.startfile.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from spdf.gui import winsys
from spdf.gui.api import GuiApi
from spdf.gui.app import INDEX
from spdf.gui.store import WindowStore
from tests.conftest import FUZZY_TERM

BRIDGE = """
window.pywebview = { api: new Proxy({}, { get: (_, nome) =>
  nome === "then" ? undefined : (...args) => window.ponteDeTeste(nome, args) }) };
"""


def pytest_collection_modifyitems(items):
    here = Path(__file__).parent
    for item in items:
        if here in item.path.parents:
            item.add_marker(pytest.mark.ui)


class FakeDialogs:
    answer: str | None = None

    def choose_folder(self, start):
        return self.answer

    def open_list(self, start):
        return self.answer

    def save_list(self, start, name):
        return self.answer


@dataclass
class Janela:
    """The page plus what the tests look at behind it."""

    page: object
    api: GuiApi
    store: WindowStore
    opened: list[str]
    dialogs: FakeDialogs
    calls: list[str] = field(default_factory=list)

    @property
    def focused(self) -> str:
        return self.page.evaluate("document.activeElement.id")

    def fill(self, term: str, source, destination) -> None:
        """Fill the form with the keyboard only, from the term to the output folder."""
        keyboard = self.page.keyboard
        self.page.locator("#termo").focus()
        for field_id, text in (("termo", term), ("pasta", str(source)),
                               ("destino", str(destination))):
            self.tab_to(field_id)
            keyboard.press("Control+A")
            keyboard.type(text)
            keyboard.press("Escape")  # close the suggestions, if any

    def tab_to(self, element_id: str, limit: int = 40) -> None:
        for _ in range(limit):
            if self.focused == element_id:
                return
            self.page.keyboard.press("Tab")
        raise AssertionError(f"Tab não chegou a #{element_id}; parou em #{self.focused}")

    def wait_summary(self, timeout: int = 120_000) -> str:
        title = self.page.locator("#titulo-resumo")
        title.wait_for(timeout=timeout)
        return title.inner_text()

    def errors(self) -> dict[str, str]:
        """The errors beside the fields: {field: text}."""
        return self.page.evaluate("""() => Object.fromEntries(
            Array.from(document.querySelectorAll(".mensagem-erro"))
              .map((m) => [m.id.replace("erro-", ""), m.innerText.trim()]))""")


@pytest.fixture(scope="session")
def edge():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        yield browser
        browser.close()


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def janela(edge, store, tmp_path, write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(winsys, "documents_dir", lambda: tmp_path / "Documentos")
    monkeypatch.setattr(winsys, "text_scale", lambda: 1.0)
    opened: list[str] = []
    dialogs = FakeDialogs()
    api = GuiApi(store, dialogs=dialogs, startfile=opened.append)
    context = edge.new_context(viewport={"width": 1024, "height": 680}, locale="pt-BR")
    page = context.new_page()
    problems: list[str] = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    result = Janela(page, api, store, opened, dialogs)

    def call(_source, name, args):
        result.calls.append(name)
        return getattr(api, name)(*args)

    page.expose_binding("ponteDeTeste", call)
    page.add_init_script(BRIDGE)
    page.goto(INDEX.as_uri())
    page.locator("#termo").wait_for()
    page.wait_for_function("App.estado.opcoesLidas")
    yield result
    api._session.stop(api._session.run_id)
    api._session.join(30)
    api._viewer.close()
    context.close()
    assert not problems, problems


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
