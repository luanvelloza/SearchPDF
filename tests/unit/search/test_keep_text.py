"""Not keeping the text read (014 FR-015, FR-016, SC-007): nothing is written, what is already
kept is still used, and the result is the one of a run that keeps it."""

import pytest

from spdf.extraction.ocr import registry
from spdf.extraction.ocr.cache import DB_NAME, OcrCache
from spdf.search import (
    FillNotKeptError,
    SearchRequest,
    prepare_extract,
    prepare_fill,
    prepare_find,
    run_fill,
    run_find,
)
from tests.conftest import windows_ocr_ready
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.pdf_factory import make_scanned_pdf, make_text_pdf, maria, scanned_receipt


REAL_ENGINES = registry.discover_engines


@pytest.fixture(autouse=True)
def fake_ocr(monkeypatch):
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


@pytest.fixture
def scanned(tmp_path):
    root = tmp_path / "RH"
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 3)
    make_scanned_pdf(root / "b.pdf", [scanned_receipt("JOÃO CARLOS SOUZA")] * 2)
    make_text_pdf(root / "t.pdf", [maria(1)])
    return root


def _choose(write_config, value):
    if value is not None:
        write_config(f'[ocr]\nkeep_text = "{value}"\n')


def _find(root, workers=1, no_cache=False, engine="fake", include=()):
    request = SearchRequest(term="maria jose", input_dir=str(root), ocr=True, ocr_engine=engine,
                            workers=workers, no_cache=no_cache, quiet=True, include=include)
    options = prepare_find(request).options
    return options, run_find(options)


def _found(report):
    return sorted((pdf.relative_path.as_posix(), match.page_number) for pdf, match in report.matches)


def _kept(cache_dir):
    cache = OcrCache(cache_dir)
    try:
        return cache.stats().pages
    finally:
        cache.close()


@pytest.mark.parametrize("value, keep", [(None, False), ("ask", False), ("no", False),
                                         ("yes", True)])
def test_the_options_get_a_yes_or_no(write_config, scanned, tmp_path, value, keep):
    _choose(write_config, value)
    for prepare, request in ((prepare_find, SearchRequest(term="x", input_dir=str(scanned))),
                             (prepare_extract, SearchRequest(term="x", input_dir=str(scanned),
                                                             output_dir=str(tmp_path / "out"))),
                             (prepare_fill, SearchRequest(term="", input_dir=str(scanned)))):
        prepared = prepare(request)
        assert prepared.options.keep_text is keep
        assert prepared.settings.keep_text == (value or "ask")


# Two processes need an engine the worker processes find: the one of Windows.
TWO = pytest.param(2, "windows", marks=pytest.mark.skipif(
    not windows_ocr_ready(), reason="OCR do Windows (pt-BR) indisponível"))


@pytest.mark.parametrize("workers, engine", [(1, "fake"), TWO])
@pytest.mark.parametrize("value", [None, "no"])
def test_nothing_is_created(write_config, scanned, isolated_ocr_cache, monkeypatch, workers, engine,
                            value):
    _choose(write_config, value)
    if engine == "windows":
        monkeypatch.setattr(registry, "discover_engines", REAL_ENGINES)
    _, report = _find(scanned, workers, engine=engine)
    assert report.pages_ocr == 5
    assert not (isolated_ocr_cache / DB_NAME).exists()
    assert list(isolated_ocr_cache.iterdir()) == []


def test_the_same_result_as_keeping(write_config, scanned):
    """SC-007: only the speed of the next run changes."""
    _choose(write_config, "no")
    _, not_kept = _find(scanned)
    _choose(write_config, "yes")
    _, kept = _find(scanned)
    assert _found(not_kept) == _found(kept) and _found(kept)
    assert not_kept.exit_code() == kept.exit_code() == 0
    assert (not_kept.pages_ocr, kept.pages_ocr) == (5, 5)


def test_text_already_kept_is_used_and_nothing_is_added(write_config, scanned, isolated_ocr_cache):
    _choose(write_config, "yes")
    _find(scanned, include=("a.pdf",))
    assert _kept(isolated_ocr_cache) == 3
    _choose(write_config, "no")
    _, report = _find(scanned)
    assert report.pages_ocr_cached == 3 and report.pages_ocr == 5
    assert _kept(isolated_ocr_cache) == 3


def test_no_cache_with_no_does_not_write(write_config, scanned, isolated_ocr_cache):
    _choose(write_config, "yes")
    _find(scanned)
    before = _kept(isolated_ocr_cache)
    _choose(write_config, "no")
    _, report = _find(scanned, no_cache=True)
    assert report.pages_ocr_cached == 0 and report.pages_ocr == 5
    assert _kept(isolated_ocr_cache) == before == 5


def test_no_cache_with_no_and_no_file_creates_nothing(write_config, scanned, isolated_ocr_cache):
    _choose(write_config, "no")
    _find(scanned, no_cache=True)
    assert list(isolated_ocr_cache.iterdir()) == []


@pytest.mark.parametrize("value", [None, "no"])
def test_the_fill_refuses_not_keeping(write_config, scanned, isolated_ocr_cache, value):
    _choose(write_config, value)
    options = prepare_fill(SearchRequest(term="", input_dir=str(scanned),
                                         ocr_engine="fake", workers=1)).options
    with pytest.raises(FillNotKeptError, match="opção atual é não guardar"):
        run_fill(options)
    assert list(isolated_ocr_cache.iterdir()) == []
