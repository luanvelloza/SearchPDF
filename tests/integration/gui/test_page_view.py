"""Seeing a page found, drawn by the preview process (013 US4, FR-020, FR-021, SC-013)."""

from __future__ import annotations

import base64
import io
import os
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.pages import PageViewer
from spdf.gui.store import WindowStore
from spdf.search import Highlight, page_view
from spdf.shared import MatchMode
from tests.conftest import FUZZY_TERM
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.integration.gui.test_input_untouched import finish, form
from tests.integration.gui.test_same_as_cli import TREES
from tests.pdf_factory import make_corrupt_pdf, make_encrypted_pdf, make_text_pdf

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

RULE = {"term": "maria jose", "mode": "normalized", "threshold": None}


# -- page_view (search) ----------------------------------------------------------------
def test_highlight_status(tmp_path):
    root = tmp_path / "RH"
    root.mkdir()
    TREES["ocr"](root)
    text = root / "2025/03-Marco/Folha/folha.pdf"
    scan = root / "2025/03-Marco/Ponto/ponto_marco.pdf"
    rule = Highlight("maria jose", MatchMode.NORMALIZED)
    found = page_view(text, 1, 600, rule)
    assert found.highlight_status == "found" and found.highlights and found.page_count == 2
    none = page_view(text, 2, 600, rule)
    assert (none.highlight_status, none.highlights) == ("none", ())
    scanned = page_view(scan, 2, 600, rule)
    assert (scanned.highlight_status, scanned.highlights) == ("ocr", ())
    assert page_view(text, 1, 600).highlights == ()


def test_approximate_pages_are_highlighted_too(fuzzy_tree):
    path = fuzzy_tree.root / "2025/04-Abril/Ponto/ponto.pdf"
    rule = Highlight(FUZZY_TERM, MatchMode.NORMALIZED, 85)
    assert page_view(path, 1, 600, rule).highlight_status == "found"
    assert page_view(path, 1, 600, Highlight(FUZZY_TERM, MatchMode.NORMALIZED)) \
        .highlight_status == "none"


# -- the preview process ------------------------------------------------------------------
@pytest.fixture
def viewer():
    viewer = PageViewer()
    yield viewer
    viewer.close()


@pytest.fixture
def pdf(tmp_path):
    return make_text_pdf(tmp_path / "RH" / "folha.pdf", [["MARIA JOSE DA SILVA"], ["outra"]])


def _ask(path, request_id=1, **changes) -> dict:
    return {"path": str(path), "page": 1, "width_px": 800, "highlight": RULE,
            "request_id": request_id, **changes}


def _image(result: dict) -> Image.Image:
    head, data = result["image"].split(",", 1)
    assert head == "data:image/jpeg;base64"
    return Image.open(io.BytesIO(base64.b64decode(data)))


def test_a_page_comes_as_a_jpeg_with_the_boxes(viewer, pdf):
    result = viewer.view(_ask(pdf))
    assert set(result) == {"status", "image", "width", "height", "page_count", "highlights",
                           "highlight_status"}
    assert (result["status"], result["page_count"], result["highlight_status"]) == ("ok", 2,
                                                                                    "found")
    image = _image(result)
    assert image.format == "JPEG" and image.size == (result["width"], result["height"])
    [box] = result["highlights"]
    assert all(0 <= v <= 1 for v in box)


def test_files_that_cannot_be_shown(viewer, pdf, tmp_path):
    assert viewer.view(_ask(tmp_path / "sumiu.pdf", 1)) == {"status": "missing"}
    for i, path in enumerate([make_encrypted_pdf(tmp_path / "senha.pdf"),
                              make_corrupt_pdf(tmp_path / "ruim.pdf")], start=2):
        assert viewer.view(_ask(path, i)) == {"status": "unreadable"}
    assert viewer.view(_ask(pdf, 9, page=7)) == {"status": "unreadable"}
    assert viewer.view(_ask(pdf, 10))["status"] == "ok"  # the process is still fine


def test_only_the_most_recent_request_counts(viewer, pdf):
    viewer.open()
    results: dict[int, str] = {}

    def ask(request_id):
        results[request_id] = viewer.view(_ask(pdf, request_id, width_px=3000))["status"]

    threads = []
    with viewer._talk:  # a page is being drawn: the requests pile up
        for request_id in (1, 2, 3):
            threads.append(threading.Thread(target=ask, args=(request_id,)))
            threads[-1].start()
        while viewer._latest < 3:
            time.sleep(0.01)
    for thread in threads:
        thread.join(30)
    assert results == {1: "stale", 2: "stale", 3: "ok"}
    assert viewer.view(_ask(pdf, 2)) == {"status": "stale"}


def test_the_process_is_opened_again_if_it_falls(viewer, pdf):
    assert viewer.view(_ask(pdf, 1))["status"] == "ok"
    first = viewer._process
    first.kill()
    first.join(10)
    assert viewer.view(_ask(pdf, 2))["status"] == "ok"
    assert viewer._process.pid != first.pid


def _falls(connection):
    """A preview process brought down by every page."""
    connection.recv()
    os._exit(3)


def test_a_page_that_always_brings_it_down(pdf):
    viewer = PageViewer(target=_falls)
    try:
        assert viewer.view(_ask(pdf)) == {"status": "unreadable"}
    finally:
        viewer.close()


def _hangs(connection):
    connection.recv()
    time.sleep(60)


def test_a_page_that_never_ends(pdf):
    viewer = PageViewer(target=_hangs, timeout=0.5)
    try:
        assert viewer.view(_ask(pdf)) == {"status": "unreadable"} and viewer._process is None
    finally:
        viewer.close()


def test_it_closes_with_the_window(viewer, pdf):
    viewer.view(_ask(pdf))
    process = viewer._process
    viewer.close()
    process.join(10)
    assert not process.is_alive()


def test_a_wide_page_in_less_than_two_seconds(viewer, tmp_path):
    """SC-013, with a PDF of hundreds of pages and the process already open."""
    big = make_text_pdf(tmp_path / "grande.pdf",
                        [["MARIA JOSE DA SILVA"] + ["linha de texto"] * 40] * 400)
    viewer.open()
    viewer.view(_ask(big, 1, page=1, width_px=300))
    started = time.perf_counter()
    result = viewer.view(_ask(big, 2, page=390, width_px=1600))
    elapsed = time.perf_counter() - started
    assert result["width"] >= 1600 and elapsed < 2, elapsed


# -- the bridge ----------------------------------------------------------------------------
@pytest.fixture
def api(tmp_path, write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})
    api = GuiApi(WindowStore(tmp_path / "dados-janela"))
    yield api
    api._viewer.close()


def _review(api, root: Path, tmp_path: Path, **changes) -> dict:
    run_id = api.start_run("review", {"form": form(root, tmp_path / "x", **changes)})["run_id"]
    return finish(api, run_id)[-1]


def test_only_pdfs_of_a_list_of_this_window(api, clean_tree, tmp_path):
    march = clean_tree.root / "2025/03-Marco/folha.pdf"
    other = clean_tree.root / "2025/04-Abril/ponto.pdf"
    assert api.render_page(_ask(march))["error"]["code"] == "not_listed"
    done = _review(api, clean_tree.root, tmp_path)
    row = done["list_rows"][0]
    result = api.render_page(_ask(row["path"], page=row["page"], highlight=done["rule"]))
    assert (result["status"], result["highlight_status"]) == ("ok", "found")
    assert api.render_page(_ask(other, 2))["error"]["code"] == "not_listed"
    no_rule = api.render_page(_ask(row["path"], 3, highlight=None))
    assert no_rule["highlights"] == []


def test_the_pages_of_an_extraction_may_be_seen(api, clean_tree, tmp_path):
    run_id = api.start_run("extract", {"form": form(clean_tree.root, tmp_path / "s")})["run_id"]
    done = finish(api, run_id)[-1]
    path = clean_tree.root / "2025/03-Marco/folha.pdf"
    assert api.render_page(_ask(path, highlight=done["rule"]))["highlight_status"] == "found"


def test_the_limits_of_a_request(api, clean_tree, tmp_path):
    path = _review(api, clean_tree.root, tmp_path)["list_rows"][0]["path"]
    assert api.render_page(_ask(path, 1, page=0))["error"]["code"] == "unexpected"
    small = api.render_page(_ask(path, 2, width_px=10))
    assert 200 <= small["width"] <= 201
    large = api.render_page(_ask(path, 3, width_px=99_999))
    assert max(large["width"], large["height"]) <= 4096


def test_pages_read_by_ocr_have_no_highlight(api, tmp_path):
    root = tmp_path / "RH"
    root.mkdir()
    TREES["ocr"](root)
    done = _review(api, root, tmp_path, ocr=True, ocr_engine="fake")
    for i, row in enumerate(done["list_rows"], start=1):
        result = api.render_page(_ask(row["path"], i, page=row["page"], highlight=done["rule"]))
        assert result["highlight_status"] == ("ocr" if row["via_ocr"] else "found")
        assert bool(result["highlights"]) == (row["via_ocr"] is None)
