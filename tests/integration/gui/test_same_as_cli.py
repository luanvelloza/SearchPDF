"""SC-003: the same choices in the window and on the command line give the same run.

For each golden case the window can ask for, the ExtractOptions built from the form and the
ones built by `spdf extract` are the same (except the start time and the output folder), and
both result folders have the same PDFs, the same aproximados\\ subfolder and the same report.
"""

from __future__ import annotations

import dataclasses
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

import importlib
import spdf.search
from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from tests.conftest import FUZZY_TERM, _clean_spec, _fuzzy_spec, _sample_spec, page_texts
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_tree

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

TERM = "maria jose"
cli_app = importlib.import_module("spdf.cli.app")  # spdf.cli.app is also the Typer app


def _ocr_tree(root: Path) -> None:
    from tests.pdf_factory import BAD_LAYER, filler, make_scanned_pdf, make_text_pdf, maria, \
        scanned_receipt

    make_text_pdf(root / "2025/03-Marco/Folha/folha.pdf", [maria(1), filler(2)])
    make_scanned_pdf(root / "2025/03-Marco/Ponto/ponto_marco.pdf",
                     [scanned_receipt("JOÃO CARLOS SOUZA"), scanned_receipt()])
    make_scanned_pdf(root / "2025/04-Abril/Ponto/ponto_ruim.pdf", [scanned_receipt()],
                     layer_text=BAD_LAYER)


TREES = {
    "sample": lambda root: make_tree(root, _sample_spec()),
    "clean": lambda root: make_tree(root, _clean_spec()),
    "fuzzy": lambda root: make_tree(root, _fuzzy_spec()),
    "ocr": _ocr_tree,
}

# name, tree, term, CLI options, form changes
CASES = [
    ("normalized", "sample", TERM, ["--no-ocr"], {}),
    ("exact", "clean", "MARIA JOSÉ", ["--exact", "--no-ocr"], {"mode": "exact"}),
    ("regex", "clean", r"(?i)maria\s+jos[eé]", ["--regex", "--no-ocr"], {"mode": "regex"}),
    ("fuzzy", "fuzzy", FUZZY_TERM, ["--fuzzy", "--no-ocr"], {"fuzzy": True}),
    ("fuzzy-threshold", "fuzzy", FUZZY_TERM, ["--fuzzy", "--fuzzy-threshold", "75", "--no-ocr"],
     {"fuzzy": True, "fuzzy_threshold": "75"}),
    ("ocr", "ocr", TERM, ["--ocr", "--ocr-engine", "fake"],
     {"ocr": True, "ocr_engine": "fake"}),
    ("no-subfolders", "sample", TERM, ["--no-recursive", "--no-ocr"], {"recursive": False}),
    ("filters", "sample", TERM, ["--include", "2025/*", "--exclude", "*backup*", "--no-ocr"],
     {"include": "2025/*", "exclude": "*backup*"}),
    ("per-page", "clean", TERM, ["--per-page", "--no-ocr"], {"per_page": True}),
    ("no-report", "clean", TERM, ["--no-report", "--no-ocr"], {"write_report": False}),
]


@pytest.fixture(autouse=True)
def setup(write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


def _form(source: Path, destination: Path, term: str, **changes) -> dict:
    form = {"term": term, "input_dir": str(source), "output_dir": str(destination),
            "mode": "normalized", "ocr": False, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "windows", "ocr_rotate": "auto", "write_report": True,
            "per_page": False}
    form.update(changes)
    return form


def _recording(monkeypatch, module, seen: list):
    real = module.run_extract

    def wrapper(options, *args, **kwargs):
        seen.append(options)
        return real(options, *args, **kwargs)

    monkeypatch.setattr(module, "run_extract", wrapper)


def _run_window(store_dir: Path, form: dict) -> None:
    api = GuiApi(WindowStore(store_dir))
    started = api.start_run("extract", {"form": form})
    assert "run_id" in started, started
    deadline = time.monotonic() + 300
    after = 0
    while time.monotonic() < deadline:
        batch = api.next_events(started["run_id"], after)
        after = batch["last"]
        ends = [m for m in batch["messages"] if m["kind"] in ("done", "refused", "failed")]
        if ends:
            assert ends[-1]["kind"] == "done", ends[-1]
            return
    raise AssertionError("the window run did not finish")


def _result(output: Path) -> dict[str, object]:
    """The run folder: each PDF with its page texts, and the report with paths normalized."""
    runs = [p for p in output.iterdir() if p.is_dir()]
    assert len(runs) == 1, runs
    run = runs[0]
    found: dict[str, object] = {}
    for path in sorted(run.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(run).as_posix()
        if path.suffix == ".pdf":
            found[rel] = page_texts(path)
        elif path.suffix == ".csv":
            found[rel] = path.read_text(encoding="utf-8-sig").replace(str(run), "<RUN>")
        else:
            found[rel] = path.read_bytes()
    return found


@pytest.mark.parametrize("name, tree, term, cli_options, changes", CASES,
                         ids=[c[0] for c in CASES])
def test_same_options_and_same_result(tmp_path, monkeypatch, name, tree, term, cli_options,
                                      changes):
    root = tmp_path / "RH"
    root.mkdir()
    TREES[tree](root)
    cli_out, window_out = tmp_path / "cli", tmp_path / "janela"

    seen_cli: list = []
    _recording(monkeypatch, cli_app, seen_cli)
    args = ["extract", "-t", term, "-i", str(root), "-o", str(cli_out), *cli_options]
    result = CliRunner().invoke(cli_app.app, args)
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        raise result.exception
    assert len(seen_cli) == 1, result.output

    seen_window: list = []
    _recording(monkeypatch, spdf.search, seen_window)
    _run_window(tmp_path / "dados-janela", _form(root, window_out, term, **changes))
    assert len(seen_window) == 1

    def comparable(options):
        return dataclasses.replace(options, started_at=None, output_dir=None)

    assert comparable(seen_window[0]) == comparable(seen_cli[0])
    expected = _result(cli_out)
    assert any(name.endswith(".pdf") for name in expected), "the case must extract something"
    assert _result(window_out) == expected
