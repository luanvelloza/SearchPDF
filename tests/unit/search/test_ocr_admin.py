from datetime import datetime
from pathlib import Path

import pytest

from spdf.extraction.ocr import registry
from spdf.extraction.ocr.cache import OcrCache
from spdf.search.ocr_admin import ocr_status, validate_ocr
from spdf.shared import ExtractOptions, PdfFile
from tests.fake_ocr import FakeEngine, FakeEntryPoint


class Heavy(FakeEngine):
    max_workers = 4


class Old(FakeEngine):
    api_version = 7


def _opts(tmp_path: Path, **kw) -> ExtractOptions:
    return ExtractOptions(target="x", input_dir=tmp_path, output_dir=tmp_path / "o",
                          started_at=datetime(2026, 1, 1), workers=14, ocr=True, **kw)


@pytest.fixture
def engines(monkeypatch):
    eps = {
        "windows": FakeEntryPoint("windows", lambda: FakeEngine(ready=False)),
        "rapidocr": FakeEntryPoint("rapidocr", Heavy),
        "velho": FakeEntryPoint("velho", Old),
    }
    monkeypatch.setattr(registry, "discover_engines", lambda: eps)


def test_default_not_ready_is_refused_without_fallback(engines, tmp_path):
    with pytest.raises(ValueError, match="'windows' não está pronto: motivo de teste"):
        validate_ocr(_opts(tmp_path))  # rapidocr is ready, but is never chosen silently


def test_explicit_engine_and_max_workers(engines, tmp_path):
    assert validate_ocr(_opts(tmp_path, ocr_engine="rapidocr")) == 4


def test_unknown_and_incompatible(engines, tmp_path):
    with pytest.raises(ValueError, match="desconhecido: xyz. Disponíveis: windows, rapidocr, velho"):
        validate_ocr(_opts(tmp_path, ocr_engine="xyz"))
    with pytest.raises(ValueError, match="outra versão do spdf"):
        validate_ocr(_opts(tmp_path, ocr_engine="velho"))


def test_ocr_status(engines, isolated_ocr_cache):
    statuses, stats = ocr_status()
    assert [s.name for s in statuses] == ["windows", "rapidocr", "velho"]
    assert statuses[0].is_default and not statuses[0].ready
    assert statuses[1].ready
    assert stats.pages == 0 and stats.limit_bytes == 1 << 30
    assert stats.path.parent == isolated_ocr_cache


def test_ocr_status_has_the_engines_of_the_cache(engines, isolated_ocr_cache, tmp_path):
    """FR-004: an engine with text kept appears even if it is not installed."""
    path = tmp_path / "a.pdf"
    path.write_bytes(b"%PDF-1.4")
    pdf = PdfFile(path, Path("a.pdf"), path.stat().st_size)
    cache = OcrCache(isolated_ocr_cache)
    cache.put(pdf, 1, "windows", 300, "texto")
    cache.put(pdf, 1, "antigo", 300, "texto")
    cache.close()
    _, stats = ocr_status()
    assert [(e.engine, e.pages) for e in stats.engines] == [("antigo", 1), ("windows", 1)]


# -- 011 US3: spdf ocr clear (research R10, R11) -----------------------------------------------
def _kept(cache_dir, tmp_path, *engines):
    path = tmp_path / "a.pdf"
    path.write_bytes(b"%PDF-1.4")
    pdf = PdfFile(path, Path("a.pdf"), path.stat().st_size)
    cache = OcrCache(cache_dir)
    for page, engine in enumerate(engines, start=1):
        cache.put(pdf, page, engine, 300, "texto " * 100)
    cache.close()


def test_clearable_engine_names_are_installed_or_kept(engines, isolated_ocr_cache, tmp_path):
    from spdf.search.ocr_admin import clearable_engine_names

    _kept(isolated_ocr_cache, tmp_path, "antigo", "windows")
    assert clearable_engine_names() == ["antigo", "rapidocr", "velho", "windows"]


def test_clear_ocr_cache_by_engine(engines, isolated_ocr_cache, tmp_path):
    from spdf.search.ocr_admin import clear_ocr_cache

    _kept(isolated_ocr_cache, tmp_path, "antigo", "windows", "windows")
    result = clear_ocr_cache("windows")
    assert (result.engine, result.pages) == ("windows", 2)
    _, stats = ocr_status()
    assert [e.engine for e in stats.engines] == ["antigo"]
    assert clear_ocr_cache("rapidocr").pages == 0          # installed, nothing kept
    with pytest.raises(ValueError, match="desconhecido: xyz.*antigo, rapidocr, velho, windows"):
        clear_ocr_cache("xyz")
    result = clear_ocr_cache()
    assert (result.engine, result.pages) == (None, 1)
