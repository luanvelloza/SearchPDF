"""The six initial keys (specs/009-config data-model "Chaves iniciais")."""

import importlib
import re
from dataclasses import fields

from spdf import shared
from spdf.config.keys import all_keys, find_key
from spdf.config.values import parse, to_file
from spdf.extraction.ocr import cache
from spdf.shared import CACHE_LIMIT_BYTES, DEFAULT_ENGINE, ROTATE_CHOICES, ExtractOptions


def test_names_are_unique_and_sectioned():
    names = [k.name for k in all_keys()]
    assert names == ["ocr.enabled", "ocr.engine", "ocr.dpi", "ocr.rotate", "ocr.min_chars",
                     "ocr.cache_max", "ocr.keep_text", "fuzzy.enabled", "fuzzy.threshold", "run.workers"]
    assert len(set(names)) == len(names)
    assert all(re.fullmatch(r"[a-z]+\.[a-z_]+", n) for n in names)
    assert find_key("ocr.engin") is None


def test_defaults_pass_their_own_validation():
    for key in all_keys():
        assert parse(key, str(to_file(key, key.default))) == key.default


def test_defaults_match_existing_constants():
    defaults = {f.name: f.default for f in fields(ExtractOptions)}
    assert find_key("ocr.enabled").default is defaults["ocr"] is False
    assert find_key("ocr.engine").default == DEFAULT_ENGINE
    assert find_key("ocr.dpi").default == defaults["ocr_dpi"]
    assert find_key("ocr.rotate").default == defaults["ocr_rotate"]
    assert find_key("ocr.rotate").choices == ROTATE_CHOICES
    assert find_key("ocr.min_chars").default == defaults["ocr_min_chars"]
    assert find_key("ocr.cache_max").default == CACHE_LIMIT_BYTES
    assert find_key("fuzzy.enabled").default is defaults["fuzzy"] is False
    assert find_key("fuzzy.threshold").default == defaults["fuzzy_threshold"] == 85


def test_old_constant_names_still_exist():
    assert cache.LIMIT_BYTES is shared.CACHE_LIMIT_BYTES
    cli_app = importlib.import_module("spdf.cli.app")  # spdf.cli.app is also the Typer object
    assert cli_app.ROTATE_CHOICES is shared.ROTATE_CHOICES
