"""Configuration rules for any interface (specs/009-config research R12).

The CLI today, and a desktop window later, call these functions. They never print or exit:
they return results and warnings, or raise ConfigUsageError (the CLI exits with 2) or
ConfigFileError (the CLI exits with 1) with a ready-to-show message.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

from spdf.config import (
    ConfigKey,
    ConfigWarning,
    ValueSource,
    all_keys,
    find_key,
)
from spdf.config.values import Value


class ConfigUsageError(ValueError):
    """Unknown key, invalid value, engine not installed, invalid option combination (exit 2)."""


class ConfigFileError(ValueError):
    """The configuration file cannot be read or written (exit 1)."""


@dataclass(frozen=True, slots=True)
class SettingView:
    """One line of `spdf config`."""

    key: ConfigKey
    value: Value
    display: str
    source: ValueSource


@dataclass(frozen=True, slots=True)
class SettingsListing:
    """Result of list_settings()."""

    settings: tuple[SettingView, ...]
    path: Path | None
    file_exists: bool
    warnings: tuple[ConfigWarning, ...]
    backups: tuple[Path, ...]


@dataclass(frozen=True, slots=True)
class UpdateOutcome:
    """Result of update_setting, reset_setting and reset_all (key is None for reset_all)."""

    key: ConfigKey | None
    value: Value | None
    display: str
    back_to_default: bool
    path: Path
    warnings: tuple[str, ...] = ()
    backup: Path | None = None
    removed_backups: int = 0


@dataclass(frozen=True, slots=True)
class ExtractRequest:
    """What the user asked for in this run (None = option not given)."""

    ocr: bool = False
    no_ocr: bool = False
    engine: str | None = None
    dpi: int | None = None
    rotate: str | None = None
    min_chars: int | None = None
    ocr_force: bool = False
    no_cache: bool = False


@dataclass(frozen=True, slots=True)
class ExtractSettings:
    """Values in effect for one extract run, with their origin."""

    ocr: bool
    ocr_source: str | None
    engine: str
    engine_source: ValueSource
    dpi: int
    rotate: str
    min_chars: int
    cache_limit: int
    warnings: tuple[ConfigWarning, ...]


def _key_or_usage_error(name: str) -> ConfigKey:
    """FR-010: unknown key -> usage error with the closest key and the list of keys."""
    key = find_key(name)
    if key is not None:
        return key
    names = [k.name for k in all_keys()]
    close = difflib.get_close_matches(name, names, n=1)
    hint = f" Você quis dizer {close[0]}?" if close else ""
    raise ConfigUsageError(f"Chave desconhecida: {name}.{hint} Chaves: {', '.join(names)}.")


__all__ = [
    "ConfigFileError",
    "ConfigUsageError",
    "ExtractRequest",
    "ExtractSettings",
    "SettingView",
    "SettingsListing",
    "UpdateOutcome",
]
