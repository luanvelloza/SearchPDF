"""Engine registry with the executable's edition (005, research R9, contracts/cli-changes.md)."""

import json

import pytest

from spdf.extraction.ocr.registry import discover_engines, installed_engine_names, load_engine
from spdf.shared import OTHER_ENGINES_HINT, current_edition


@pytest.fixture
def edition(tmp_path, monkeypatch):
    path = tmp_path / "edition.json"
    path.write_text(json.dumps({"name": "executável", "engines": ["windows"]}), encoding="utf-8")
    monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
    current_edition.cache_clear()
    yield
    current_edition.cache_clear()


def test_only_the_engines_of_the_edition_are_discovered(edition):
    assert set(discover_engines()) == {"windows"}
    assert installed_engine_names() == ["windows"]


def test_an_engine_left_out_is_unknown_with_the_hint(edition):
    with pytest.raises(ValueError) as info:
        load_engine("rapidocr")
    assert str(info.value) == ("Motor de OCR desconhecido: rapidocr. Disponíveis: windows. "
                               + OTHER_ENGINES_HINT)


def test_without_edition_nothing_changes(monkeypatch, tmp_path):
    monkeypatch.setenv("SPDF_EDITION_FILE", str(tmp_path / "nao-existe.json"))
    current_edition.cache_clear()
    assert {"windows", "rapidocr"} <= set(discover_engines())
    with pytest.raises(ValueError) as info:
        load_engine("naoexiste")
    assert OTHER_ENGINES_HINT not in str(info.value)
    current_edition.cache_clear()


def test_the_app_of_the_store_has_the_same_hint(tmp_path, monkeypatch):
    path = tmp_path / "edition.json"
    path.write_text(json.dumps({"name": "Microsoft Store", "engines": ["windows"]}),
                    encoding="utf-8")
    monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
    current_edition.cache_clear()
    try:
        assert installed_engine_names() == ["windows"]
        with pytest.raises(ValueError) as info:
            load_engine("rapidocr")
        assert str(info.value).endswith(OTHER_ENGINES_HINT)
        assert "executável" not in str(info.value)
    finally:
        current_edition.cache_clear()
