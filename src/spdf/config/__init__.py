"""Permanent configuration: keys, values and the config.toml file (specs/009-config).

Imports only spdf.shared and the standard library (docs/ARQUITETURA.md section 4). The rules
that combine it with the rest of the program live in spdf.search.config_admin.
"""

from spdf.config.keys import KEYS, ConfigKey, all_keys, find_key
from spdf.config.resolve import EffectiveValue, ValueSource, resolve
from spdf.config.store import (
    ConfigFile,
    ConfigWarning,
    WarningKind,
    backup_unreadable,
    config_path,
    delete,
    delete_backups,
    load_config,
    save,
)
from spdf.config.values import ConfigValueError, ValueKind, accepted, display, parse

__all__ = [
    "KEYS",
    "ConfigFile",
    "ConfigKey",
    "ConfigValueError",
    "ConfigWarning",
    "EffectiveValue",
    "ValueKind",
    "ValueSource",
    "WarningKind",
    "accepted",
    "all_keys",
    "backup_unreadable",
    "config_path",
    "delete",
    "delete_backups",
    "display",
    "find_key",
    "load_config",
    "parse",
    "resolve",
    "save",
]
