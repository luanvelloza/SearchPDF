"""A new key needs only its declaration in KEYS (FR-023, SC-005).

The fictitious key `demo.level` is added by monkeypatch; nothing else is changed.
"""

import pytest

from spdf.config import keys, load_config, resolve
from spdf.config.keys import ConfigKey
from spdf.config.resolve import ValueSource
from spdf.config.values import ValueKind
from spdf.search.config_admin import (
    ConfigUsageError,
    get_setting,
    list_settings,
    reset_setting,
    update_setting,
)

DEMO = ConfigKey("demo.level", ValueKind.INT_RANGE, 5, "Nível de demonstração (1 a 9)",
                 "--demo-level", minimum=1, maximum=9)


@pytest.fixture
def demo_key(monkeypatch):
    monkeypatch.setattr(keys, "KEYS", (*keys.KEYS, DEMO))


def test_listed_set_get_reset(demo_key, isolated_config):
    view = next(v for v in list_settings().settings if v.key.name == "demo.level")
    assert (view.display, view.source) == ("5", ValueSource.DEFAULT)
    update_setting("demo.level", "7")
    assert "[demo]\nlevel = 7" in (isolated_config / "config.toml").read_text(encoding="utf-8")
    assert get_setting("demo.level").display == "7"
    with pytest.raises(ConfigUsageError, match="inteiro de 1 a 9"):
        update_setting("demo.level", "10")
    assert reset_setting("demo.level").back_to_default
    assert get_setting("demo.level").source is ValueSource.DEFAULT


def test_precedence_and_file_reading(demo_key, write_config):
    write_config("[demo]\nlevel = 3\n")
    config_file = load_config()
    assert config_file.warnings == ()  # the section is known: no "unknown key" warning
    assert resolve(DEMO, None, config_file).value == 3
    assert resolve(DEMO, 8, config_file).source is ValueSource.CLI


def test_without_the_declaration_the_key_is_unknown(write_config):
    write_config("[demo]\nlevel = 3\n")
    assert [w.kind.value for w in load_config().warnings] == ["unknown_key"]
