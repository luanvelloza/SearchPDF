"""Value kinds of configuration keys: parsing, validation and display (research R6).

Functions receive a ConfigKey (spdf.config.keys); they only use its kind, name, choices,
minimum and maximum, so this module does not import keys.py.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import TYPE_CHECKING

from spdf.shared import format_bytes

if TYPE_CHECKING:
    from spdf.config.keys import ConfigKey

Value = str | int | bool

MB = 1024 ** 2
GB = 1024 ** 3

_TRUE = {"sim", "s", "true", "on", "1", "yes", "y"}
_FALSE = {"não", "nao", "n", "false", "off", "0", "no"}
_INT = re.compile(r"[+-]?\d+")
_SIZE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mb|gb)", re.IGNORECASE)
_ENGINE = re.compile(r"[a-z0-9_-]+")


class ValueKind(Enum):
    CHOICE = "choice"
    INT_RANGE = "int_range"
    BOOL = "bool"
    SIZE = "size"
    ENGINE_NAME = "engine_name"
    WORKERS = "workers"  # "auto" or an integer >= minimum (013, run.workers)


class ConfigValueError(ValueError):
    """A value that a key does not accept; the message lists what is accepted."""


def _join_choices(choices: tuple[str, ...]) -> str:
    if len(choices) <= 1:
        return "".join(choices)
    return f"{', '.join(choices[:-1])} ou {choices[-1]}"


def accepted(key: ConfigKey) -> str:
    """What the key accepts, in Portuguese (used in every refusal message)."""
    kind = key.kind
    if kind is ValueKind.BOOL:
        return "sim ou não"
    if kind is ValueKind.CHOICE:
        return _join_choices(key.choices)
    if kind is ValueKind.INT_RANGE:
        if key.maximum is None:
            return f"inteiro, {key.minimum} ou mais"
        return f"inteiro de {key.minimum} a {key.maximum}"
    if kind is ValueKind.WORKERS:
        return f"auto ou inteiro, {key.minimum} ou mais"
    if kind is ValueKind.SIZE:
        return (f"tamanho em MB ou GB, de {_size_text(key.minimum)} a {_size_text(key.maximum)} "
                "(ex.: 500MB, 1.5GB)")
    return "nome de motor de OCR instalado (letras minúsculas, números, - e _)"


def _size_text(n: int | None) -> str:
    if n is None:
        return ""
    return f"{n // GB} GB" if n % GB == 0 else f"{n // MB} MB"


def _refuse(key: ConfigKey, raw: object) -> ConfigValueError:
    return ConfigValueError(f"Valor inválido para {key.name}: {raw}. Aceito: {accepted(key)}.")


def _check_range(key: ConfigKey, value: int, raw: object) -> int:
    if key.minimum is not None and value < key.minimum:
        raise _refuse(key, raw)
    if key.maximum is not None and value > key.maximum:
        raise _refuse(key, raw)
    return value


def _parse_size(key: ConfigKey, text: str) -> int:
    match = _SIZE.fullmatch(text.strip())
    if match is None:
        raise _refuse(key, text)
    number = float(match.group(1).replace(",", "."))
    unit = GB if match.group(2).lower() == "gb" else MB
    value = round(number * unit / MB) * MB  # whole megabytes, so the file round-trips exactly
    return _check_range(key, value, text)


def parse(key: ConfigKey, text: str) -> Value:
    """Convert what the user typed in `spdf config set`. Raises ConfigValueError."""
    raw = text.strip()
    kind = key.kind
    if kind is ValueKind.BOOL:
        word = raw.lower()
        if word in _TRUE:
            return True
        if word in _FALSE:
            return False
        raise _refuse(key, text)
    if kind is ValueKind.CHOICE:
        word = raw.lower()
        if word in key.choices:
            return word
        raise _refuse(key, text)
    if kind is ValueKind.INT_RANGE:
        if not _INT.fullmatch(raw):
            raise _refuse(key, text)
        return _check_range(key, int(raw), text)
    if kind is ValueKind.SIZE:
        return _parse_size(key, raw)
    if kind is ValueKind.WORKERS:
        if raw.lower() == "auto":
            return "auto"
        if not _INT.fullmatch(raw):
            raise _refuse(key, text)
        return _check_range(key, int(raw), text)
    if _ENGINE.fullmatch(raw):
        return raw
    raise _refuse(key, text)


def from_file(key: ConfigKey, raw: object) -> Value:
    """Validate a value read from config.toml (TOML type and range). Raises ConfigValueError."""
    kind = key.kind
    if kind is ValueKind.BOOL:
        if isinstance(raw, bool):
            return raw
        raise _refuse(key, raw)
    if kind in (ValueKind.INT_RANGE, ValueKind.WORKERS) and isinstance(raw, int) \
            and not isinstance(raw, bool):
        return _check_range(key, raw, raw)
    if kind is ValueKind.INT_RANGE:
        raise _refuse(key, raw)
    if not isinstance(raw, str):
        raise _refuse(key, raw)
    if kind is ValueKind.CHOICE and raw not in key.choices:
        raise _refuse(key, raw)
    return parse(key, raw)


def to_file(key: ConfigKey, value: Value) -> Value:
    """The value as written to config.toml."""
    if key.kind is ValueKind.SIZE:
        assert isinstance(value, int)
        if value >= GB and (value * 100) % GB == 0:
            return f"{value / GB:g}GB"
        return f"{value // MB}MB"
    return value


def display(key: ConfigKey, value: Value) -> str:
    """The value as shown by `spdf config` and `spdf config get`."""
    if key.kind is ValueKind.BOOL:
        return "sim" if value else "não"
    if key.kind is ValueKind.SIZE:
        assert isinstance(value, int)
        return format_bytes(value)
    return str(value)
