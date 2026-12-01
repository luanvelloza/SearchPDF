"""The config.toml file: location, tolerant reading, atomic writing and backups.

specs/009-config research R1-R3 and contracts/config-file.md. Never raises while reading:
problems become ConfigWarnings and the program keeps its defaults (FR-013, FR-014).
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from spdf.config.keys import ConfigKey, all_keys, find_key, sections
from spdf.config.toml_writer import dumps
from spdf.config.values import ConfigValueError, Value, accepted, display, from_file, to_file

CONFIG_NAME = "config.toml"
HEADER = 'Gerado pelo spdf. Use "spdf config" para ver e alterar.'
RAW_MAX = 40
_BACKUP = re.compile(r"config\.toml(?:\.(\d+))?\.bak")


class WarningKind(Enum):
    UNREADABLE = "unreadable"
    UNKNOWN_KEY = "unknown_key"
    INVALID_VALUE = "invalid_value"
    NO_LOCATION = "no_location"


@dataclass(frozen=True, slots=True)
class ConfigWarning:
    """A problem found while reading the file (data-model ConfigWarning)."""

    kind: WarningKind
    key: str | None
    raw: str | None
    message: str


@dataclass(frozen=True, slots=True)
class ConfigFile:
    """The result of reading config.toml once (data-model ConfigFile)."""

    path: Path | None
    exists: bool = False
    readable: bool = True
    values: dict[str, Value] = field(default_factory=dict)
    warnings: tuple[ConfigWarning, ...] = ()
    backups: tuple[Path, ...] = ()

    @property
    def unreadable_reason(self) -> str | None:
        return next((w.raw for w in self.warnings if w.kind is WarningKind.UNREADABLE), None)


# -- location ---------------------------------------------------------------------------
def config_dir() -> Path | None:
    """SPDF_CONFIG_DIR (tests), %APPDATA%\\spdf, ~\\AppData\\Roaming\\spdf; None if none exists."""
    override = os.environ.get("SPDF_CONFIG_DIR")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "spdf"
    try:
        return Path.home() / "AppData" / "Roaming" / "spdf"
    except RuntimeError:
        return None


def config_path() -> Path | None:
    directory = config_dir()
    return None if directory is None else directory / CONFIG_NAME


def _list_backups(directory: Path) -> tuple[Path, ...]:
    try:
        names = os.listdir(directory)
    except OSError:
        return ()
    found = []
    for name in names:
        match = _BACKUP.fullmatch(name)
        if match:
            found.append((int(match.group(1) or 1), directory / name))
    return tuple(path for _, path in sorted(found))


# -- reading ----------------------------------------------------------------------------
def _short(raw: object) -> str:
    return str(raw)[:RAW_MAX]


def _unknown(name: str, is_section: bool) -> ConfigWarning:
    what = f"seção desconhecida [{name}]" if is_section else f"chave desconhecida '{name}'"
    return ConfigWarning(WarningKind.UNKNOWN_KEY, name, None, f"Configuração: {what} ignorada.")


def _invalid(key: ConfigKey, raw: object) -> ConfigWarning:
    text = _short(raw)
    return ConfigWarning(
        WarningKind.INVALID_VALUE, key.name, text,
        f"Configuração: valor inválido para {key.name} ({text}): aceito {accepted(key)}. "
        f"Usando {display(key, key.default)}.",
    )


def _parse_document(data: dict) -> tuple[dict[str, Value], list[ConfigWarning]]:
    values: dict[str, Value] = {}
    warnings: list[ConfigWarning] = []
    known_sections = sections()
    for section, content in data.items():
        if section not in known_sections:
            warnings.append(_unknown(section, isinstance(content, dict)))
            continue
        if not isinstance(content, dict):
            warnings.append(ConfigWarning(
                WarningKind.INVALID_VALUE, section, _short(content),
                f"Configuração: '{section}' deveria ser uma seção [{section}].",
            ))
            continue
        for short_name, raw in content.items():
            name = f"{section}.{short_name}"
            key = find_key(name)
            if key is None:
                warnings.append(_unknown(name, False))
                continue
            try:
                values[name] = from_file(key, raw)
            except ConfigValueError:
                warnings.append(_invalid(key, raw))
    return values, warnings


def load_config() -> ConfigFile:
    """Read config.toml. Missing or empty file = nothing changed, without warnings."""
    path = config_path()
    if path is None:
        return ConfigFile(None, warnings=(ConfigWarning(
            WarningKind.NO_LOCATION, None, None,
            "Configuração indisponível: não há pasta para a configuração (APPDATA ausente). "
            "Usando os padrões.",
        ),))
    backups = _list_backups(path.parent)
    if not os.path.lexists(path):
        return ConfigFile(path, backups=backups)
    try:
        with open(path, "rb") as fh:
            data = tomllib.loads(fh.read().decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, OSError) as exc:
        if isinstance(exc, UnicodeDecodeError):
            reason = "o arquivo não está em UTF-8"
        elif isinstance(exc, OSError):
            reason = exc.strerror or str(exc)
        else:
            reason = str(exc)
        return ConfigFile(path, exists=True, readable=False, backups=backups, warnings=(
            ConfigWarning(WarningKind.UNREADABLE, None, reason,
                          f"Configuração ignorada: {path} não pôde ser lida ({reason})."),
        ))
    values, warnings = _parse_document(data)
    return ConfigFile(path, exists=True, readable=True, values=values,
                      warnings=tuple(warnings), backups=backups)


# -- writing ----------------------------------------------------------------------------
def _require_path() -> Path:
    path = config_path()
    if path is None:
        raise OSError("não há pasta para a configuração (APPDATA ausente)")
    return path


def save(values: dict[str, Value]) -> Path:
    """Write the non-default values atomically; delete the file when none is left (FR-004/005).

    Raises OSError (the previous file is left intact).
    """
    path = _require_path()
    tables: dict[str, dict[str, Value]] = {}
    for key in all_keys():
        if key.name in values and values[key.name] != key.default:
            tables.setdefault(key.section, {})[key.short_name] = to_file(key, values[key.name])
    if not tables:
        delete()
        return path
    os.makedirs(path.parent, exist_ok=True)
    tmp = path.with_name(f"{CONFIG_NAME}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(dumps(tables, header=HEADER))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return path


def delete() -> bool:
    """Delete config.toml; True if it existed."""
    path = _require_path()
    if not os.path.lexists(path):
        return False
    os.remove(path)
    return True


def backup_unreadable() -> Path:
    """Move config.toml to config.toml.bak, config.toml.2.bak, ... (never overwrites)."""
    path = _require_path()
    n = 1
    while True:
        target = path.with_name(f"{CONFIG_NAME}.bak" if n == 1 else f"{CONFIG_NAME}.{n}.bak")
        if not os.path.lexists(target):
            os.rename(path, target)  # rename fails instead of overwriting
            return target
        n += 1


def delete_backups() -> int:
    """Delete every config.toml[.N].bak; return how many there were (constitution II)."""
    path = _require_path()
    backups = _list_backups(path.parent)
    for backup in backups:
        os.remove(backup)
    return len(backups)
