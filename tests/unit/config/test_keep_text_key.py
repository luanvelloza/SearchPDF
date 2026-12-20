"""The ocr.keep_text key: keep the text read by the OCR, or not (014, data-model.md, FR-014)."""

import pytest

from spdf.config import ValueKind, find_key, parse
from spdf.config.values import ConfigValueError


def test_the_key():
    key = find_key("ocr.keep_text")
    assert key is not None
    assert (key.kind, key.default, key.choices) == (ValueKind.CHOICE, "ask", ("ask", "yes", "no"))
    assert key.description == "Guardar o texto lido pelo OCR: ask (perguntar), yes ou no"
    assert key.cli_option is None  # chosen once, never in one run


@pytest.mark.parametrize("raw", ["ask", "yes", "no", "YES"])
def test_accepted(raw):
    assert parse(find_key("ocr.keep_text"), raw) == raw.lower()


@pytest.mark.parametrize("raw", ["sim", "talvez", "", "true"])
def test_refused(raw):
    with pytest.raises(ConfigValueError):
        parse(find_key("ocr.keep_text"), raw)
