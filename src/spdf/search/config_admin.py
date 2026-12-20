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
    ConfigFile,
    ConfigKey,
    ConfigValueError,
    ConfigWarning,
    ValueKind,
    ValueSource,
    all_keys,
    backup_unreadable,
    delete,
    delete_backups,
    display,
    find_key,
    load_config,
    parse,
    resolve,
    save,
)
from spdf.config.values import Value
from spdf.search.ocr_admin import engine_problem, installed_engine_names, ocr_cache_usage
from spdf.shared import format_bytes


class ConfigUsageError(ValueError):
    """Unknown key, invalid value, engine not installed, invalid option combination (exit 2).

    ``field`` and ``code`` say which choice is wrong, for the window (013, research R6); the
    command line shows only the message.
    """

    def __init__(self, message: str, *, field: str | None = None,
                 code: str | None = None) -> None:
        super().__init__(message)
        self.field = field
        self.code = code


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
    # 003 (fuzzy search)
    fuzzy: bool = False
    no_fuzzy: bool = False
    fuzzy_threshold: int | None = None
    exact: bool = False
    regex: bool = False
    # 010 (extract --from-csv): --ocr-engine names the engine of the list's OCR pages
    from_list: bool = False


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
    keep_text: str = "ask"  # ocr.keep_text: the interfaces ask; the options get a bool (014)
    # 003 (fuzzy search)
    fuzzy: bool = False
    fuzzy_source: str | None = None
    fuzzy_threshold: int = 85
    fuzzy_skipped: str | None = None


def _key_or_usage_error(name: str) -> ConfigKey:
    """FR-010: unknown key -> usage error with the closest key and the list of keys."""
    key = find_key(name)
    if key is not None:
        return key
    names = [k.name for k in all_keys()]
    close = difflib.get_close_matches(name, names, n=1)
    hint = f" Você quis dizer {close[0]}?" if close else ""
    raise ConfigUsageError(f"Chave desconhecida: {name}.{hint} Chaves: {', '.join(names)}.")


def _view(key: ConfigKey, config_file: ConfigFile) -> SettingView:
    effective = resolve(key, None, config_file)
    return SettingView(key, effective.value, display(key, effective.value), effective.source)


def get_setting(name: str) -> SettingView:
    """The value in effect for `spdf config get` (file -> default)."""
    key = _key_or_usage_error(name)
    return _view(key, load_config())


def _writable_config() -> tuple[ConfigFile, Path]:
    """Read the file before changing it; refuse when it has no folder or cannot be read."""
    config_file = load_config()
    if config_file.path is None:
        raise ConfigFileError(
            "Não há pasta para a configuração (APPDATA ausente); nada foi gravado.")
    if not config_file.readable:
        raise ConfigFileError(
            f"A configuração em {config_file.path} não pôde ser lida "
            f"({config_file.unreadable_reason}); nada foi alterado. Corrija o arquivo ou use: "
            "spdf config reset --all"
        )
    return config_file, config_file.path


def _save(values: dict[str, Value], path: Path) -> None:
    try:
        save(values)
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise ConfigFileError(f"Não foi possível gravar {path}: {reason}. Nada foi alterado.") from exc


def _check_engine(value: str) -> list[str]:
    """`set ocr.engine`: the engine must be installed; not ready is only a warning (R7)."""
    names = installed_engine_names()
    if value not in names:
        raise ConfigUsageError(
            f"Motor de OCR desconhecido: {value}. Disponíveis: {', '.join(names) or 'nenhum'}.")
    problem = engine_problem(value)
    return [problem] if problem else []


def update_setting(name: str, raw: str) -> UpdateOutcome:
    """`spdf config set`: validate, check against the system, write atomically."""
    key = _key_or_usage_error(name)
    try:
        value = parse(key, raw)
    except ConfigValueError as exc:
        raise ConfigUsageError(str(exc)) from exc
    config_file, path = _writable_config()
    back_to_default = value == key.default
    warnings = [w.message for w in config_file.warnings]
    if key.kind is ValueKind.ENGINE_NAME and not back_to_default:
        warnings += _check_engine(str(value))
    warnings += _extra_warnings(key, value)
    values = dict(config_file.values)
    if back_to_default:
        values.pop(key.name, None)
    else:
        values[key.name] = value
    _save(values, path)
    return UpdateOutcome(key, value, display(key, value), back_to_default, path, tuple(warnings))


def list_settings() -> SettingsListing:
    """`spdf config`: every key with its value, origin and description."""
    config_file = load_config()
    return SettingsListing(
        settings=tuple(_view(key, config_file) for key in all_keys()),
        path=config_file.path,
        file_exists=config_file.exists,
        warnings=config_file.warnings,
        backups=config_file.backups,
    )


def reset_setting(name: str) -> UpdateOutcome:
    """`spdf config reset <chave>`: back to the program default."""
    key = _key_or_usage_error(name)
    config_file, path = _writable_config()
    values = dict(config_file.values)
    values.pop(key.name, None)
    _save(values, path)
    return UpdateOutcome(key, key.default, display(key, key.default), True, path,
                         tuple(w.message for w in config_file.warnings))


def reset_all() -> UpdateOutcome:
    """`spdf config reset --all`: delete the file and the .bak copies (constitution II).

    An unreadable file is kept as a new .bak copy instead (FR-015); the next reset --all
    deletes the copies.
    """
    config_file = load_config()
    if config_file.path is None:
        raise ConfigFileError(
            "Não há pasta para a configuração (APPDATA ausente); nada foi gravado.")
    path = config_file.path
    try:
        if config_file.exists and not config_file.readable:
            return UpdateOutcome(None, None, "", True, path, backup=backup_unreadable())
        delete()
        removed = delete_backups()
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise ConfigFileError(f"Não foi possível apagar {path}: {reason}.") from exc
    return UpdateOutcome(None, None, "", True, path, removed_backups=removed)


def _extra_warnings(key: ConfigKey, value: Value) -> list[str]:
    """Warnings that depend on the rest of the program: a cache cap below the current usage."""
    if key.name == "ocr.cache_max":
        usage = ocr_cache_usage()
        if usage > int(value):
            return [f"O texto guardado ocupa {format_bytes(usage)}; o excesso será descartado na "
                    "próxima busca com OCR (ou agora: spdf ocr clear)."]
    return []


# -- extract ------------------------------------------------------------------------------
def _given_ocr_options(request: ExtractRequest) -> list[str]:
    """OCR options typed in this run, in the order of the 0.3.0 checks."""
    given = {
        "--ocr-engine": request.engine is not None,
        "--ocr-force": request.ocr_force,
        "--ocr-min-chars": request.min_chars is not None,
        "--ocr-dpi": request.dpi is not None,
        "--no-cache": request.no_cache,
        "--ocr-rotate": request.rotate is not None,
    }
    return [option for option, present in given.items() if present]


def _ocr_on(request: ExtractRequest, enabled: bool) -> tuple[bool, str | None]:
    """Research R4 table: is OCR on in this run, and who turned it on?

    Stored keys never count as options typed without OCR (FR-022, FR-022c).
    """
    if request.ocr and request.no_ocr:
        raise ConfigUsageError("--ocr e --no-ocr não podem ser usados juntos.")
    given = _given_ocr_options(request)
    if request.no_ocr:
        if given:
            raise ConfigUsageError(f"{given[0]} não pode ser usado com --no-ocr.")
        return False, None
    if request.ocr:
        return True, "cli"
    if enabled:
        return True, "config"
    if request.from_list:  # --ocr-engine: the engine of the pages read by OCR in the list (010)
        given = [option for option in given if option != "--ocr-engine"]
    if given:  # same text as 0.3.0 (FR-003)
        raise ConfigUsageError(f"{given[0]} só pode ser usado junto com --ocr.")
    return False, None


def _check_cli_ranges(request: ExtractRequest) -> None:
    """Ranges of the typed OCR options, with the 0.3.0 messages."""
    rotate = find_key("ocr.rotate")
    if request.rotate is not None and request.rotate not in rotate.choices:
        raise ConfigUsageError(f"--ocr-rotate aceita: {', '.join(rotate.choices)}.",
                               field="ocr_rotate", code="value_range")
    if request.min_chars is not None and request.min_chars < 0:
        raise ConfigUsageError("--ocr-min-chars fora da faixa permitida (0 ou mais).",
                               field="ocr_min_chars", code="value_range")
    if request.dpi is not None and not 72 <= request.dpi <= 600:
        raise ConfigUsageError("--ocr-dpi fora da faixa permitida (72 a 600).",
                               field="ocr_dpi", code="value_range")


def _fuzzy_on(request: ExtractRequest, enabled: bool) -> tuple[bool, str | None, str | None]:
    """Research R8 (003) table: is the fuzzy search on in this run, who turned it on, and
    which typed option turned off the one from config.toml. Stored keys never count as
    options typed without the fuzzy search."""
    if request.fuzzy and request.no_fuzzy:
        raise ConfigUsageError("--fuzzy e --no-fuzzy não podem ser usados juntos.")
    mode = "exact" if request.exact else "regex" if request.regex else None
    if request.fuzzy:
        if mode:
            raise ConfigUsageError(f"--fuzzy e --{mode} não podem ser usados juntos.")
        return True, "cli", None
    if request.no_fuzzy:
        if request.fuzzy_threshold is not None:
            raise ConfigUsageError("--fuzzy-threshold não pode ser usado com --no-fuzzy.")
        return False, None, None
    if enabled and mode:  # the typed option wins; the summary explains (FR-017)
        if request.fuzzy_threshold is not None:
            raise ConfigUsageError("--fuzzy-threshold só pode ser usado junto com --fuzzy.")
        return False, None, mode
    if enabled:
        return True, "config", None
    if request.fuzzy_threshold is not None:
        raise ConfigUsageError("--fuzzy-threshold só pode ser usado junto com --fuzzy.")
    return False, None, None


def effective_extract_settings(request: ExtractRequest) -> ExtractSettings:
    """Values in effect for one extract run: command line > config.toml > default (FR-002).

    Raises ConfigUsageError for invalid combinations or out-of-range options (exit 2).
    """
    config_file = load_config()

    def value(name: str, cli_value: Value | None = None):
        return resolve(find_key(name), cli_value, config_file)

    ocr, ocr_source = _ocr_on(request, bool(value("ocr.enabled").value))
    _check_cli_ranges(request)
    engine = value("ocr.engine", request.engine)
    fuzzy, fuzzy_source, fuzzy_skipped = _fuzzy_on(request, bool(value("fuzzy.enabled").value))
    if request.fuzzy_threshold is not None and not 0 <= request.fuzzy_threshold <= 100:
        raise ConfigUsageError("--fuzzy-threshold fora da faixa permitida (0 a 100).",
                               field="fuzzy_threshold", code="threshold_range")
    return ExtractSettings(
        ocr=ocr,
        ocr_source=ocr_source,
        engine=str(engine.value),
        engine_source=engine.source,
        dpi=int(value("ocr.dpi", request.dpi).value),
        rotate=str(value("ocr.rotate", request.rotate).value),
        min_chars=int(value("ocr.min_chars", request.min_chars).value),
        cache_limit=int(value("ocr.cache_max").value),
        keep_text=str(value("ocr.keep_text").value),
        warnings=config_file.warnings,
        fuzzy=fuzzy,
        fuzzy_source=fuzzy_source,
        fuzzy_threshold=int(value("fuzzy.threshold", request.fuzzy_threshold).value),
        fuzzy_skipped=fuzzy_skipped,
    )


__all__ = [
    "ConfigFileError",
    "ConfigUsageError",
    "ExtractRequest",
    "ExtractSettings",
    "SettingView",
    "SettingsListing",
    "UpdateOutcome",
    "effective_extract_settings",
    "get_setting",
    "list_settings",
    "reset_all",
    "reset_setting",
    "update_setting",
]
