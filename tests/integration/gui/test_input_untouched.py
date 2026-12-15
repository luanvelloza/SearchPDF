"""Principle I through the window: the input tree is the same before and after every flow.

Each user story adds its flows here (013 T037; US2 stop, US3 review and marked pages, US4
page view, US5 OCR fill).
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from tests.conftest import snapshot
from tests.fake_ocr import FakeEngine, FakeEntryPoint


@pytest.fixture(autouse=True)
def setup(write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


@pytest.fixture
def api(tmp_path):
    return GuiApi(WindowStore(tmp_path / "dados-janela"))


def form(source: Path, destination: Path, **changes) -> dict:
    data = {"term": "maria jose", "input_dir": str(source), "output_dir": str(destination),
            "mode": "normalized", "ocr": False, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "windows", "ocr_rotate": "auto", "write_report": True,
            "per_page": False}
    data.update(changes)
    return data


def finish(api: GuiApi, run_id: int, timeout: float = 300) -> list[dict]:
    after, messages = 0, []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        batch = api.next_events(run_id, after)
        after = batch["last"]
        messages += batch["messages"]
        if any(m["kind"] in ("done", "refused", "failed") for m in messages):
            return messages
    raise AssertionError("the run did not finish")


def _listing(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


@pytest.mark.parametrize("changes", [{}, {"ocr": True, "ocr_engine": "fake"},
                                     {"fuzzy": True, "per_page": True}],
                         ids=["text", "ocr", "fuzzy-per-page"])
def test_extract_leaves_the_input_untouched(api, sample_tree, tmp_path, changes):
    root = sample_tree.root
    hashes, names = snapshot(root), _listing(root)
    messages = finish(api, api.start_run("extract", {"form": form(
        root, tmp_path / "saida", **changes)})["run_id"])
    assert messages[-1]["kind"] == "done"
    assert snapshot(root) == hashes and _listing(root) == names


def test_stop_leaves_the_input_untouched(api, sample_tree, tmp_path):
    root = sample_tree.root
    hashes, names = snapshot(root), _listing(root)
    run_id = api.start_run("extract", {"form": form(root, tmp_path / "saida", ocr=True,
                                                    ocr_engine="fake")})["run_id"]
    api.stop(run_id)
    assert finish(api, run_id)[-1]["state"] == "interrupted"
    assert snapshot(root) == hashes and _listing(root) == names
