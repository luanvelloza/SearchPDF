"""Configuration rules shared by every interface (specs/009-config research R12)."""

import pytest

from spdf.config import ValueSource, load_config
from spdf.extraction.ocr import registry
from spdf.search.config_admin import (
    ConfigUsageError,
    ExtractRequest,
    effective_extract_settings,
    get_setting,
    update_setting,
)
from tests.fake_ocr import FakeEngine, FakeEntryPoint


@pytest.fixture
def engines(monkeypatch):
    eps = {
        "windows": FakeEntryPoint("windows", FakeEngine),
        "rapidocr": FakeEntryPoint("rapidocr", FakeEngine),
        "lento": FakeEntryPoint("lento", lambda: FakeEngine(ready=False)),
    }
    monkeypatch.setattr(registry, "discover_engines", lambda: eps)


# -- US1: update_setting for the engine (T015) ------------------------------------------
def test_update_engine_writes_and_reports(engines, isolated_config):
    out = update_setting("ocr.engine", "rapidocr")
    assert (out.value, out.display, out.back_to_default) == ("rapidocr", "rapidocr", False)
    assert out.path == isolated_config / "config.toml" and out.warnings == ()
    assert load_config().values == {"ocr.engine": "rapidocr"}
    assert get_setting("ocr.engine").source is ValueSource.CONFIG


def test_engine_not_installed_is_a_usage_error(engines):
    with pytest.raises(ConfigUsageError, match="desconhecido: xyz. Disponíveis: windows, lento, rapidocr"):
        update_setting("ocr.engine", "xyz")
    assert not load_config().exists


def test_engine_not_ready_is_saved_with_a_warning(engines):
    out = update_setting("ocr.engine", "lento")
    assert load_config().values == {"ocr.engine": "lento"}
    assert out.warnings == ("O motor de OCR 'lento' não está pronto: motivo de teste",)


def test_writing_the_default_goes_back_to_default(engines, isolated_config):
    update_setting("ocr.engine", "rapidocr")
    out = update_setting("ocr.engine", "windows")
    assert out.back_to_default and out.display == "windows"
    assert not (isolated_config / "config.toml").exists()


def test_unknown_key_and_invalid_value(engines):
    with pytest.raises(ConfigUsageError, match=r"Chave desconhecida: ocr.engin. Você quis dizer ocr.engine\?"):
        update_setting("ocr.engin", "x")
    with pytest.raises(ConfigUsageError, match="Valor inválido para ocr.dpi: 1000. Aceito: inteiro de 72 a 600"):
        update_setting("ocr.dpi", "1000")
    with pytest.raises(ConfigUsageError, match="Chave desconhecida"):
        get_setting("nada")


# -- US1: effective engine (T016) -------------------------------------------------------
def test_effective_engine_precedence(engines, write_config):
    s = effective_extract_settings(ExtractRequest())
    assert (s.engine, s.engine_source) == ("windows", ValueSource.DEFAULT)
    write_config('[ocr]\nengine = "rapidocr"\n')
    s = effective_extract_settings(ExtractRequest(ocr=True))
    assert (s.engine, s.engine_source) == ("rapidocr", ValueSource.CONFIG)
    s = effective_extract_settings(ExtractRequest(ocr=True, engine="windows"))
    assert (s.engine, s.engine_source) == ("windows", ValueSource.CLI)
    s = effective_extract_settings(ExtractRequest(ocr=False))  # a stored engine never errors
    assert s.ocr is False and s.engine == "rapidocr"
