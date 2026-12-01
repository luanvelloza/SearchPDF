"""Precedence of one key: command line > config.toml > program default (FR-002)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from spdf.config.keys import ConfigKey
from spdf.config.store import ConfigFile
from spdf.config.values import Value


class ValueSource(Enum):
    CLI = "cli"
    CONFIG = "config"
    DEFAULT = "default"


@dataclass(frozen=True, slots=True)
class EffectiveValue:
    """The value of a key in one run, and where it came from (data-model EffectiveValue)."""

    key: ConfigKey
    value: Value
    source: ValueSource


def resolve(key: ConfigKey, cli_value: Value | None, config_file: ConfigFile) -> EffectiveValue:
    """``cli_value`` is None when the option was not given. Invalid file values are not in
    ``config_file.values``, so they fall back to the default."""
    if cli_value is not None:
        return EffectiveValue(key, cli_value, ValueSource.CLI)
    if key.name in config_file.values:
        return EffectiveValue(key, config_file.values[key.name], ValueSource.CONFIG)
    return EffectiveValue(key, key.default, ValueSource.DEFAULT)
