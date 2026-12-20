"""Nothing the program keeps shows names, folders or text of the PDFs (014, SC-002, FR-009)."""

import time

import pytest
from typer.testing import CliRunner

from spdf.cli.app import app
from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, scanned_receipt

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

# From the text of the pages, the term, the names of the PDFs and the folders.
WORDS = ("maria", "salário", "recibo", "ponto_marco", "recursos humanos", "resultado sigiloso")


def readable(folders, words) -> list[tuple[str, str]]:
    found = []
    for folder in folders:
        for path in folder.rglob("*"):
            if not path.is_file() or {"erros", "logs"} & set(path.parts):
                continue
            data = path.read_bytes()
            for encoding in ("utf-8", "utf-16-le", "cp1252"):
                text = data.decode(encoding, "ignore").lower()
                found += [(path.name, word) for word in words if word in text]
    return found


@pytest.fixture
def source(tmp_path, monkeypatch, write_config):
    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\n')
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "janela"))
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})
    root = tmp_path / "Recursos Humanos"
    make_scanned_pdf(root / "ponto_marco.pdf", [scanned_receipt(), scanned_receipt()])
    return root


def _run(*args):
    result = CliRunner().invoke(app, [str(a) for a in args])
    assert result.exit_code == 0, result.output


def _window_run(api, form):
    started = api.start_run("extract", {"form": form})
    assert "run_id" in started, started
    after, deadline = 0, time.monotonic() + 60
    while time.monotonic() < deadline:
        batch = api.next_events(started["run_id"], after)
        after = batch["last"]
        kinds = {m["kind"] for m in batch["messages"]}
        if kinds & {"done", "refused", "failed"}:
            assert "done" in kinds
            return
    raise AssertionError("the run did not finish")


def test_nothing_readable_after_the_terminal_and_the_window(
        source, tmp_path, isolated_ocr_cache, isolated_config):
    output = tmp_path / "Resultado Sigiloso"
    _run("find", "-t", "MARIA", "-i", source, "--ocr")
    _run("extract", "-t", "MARIA", "-i", source, "-o", output, "--ocr")
    _run("ocr", "fill", "-i", source)
    store = WindowStore(tmp_path / "janela")
    _window_run(GuiApi(store), {
        "term": "Maria", "input_dir": str(source), "output_dir": str(output),
        "mode": "normalized", "ocr": True, "fuzzy": False, "fuzzy_threshold": 85,
        "recursive": True, "download_cloud": True, "include": "", "exclude": "",
        "ocr_engine": "fake", "ocr_rotate": "auto", "write_report": True, "per_page": False})
    assert store.history().termos == ("Maria",)                # really kept...
    kept = [isolated_ocr_cache, isolated_config, tmp_path / "janela"]
    assert {"ocr-texto.sqlite3", "historico.dat"} <= {p.name for f in kept for p in f.iterdir()}
    assert readable(kept, WORDS) == []                         # ...and not readable


def test_the_search_for_readable_words_finds_them(tmp_path):
    """The check above would see the files of version 0.11.0."""
    (tmp_path / "a").write_text("Recibo da MARIA", encoding="utf-8")
    (tmp_path / "b").write_text("Recursos Humanos", encoding="utf-16-le")
    assert {w for _, w in readable([tmp_path], WORDS)} == {"maria", "recibo", "recursos humanos"}
