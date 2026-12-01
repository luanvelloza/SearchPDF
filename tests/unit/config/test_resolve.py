"""Precedence: command line > config.toml > program default (FR-002, SC-003)."""

import pytest

from spdf.config import find_key, load_config, resolve
from spdf.config.resolve import ValueSource


@pytest.mark.parametrize("cli,in_file,expected,source", [
    (None, None, 300, ValueSource.DEFAULT),
    (None, "400", 400, ValueSource.CONFIG),
    (500, None, 500, ValueSource.CLI),
    (500, "400", 500, ValueSource.CLI),
    (None, "5000", 300, ValueSource.DEFAULT),  # invalid value in the file -> default
    (500, "5000", 500, ValueSource.CLI),
    (300, "400", 300, ValueSource.CLI),        # explicit cli value equal to the default still wins
    (None, "300", 300, ValueSource.CONFIG),    # hand-written default value
])
def test_precedence(write_config, cli, in_file, expected, source):
    if in_file is not None:
        write_config(f"[ocr]\ndpi = {in_file}\n")
    effective = resolve(find_key("ocr.dpi"), cli, load_config())
    assert (effective.value, effective.source) == (expected, source)
    assert effective.key.name == "ocr.dpi"
