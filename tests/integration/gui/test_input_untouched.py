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

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")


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


def test_lists_leave_the_input_untouched(api, sample_tree, tmp_path):
    """Review, extract the marked pages, save, and open the saved list (US3)."""
    root = sample_tree.root
    hashes, names = snapshot(root), _listing(root)

    class Boxes:
        def save_list(self, start, name):
            return str(tmp_path / "lista.csv")

    api._dialogs = Boxes()
    review = api.start_run("review", {"form": form(root, tmp_path / "saida")})["run_id"]
    ids = [row["id"] for row in finish(api, review)[-1]["list_rows"]]
    marked = api.start_run("extract_marked", {
        "run_id": review, "ids": ids[::2], "output_dir": str(tmp_path / "saida")})["run_id"]
    assert finish(api, marked)[-1]["output_dir"]
    assert api.save_list(review, ids) == {"path": str(tmp_path / "lista.csv")}
    checked = api.start_run("check_list", {"path": str(tmp_path / "lista.csv")})["run_id"]
    assert len(finish(api, checked)[-1]["list_rows"]) == len(ids)
    assert snapshot(root) == hashes and _listing(root) == names


def test_seeing_pages_leaves_the_input_untouched(api, sample_tree, tmp_path):
    """With and without highlight, in several widths; no image is written anywhere (US4)."""
    root = sample_tree.root
    review = api.start_run("review", {"form": form(root, tmp_path / "saida")})["run_id"]
    done = finish(api, review)[-1]
    hashes, names, everything = snapshot(root), _listing(root), _listing(tmp_path)
    try:
        for i, row in enumerate(done["list_rows"], start=1):
            result = api.render_page({"path": row["path"], "page": row["page"],
                                      "width_px": 200 * i, "request_id": i,
                                      "highlight": done["rule"] if i % 2 else None})
            assert result["status"] == "ok"
    finally:
        api._viewer.close()
    assert snapshot(root) == hashes and _listing(root) == names
    assert _listing(tmp_path) == everything


def test_preparing_a_folder_leaves_the_input_untouched(api, ocr_tree, write_config):
    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\n')
    root = ocr_tree.root
    hashes, names = snapshot(root), _listing(root)
    for answer in (False, True):  # only the estimate and the sample; then everything
        run_id = api.start_run("fill", {"input_dir": str(root)})["run_id"]
        after, messages = 0, []
        while not any(m["kind"] in ("done", "refused", "failed") for m in messages):
            batch = api.next_events(run_id, after)
            after = batch["last"]
            messages += batch["messages"]
            for message in batch["messages"]:
                if message["kind"] == "question":
                    api.answer(message["question_id"], answer)
        assert messages[-1]["kind"] == "done"
    api.ocr_status()
    api.clear_ocr(None)
    assert snapshot(root) == hashes and _listing(root) == names
