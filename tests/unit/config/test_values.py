"""Value kinds of the configuration (specs/009-config research R6, contracts/cli-config.md)."""

import pytest

from spdf.config.keys import ConfigKey
from spdf.config.values import (
    ConfigValueError,
    ValueKind,
    accepted,
    display,
    from_file,
    parse,
    to_file,
)

MB = 1024 ** 2
GB = 1024 ** 3

ENABLED = ConfigKey("ocr.enabled", ValueKind.BOOL, False, "d")
DPI = ConfigKey("ocr.dpi", ValueKind.INT_RANGE, 300, "d", minimum=72, maximum=600)
MIN_CHARS = ConfigKey("ocr.min_chars", ValueKind.INT_RANGE, 50, "d", minimum=0)
ROTATE = ConfigKey("ocr.rotate", ValueKind.CHOICE, "auto", "d",
                   choices=("auto", "cw", "ccw", "180", "none"))
SIZE = ConfigKey("ocr.cache_max", ValueKind.SIZE, GB, "d", minimum=100 * MB, maximum=100 * GB)
ENGINE = ConfigKey("ocr.engine", ValueKind.ENGINE_NAME, "windows", "d")


@pytest.mark.parametrize("text,expected", [
    ("sim", True), ("SIM", True), ("não", False), ("nao", False), ("Não", False),
    ("true", True), ("false", False), ("on", True), ("off", False), ("1", True), ("0", False),
    (" yes ", True), ("no", False),
])
def test_bool_words(text, expected):
    assert parse(ENABLED, text) is expected


def test_bool_rejects_and_displays():
    with pytest.raises(ConfigValueError, match="Valor inválido para ocr.enabled: talvez. Aceito: sim ou não"):
        parse(ENABLED, "talvez")
    assert display(ENABLED, True) == "sim" and display(ENABLED, False) == "não"
    assert to_file(ENABLED, True) is True


def test_int_range():
    assert parse(DPI, " 300 ") == 300
    with pytest.raises(ConfigValueError, match="Aceito: inteiro de 72 a 600"):
        parse(DPI, "300dpi")
    with pytest.raises(ConfigValueError, match="ocr.dpi: 1000"):
        parse(DPI, "1000")
    assert parse(MIN_CHARS, "0") == 0
    with pytest.raises(ConfigValueError, match="inteiro, 0 ou mais"):
        parse(MIN_CHARS, "-1")
    assert display(DPI, 300) == "300"


def test_choice():
    assert parse(ROTATE, "CW") == "cw"
    with pytest.raises(ConfigValueError, match="Aceito: auto, cw, ccw, 180 ou none"):
        parse(ROTATE, "diagonal")


@pytest.mark.parametrize("text,expected", [
    ("500MB", 500 * MB), ("500 mb", 500 * MB), ("1,5GB", int(1.5 * GB)), ("1.5GB", int(1.5 * GB)),
    ("2GB", 2 * GB), ("100MB", 100 * MB), ("100GB", 100 * GB),
])
def test_size_accepted(text, expected):
    assert parse(SIZE, text) == expected


@pytest.mark.parametrize("text", ["500", "500KB", "50MB", "200GB", "abc", "1.5.2GB"])
def test_size_rejected(text):
    with pytest.raises(ConfigValueError, match="de 100 MB a 100 GB"):
        parse(SIZE, text)


def test_size_normalized_and_displayed():
    assert to_file(SIZE, int(1.5 * GB)) == "1.5GB"
    assert to_file(SIZE, 2 * GB) == "2GB"
    assert to_file(SIZE, 500 * MB) == "500MB"
    assert display(SIZE, int(1.5 * GB)) == "1,5 GB"
    assert display(SIZE, 500 * MB) == "500,0 MB"
    for value in (int(1.5 * GB), 2 * GB, 500 * MB, 1234 * MB):
        assert parse(SIZE, to_file(SIZE, value)) == value


def test_engine_name():
    assert parse(ENGINE, " rapidocr ") == "rapidocr"
    with pytest.raises(ConfigValueError, match="nome de motor de OCR"):
        parse(ENGINE, "rapid ocr!")


def test_from_file_checks_toml_types():
    assert from_file(DPI, 400) == 400
    assert from_file(ENABLED, True) is True
    assert from_file(SIZE, "500MB") == 500 * MB
    assert from_file(ROTATE, "cw") == "cw"
    for key, raw in [(DPI, "alto"), (DPI, True), (DPI, 5000), (ENABLED, "sim"), (SIZE, 500),
                     (ROTATE, 1), (ENGINE, "rapid ocr!"), (ENGINE, 3)]:
        with pytest.raises(ConfigValueError):
            from_file(key, raw)


def test_accepted_texts():
    assert accepted(DPI) == "inteiro de 72 a 600"
    assert accepted(SIZE).startswith("tamanho em MB ou GB, de 100 MB a 100 GB")
