"""OCR administration used by the CLI: validation before a run, status and cache cleanup.

The CLI only talks to `search`; this module composes the extraction OCR microkernel.
"""

from __future__ import annotations

from spdf.extraction import (
    OcrCache,
    default_cache_dir,
    engine_statuses,
    installed_engine_names,
    load_engine,
)
from spdf.shared import (
    CACHE_LIMIT_BYTES,
    DEFAULT_ENGINE,
    CacheStats,
    ClearResult,
    EngineStatus,
    ExtractOptions,
)

# Hints added to a refusal when the choice came from config.toml (contracts/cli-ocr-config.md).
ENGINE_FROM_CONFIG_HINT = (
    "O motor foi escolhido na configuração (ocr.engine). Para mudar: "
    "spdf config set ocr.engine <nome>, ou use --ocr-engine nesta busca."
)
OCR_FROM_CONFIG_HINT = (
    "O OCR foi ligado pela configuração (ocr.enabled). Para buscar sem OCR: --no-ocr, "
    "ou spdf config reset ocr.enabled."
)


def engine_name(options: ExtractOptions) -> str:
    """ExtractOptions.ocr_engine, or the default engine."""
    return options.ocr_engine or DEFAULT_ENGINE


def _with_config_hints(message: str, options: ExtractOptions) -> str:
    lines = [message]
    if options.ocr_engine_source == "config":
        lines.append(ENGINE_FROM_CONFIG_HINT)
    if options.ocr_source == "config":
        lines.append(OCR_FROM_CONFIG_HINT)
    return "\n".join(lines)


def validate_ocr(options: ExtractOptions) -> int:
    """Check the chosen engine before starting; return the effective number of workers.

    Raises ValueError with a user-facing message. Never falls back to another engine.
    """
    name = engine_name(options)
    try:
        engine = load_engine(name)
    except ValueError as exc:
        raise ValueError(_with_config_hints(str(exc), options)) from exc
    ready, reason = engine.check()
    if not ready:
        raise ValueError(_with_config_hints(f"O motor de OCR '{name}' {reason}", options))
    limit = getattr(engine, "max_workers", None)
    return min(options.workers, limit) if limit else options.workers


def engine_list(default_engine: str = DEFAULT_ENGINE) -> list[EngineStatus]:
    """The installed engines and whether each is ready, without opening the cache (013)."""
    return engine_statuses(default_engine)


def engine_problem(name: str) -> str | None:
    """Why an installed engine cannot be used now (None if it is ready)."""
    try:
        engine = load_engine(name)
        ready, reason = engine.check()
    except Exception as exc:  # noqa: BLE001 - a broken plugin is reported, never fatal
        return str(exc)
    return None if ready else f"O motor de OCR '{name}' {reason}"


def ocr_status(default_engine: str = DEFAULT_ENGINE,
               limit: int = CACHE_LIMIT_BYTES) -> tuple[list[EngineStatus], CacheStats]:
    """Engines (the one in effect first) and cache usage, for `spdf ocr` (per engine too)."""
    cache = OcrCache(default_cache_dir())
    try:
        stats = cache.stats(limit)
    finally:
        cache.close()
    return engine_statuses(default_engine), stats


def ocr_cache_usage() -> int:
    """Disk space currently used by the OCR text cache."""
    return OcrCache(default_cache_dir()).file_size()


def kept_pages() -> int:
    """Pages of OCR text kept now (0 without a cache file: nothing is created to count)."""
    cache = OcrCache(default_cache_dir())
    try:
        return cache.stats().pages
    finally:
        cache.close()


class CacheInUseError(RuntimeError):
    """The text could not be deleted now (another program holds the cache file)."""


def clearable_engine_names() -> list[str]:
    """Names accepted by `spdf ocr clear --ocr-engine`: the installed engines (ready or not)
    and those with text kept (011 research R10), by name."""
    cache = OcrCache(default_cache_dir())
    try:
        kept = {usage.engine for usage in cache.stats().engines}
    finally:
        cache.close()
    return sorted(set(installed_engine_names()) | kept)


def clear_ocr_cache(engine: str | None = None) -> ClearResult:
    """Delete the OCR text kept in the cache, all of it or one engine's (`spdf ocr clear`).

    Raises ValueError for an engine that is neither installed nor in the cache, and
    CacheInUseError when not even the rows can be deleted now.
    """
    if engine is not None:
        names = clearable_engine_names()
        if engine not in names:
            raise ValueError(f"Motor de OCR desconhecido: {engine}. Motores com texto guardado "
                             f"ou instalados: {', '.join(names)}.")
    cache = OcrCache(default_cache_dir())
    try:
        return cache.clear() if engine is None else cache.clear_engine(engine)
    except Exception as exc:  # noqa: BLE001 - locked file, no permission...
        raise CacheInUseError(str(exc)) from exc
    finally:
        cache.close()


__all__ = [
    "CacheInUseError",
    "clear_ocr_cache",
    "clearable_engine_names",
    "engine_name",
    "engine_problem",
    "installed_engine_names",
    "kept_pages",
    "ocr_cache_usage",
    "ocr_status",
    "validate_ocr",
]
