"""Minimal TOML writer (specs/009-config research R2): round trip with tomllib."""

import tomllib

from spdf.config.toml_writer import dumps


def test_round_trip_simple_values():
    sections = {"ocr": {"enabled": True, "engine": "rapidocr", "dpi": 400, "cache_max": "1.5GB"}}
    text = dumps(sections)
    assert tomllib.loads(text) == sections


def test_escapes_quotes_backslashes_and_control_characters():
    tricky = 'C:\\pasta "com" aspas\ttab\nnova linha\x01'
    text = dumps({"demo": {"value": tricky}})
    assert tomllib.loads(text) == {"demo": {"value": tricky}}


def test_header_and_stable_order():
    text = dumps({"b": {"z": 1, "a": 2}, "a": {"k": False}}, header="Gerado pelo spdf.")
    lines = text.splitlines()
    assert lines[0] == "# Gerado pelo spdf."
    assert lines.index("[b]") < lines.index("[a]")  # sections in the given order
    assert lines.index("z = 1") < lines.index("a = 2")  # keys in the given order
    assert tomllib.loads(text) == {"b": {"z": 1, "a": 2}, "a": {"k": False}}


def test_empty_sections_are_skipped():
    assert tomllib.loads(dumps({"ocr": {}})) == {}
