"""Survey and fill workers of `spdf ocr fill` (specs/011-ocr-command, research R2 and R3)."""

import dataclasses
from pathlib import Path, PurePath

import pytest

import spdf.search.worker as worker
from spdf.extraction import OcrCache
from spdf.extraction.ocr.context import OcrSettings
from spdf.search.worker import fill_file, process_file, survey_file
from spdf.shared import FailureReason, FillTask, MatchMode, PdfFile
from tests.fake_ocr import FakeEngine
from tests.pdf_factory import (
    BAD_LAYER,
    filler,
    make_corrupt_pdf,
    make_encrypted_pdf,
    make_scanned_pdf,
    make_text_pdf,
    scanned_receipt,
)


def _pdf(path: Path) -> PdfFile:
    return PdfFile(path, PurePath(path.name), path.stat().st_size)


@pytest.fixture
def settings(tmp_path) -> OcrSettings:
    return OcrSettings(engine_name="fake", rotate="none", cache_dir=str(tmp_path / "cache"))


@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setattr(worker, "_engine", lambda name: fake)
    return fake


@pytest.fixture
def scanned(tmp_path) -> PdfFile:
    return _pdf(make_scanned_pdf(tmp_path / "scan.pdf", [scanned_receipt()] * 3))


def _cache(settings: OcrSettings) -> OcrCache:
    return OcrCache(Path(settings.cache_dir))


# -- survey_file ------------------------------------------------------------------------------
def test_survey_lists_only_the_pages_that_need_ocr(tmp_path, settings, scanned, monkeypatch):
    monkeypatch.setattr(worker, "_engine", lambda name: pytest.fail("engine loaded"))
    text = _pdf(make_text_pdf(tmp_path / "texto.pdf", [filler(1), filler(2)]))
    survey = survey_file(scanned, settings)
    assert (survey.pages_total, survey.to_read, survey.stored, survey.not_needed) == (3, (1, 2, 3), 0, 0)
    survey = survey_file(text, settings)
    assert (survey.pages_total, survey.to_read, survey.not_needed) == (2, (), 2)
    assert survey.failure is None


def test_survey_with_force_includes_the_bad_layer_scan(tmp_path, settings):
    bad = _pdf(make_scanned_pdf(tmp_path / "ruim.pdf", [scanned_receipt()], layer_text=BAD_LAYER))
    assert survey_file(bad, settings).to_read == ()
    assert survey_file(bad, dataclasses.replace(settings, force=True)).to_read == (1,)


def test_survey_skips_stored_pages_unless_no_cache(settings, scanned):
    cache = _cache(settings)
    cache.put(scanned, 2, "fake", settings.dpi, "texto", settings.rotate)
    cache.put(scanned, 3, "outro", settings.dpi, "texto", settings.rotate)  # other engine
    cache.close()
    survey = survey_file(scanned, settings)
    assert (survey.to_read, survey.stored) == ((1, 3), 1)
    survey = survey_file(scanned, dataclasses.replace(settings, use_cache=False))
    assert (survey.to_read, survey.stored) == ((1, 2, 3), 1)


def test_survey_of_a_bad_pdf_is_a_failure(tmp_path, settings):
    for path, reason in ((make_encrypted_pdf(tmp_path / "senha.pdf"), FailureReason.PASSWORD),
                         (make_corrupt_pdf(tmp_path / "ruim.pdf"), FailureReason.CORRUPT)):
        survey = survey_file(_pdf(path), settings)
        assert survey.failure is not None and survey.failure.reason is reason
        assert survey.to_read == ()


# -- fill_file --------------------------------------------------------------------------------
def test_fill_reads_only_the_pages_of_the_task_and_stores_them(settings, scanned, engine):
    result = fill_file(FillTask(scanned, (1, 3)), settings)
    assert len(engine.calls) == 2
    assert (result.pages_done, result.pages_stored, result.failure) == (2, 0, None)
    assert result.ocr_seconds > 0
    assert result.text_bytes == 2 * len(engine.text.encode("utf-8"))
    cache = _cache(settings)
    assert cache.stored_pages(scanned, "fake", settings.dpi, settings.rotate) == {1, 3}
    cache.close()


def test_fill_stores_what_extract_would_store(tmp_path, settings, scanned, engine, monkeypatch):
    fill_file(FillTask(scanned, (1, 2, 3)), settings)
    other = dataclasses.replace(settings, cache_dir=str(tmp_path / "cache2"))
    process_file(scanned, MatchMode.NORMALIZED, "maria", other)
    rows = []
    for s in (settings, other):
        cache = _cache(s)
        rows.append([(page, cache.get(scanned, page, "fake", s.dpi, s.rotate))
                     for page in sorted(cache.stored_pages(scanned, "fake", s.dpi, s.rotate))])
        cache.close()
    assert rows[0] == rows[1] and len(rows[0]) == 3


def test_a_page_stored_meanwhile_is_not_read_again(settings, scanned, engine):
    cache = _cache(settings)
    cache.put(scanned, 2, "fake", settings.dpi, "de outra execução", settings.rotate)
    cache.close()
    result = fill_file(FillTask(scanned, (1, 2)), settings)
    assert len(engine.calls) == 1
    assert (result.pages_done, result.pages_stored) == (1, 1)


def test_no_cache_reads_again_and_replaces(settings, scanned, engine):
    cache = _cache(settings)
    cache.put(scanned, 1, "fake", settings.dpi, "velho", settings.rotate)
    cache.close()
    result = fill_file(FillTask(scanned, (1,)), dataclasses.replace(settings, use_cache=False))
    assert len(engine.calls) == 1 and result.pages_done == 1
    cache = _cache(settings)
    assert cache.get(scanned, 1, "fake", settings.dpi, settings.rotate) == engine.text
    cache.close()


def test_engine_failure_is_reported_and_nothing_is_stored(settings, scanned, monkeypatch):
    monkeypatch.setattr(worker, "_engine", lambda name: FakeEngine(fail=True))
    result = fill_file(FillTask(scanned, (1, 2)), settings)
    assert result.pages_done == 0 and result.text_bytes == 0
    assert [f.page_number for f in result.ocr_failures] == [1, 2]
    cache = _cache(settings)
    assert cache.stored_pages(scanned, "fake", settings.dpi, settings.rotate) == set()
    cache.close()


def test_fill_of_a_vanished_pdf_is_a_failure(tmp_path, settings, engine):
    path = make_text_pdf(tmp_path / "some.pdf", [filler(1)])
    pdf = _pdf(path)
    path.unlink()
    result = fill_file(FillTask(pdf, (1,)), settings)
    assert result.failure is not None and result.pages_done == 0
