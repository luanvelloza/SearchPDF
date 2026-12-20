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


# -- US2: list and reset (T025) ---------------------------------------------------------
def test_list_settings_without_file(isolated_config):
    from spdf.search.config_admin import list_settings

    listing = list_settings()
    assert not listing.file_exists and listing.path == isolated_config / "config.toml"
    assert {v.source for v in listing.settings} == {ValueSource.DEFAULT}
    assert [v.key.name for v in listing.settings][:2] == ["ocr.enabled", "ocr.engine"]
    assert listing.backups == () and listing.warnings == ()


def test_list_reset_and_reset_all(engines, isolated_config):
    from spdf.search.config_admin import list_settings, reset_all, reset_setting

    update_setting("ocr.engine", "rapidocr")
    update_setting("ocr.dpi", "400")
    listing = list_settings()
    assert listing.file_exists
    sources = {v.key.name: v.source for v in listing.settings}
    assert sources["ocr.engine"] is ValueSource.CONFIG and sources["ocr.rotate"] is ValueSource.DEFAULT
    out = reset_setting("ocr.engine")
    assert out.back_to_default and out.display == "windows"
    assert load_config().values == {"ocr.dpi": 400}
    out = reset_all()
    assert out.key is None and out.removed_backups == 0 and out.backup is None
    assert not (isolated_config / "config.toml").exists()
    with pytest.raises(ConfigUsageError, match="Chave desconhecida"):
        reset_setting("ocr.engin")


def test_reset_all_deletes_backups(isolated_config):
    from spdf.search.config_admin import list_settings, reset_all

    (isolated_config / "config.toml.bak").write_text("[ocr", encoding="utf-8")
    (isolated_config / "config.toml.2.bak").write_text("[ocr", encoding="utf-8")
    assert [p.name for p in list_settings().backups] == ["config.toml.bak", "config.toml.2.bak"]
    assert reset_all().removed_backups == 2
    assert list(isolated_config.iterdir()) == []


# -- US3: cache limit (T030) ------------------------------------------------------------
def _fill_cache(cache_dir, tmp_path, megabytes):
    from pathlib import PurePath

    from spdf.extraction.ocr.cache import OcrCache
    from spdf.shared import PdfFile
    from tests.pdf_factory import filler, make_text_pdf

    pdf_path = tmp_path / "grande.pdf"
    make_text_pdf(pdf_path, [filler(1)])
    pdf = PdfFile(pdf_path, PurePath("grande.pdf"), pdf_path.stat().st_size)
    cache = OcrCache(cache_dir)
    for page in range(1, megabytes + 1):
        cache.put(pdf, page, "windows", 300, "x" * (1024 ** 2))
    cache.close()


def test_cache_limit_below_usage_warns(isolated_ocr_cache, tmp_path):
    _fill_cache(isolated_ocr_cache, tmp_path, 110)
    out = update_setting("ocr.cache_max", "100MB")
    assert any("o excesso será descartado na próxima busca com OCR (ou agora: spdf ocr clear)" in w
               for w in out.warnings)
    assert out.warnings[0].startswith("O texto guardado ocupa ")


def test_cache_limit_in_effect_and_range(write_config):
    assert effective_extract_settings(ExtractRequest()).cache_limit == 1 << 30
    write_config('[ocr]\ncache_max = "500MB"\n')
    assert effective_extract_settings(ExtractRequest()).cache_limit == 500 * 1024 ** 2
    assert update_setting("ocr.cache_max", "200MB").warnings == ()  # empty cache: no warning
    with pytest.raises(ConfigUsageError, match="de 100 MB a 100 GB"):
        update_setting("ocr.cache_max", "50MB")


# -- US4: OCR on/off and the OCR keys (T035) --------------------------------------------
@pytest.mark.parametrize("request_kw,enabled,ocr,source", [
    ({"ocr": True}, False, True, "cli"),
    ({"ocr": True}, True, True, "cli"),
    ({"no_ocr": True}, True, False, None),
    ({}, True, True, "config"),
    ({}, False, False, None),
])
def test_ocr_on_off_table(write_config, request_kw, enabled, ocr, source):
    if enabled:
        write_config("[ocr]\nenabled = true\n")
    s = effective_extract_settings(ExtractRequest(**request_kw))
    assert (s.ocr, s.ocr_source) == (ocr, source)


@pytest.mark.parametrize("request_kw,enabled,message", [
    ({"ocr": True, "no_ocr": True}, False, "--ocr e --no-ocr não podem ser usados juntos."),
    ({"dpi": 400}, False, "--ocr-dpi só pode ser usado junto com --ocr."),
    ({"no_cache": True}, False, "--no-cache só pode ser usado junto com --ocr."),
    ({"engine": "rapidocr", "ocr_force": True}, False, "--ocr-engine só pode ser usado junto com --ocr."),
    ({"no_ocr": True, "dpi": 400}, True, "--ocr-dpi não pode ser usado com --no-ocr."),
    ({"ocr": True, "rotate": "x"}, False, "--ocr-rotate aceita: auto, cw, ccw, 180, none."),
    ({"ocr": True, "dpi": 1000}, False, "--ocr-dpi fora da faixa permitida (72 a 600)."),
    ({"ocr": True, "min_chars": -1}, False, "--ocr-min-chars fora da faixa permitida (0 ou mais)."),
])
def test_usage_errors(write_config, request_kw, enabled, message):
    if enabled:
        write_config("[ocr]\nenabled = true\n")
    with pytest.raises(ConfigUsageError) as info:
        effective_extract_settings(ExtractRequest(**request_kw))
    assert str(info.value) == message


def test_ocr_options_allowed_when_enabled_by_config(write_config):
    write_config("[ocr]\nenabled = true\n")
    s = effective_extract_settings(ExtractRequest(dpi=400, no_cache=True))
    assert s.ocr and s.dpi == 400


def test_stored_ocr_keys_never_error_and_follow_precedence(write_config):
    write_config('[ocr]\ndpi = 400\nrotate = "cw"\nmin_chars = 30\n')
    s = effective_extract_settings(ExtractRequest())
    assert not s.ocr and (s.dpi, s.rotate, s.min_chars) == (400, "cw", 30)
    s = effective_extract_settings(ExtractRequest(ocr=True, dpi=500, rotate="auto"))
    assert (s.dpi, s.rotate, s.min_chars) == (500, "auto", 30)


# -- US5: problem files (T043) ----------------------------------------------------------
def test_unreadable_file_is_never_overwritten(write_config):
    from spdf.search.config_admin import ConfigFileError, reset_setting

    path = write_config("[ocr")
    for action in (lambda: update_setting("ocr.dpi", "400"), lambda: reset_setting("ocr.dpi")):
        with pytest.raises(ConfigFileError, match="não pôde ser lida .*spdf config reset --all"):
            action()
    assert path.read_text(encoding="utf-8") == "[ocr"


def test_reset_all_keeps_an_unreadable_file_as_a_new_copy(write_config, isolated_config):
    from spdf.search.config_admin import reset_all

    (isolated_config / "config.toml.bak").write_text("velho", encoding="utf-8")
    write_config("[ocr")
    out = reset_all()
    assert out.backup == isolated_config / "config.toml.2.bak" and out.removed_backups == 0
    assert (isolated_config / "config.toml.bak").read_text(encoding="utf-8") == "velho"
    assert not (isolated_config / "config.toml").exists()


def test_write_failure_becomes_a_file_error(monkeypatch):
    from spdf.config import store
    from spdf.search.config_admin import ConfigFileError

    def boom(src, dst):
        raise OSError(28, "disco cheio")

    monkeypatch.setattr(store.os, "replace", boom)
    with pytest.raises(ConfigFileError, match="Não foi possível gravar .*disco cheio. Nada foi alterado."):
        update_setting("ocr.dpi", "400")


def test_no_config_folder(monkeypatch):
    from pathlib import Path

    from spdf.search.config_admin import ConfigFileError, reset_all

    monkeypatch.delenv("SPDF_CONFIG_DIR")
    monkeypatch.delenv("APPDATA", raising=False)

    def fail(cls):
        raise RuntimeError("no home")

    monkeypatch.setattr(Path, "home", classmethod(fail))
    for action in (lambda: update_setting("ocr.dpi", "400"), reset_all):
        with pytest.raises(ConfigFileError, match="APPDATA ausente"):
            action()
    s = effective_extract_settings(ExtractRequest())
    assert s.dpi == 300 and [w.kind.value for w in s.warnings] == ["no_location"]


def test_read_warnings_reach_extract_settings(write_config):
    write_config('[ocr]\ndpi = 5000\ncor = "azul"\n')
    s = effective_extract_settings(ExtractRequest())
    assert s.dpi == 300
    assert [w.key for w in s.warnings] == ["ocr.dpi", "ocr.cor"]


# -- 003 US4: fuzzy on/off, threshold and config (T025) ---------------------------------
@pytest.mark.parametrize("request_kw,enabled,fuzzy,source,skipped", [
    ({"fuzzy": True}, False, True, "cli", None),
    ({"fuzzy": True}, True, True, "cli", None),
    ({"no_fuzzy": True}, True, False, None, None),
    ({}, True, True, "config", None),
    ({"exact": True}, True, False, None, "exact"),
    ({"regex": True}, True, False, None, "regex"),
    ({}, False, False, None, None),
])
def test_fuzzy_on_off_table(write_config, request_kw, enabled, fuzzy, source, skipped):
    if enabled:
        write_config("[fuzzy]\nenabled = true\n")
    s = effective_extract_settings(ExtractRequest(**request_kw))
    assert (s.fuzzy, s.fuzzy_source, s.fuzzy_skipped) == (fuzzy, source, skipped)


@pytest.mark.parametrize("request_kw,enabled,message", [
    ({"fuzzy": True, "no_fuzzy": True}, False, "--fuzzy e --no-fuzzy não podem ser usados juntos."),
    ({"fuzzy": True, "exact": True}, False, "--fuzzy e --exact não podem ser usados juntos."),
    ({"fuzzy": True, "regex": True}, True, "--fuzzy e --regex não podem ser usados juntos."),
    ({"fuzzy_threshold": 90}, False, "--fuzzy-threshold só pode ser usado junto com --fuzzy."),
    ({"no_fuzzy": True, "fuzzy_threshold": 90}, True,
     "--fuzzy-threshold não pode ser usado com --no-fuzzy."),
    ({"fuzzy": True, "fuzzy_threshold": 150}, False,
     "--fuzzy-threshold fora da faixa permitida (0 a 100)."),
])
def test_fuzzy_usage_errors(write_config, request_kw, enabled, message):
    if enabled:
        write_config("[fuzzy]\nenabled = true\n")
    with pytest.raises(ConfigUsageError) as info:
        effective_extract_settings(ExtractRequest(**request_kw))
    assert str(info.value) == message


def test_fuzzy_threshold_precedence_and_stored_value_never_errors(write_config):
    write_config("[fuzzy]\nthreshold = 90\n")
    s = effective_extract_settings(ExtractRequest())
    assert not s.fuzzy and s.fuzzy_threshold == 90
    assert effective_extract_settings(ExtractRequest(fuzzy=True)).fuzzy_threshold == 90
    assert effective_extract_settings(
        ExtractRequest(fuzzy=True, fuzzy_threshold=80)).fuzzy_threshold == 80


def test_ocr_engine_alone_only_with_a_list():
    """010 (Session 2026-12-07): with --from-csv, --ocr-engine names the engine of the pages the
    list says were read by OCR, without turning the OCR on for the other pages."""
    from spdf.search.config_admin import ExtractRequest, effective_extract_settings

    settings = effective_extract_settings(ExtractRequest(engine="rapidocr", from_list=True))
    assert (settings.ocr, settings.engine, settings.engine_source.value) == (
        False, "rapidocr", "cli")
    with pytest.raises(ConfigUsageError, match="--ocr-engine só pode ser usado junto com --ocr"):
        effective_extract_settings(ExtractRequest(engine="rapidocr"))
    with pytest.raises(ConfigUsageError, match="--ocr-dpi só pode ser usado junto com --ocr"):
        effective_extract_settings(ExtractRequest(engine="rapidocr", dpi=200, from_list=True))


# -- 014: ocr.keep_text (T022) -----------------------------------------------------------
@pytest.mark.parametrize("value", ["yes", "no"])
def test_keep_text_is_saved_and_read(isolated_config, value):
    out = update_setting("ocr.keep_text", value)
    assert (out.value, out.back_to_default) == (value, False)
    assert effective_extract_settings(ExtractRequest()).keep_text == value


def test_keep_text_starts_as_ask_and_reset_goes_back_to_it(isolated_config):
    from spdf.search.config_admin import list_settings, reset_all, reset_setting

    assert effective_extract_settings(ExtractRequest()).keep_text == "ask"
    update_setting("ocr.keep_text", "no")
    reset_setting("ocr.keep_text")
    assert get_setting("ocr.keep_text").value == "ask"
    update_setting("ocr.keep_text", "yes")
    reset_all()
    view = next(v for v in list_settings().settings if v.key.name == "ocr.keep_text")
    assert view.value == "ask"
    assert view.key.description == "Guardar o texto lido pelo OCR: ask (perguntar), yes ou no"


def test_keep_text_refuses_another_value(isolated_config):
    with pytest.raises(ConfigUsageError, match="ask, yes ou no"):
        update_setting("ocr.keep_text", "sim")
    assert get_setting("ocr.keep_text").value == "ask"
