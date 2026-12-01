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
from spdf.shared import CACHE_LIMIT_BYTES, DEFAULT_ENGINE, CacheStats, EngineStatus, ExtractOptions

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
    if getattr(options, "ocr_source", None) == "config":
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
    """Engines (the one in effect first) and cache usage, for `spdf check-ocr`."""
    cache = OcrCache(default_cache_dir())
    try:
        stats = cache.stats(limit)
    finally:
        cache.close()
    return engine_statuses(default_engine), stats


def ocr_cache_usage() -> int:
    """Disk space currently used by the OCR text cache."""
    return OcrCache(default_cache_dir()).file_size()


def clear_ocr_cache() -> int:
    """Delete all OCR text kept in the cache; return the bytes freed (`spdf clear-cache`)."""
    return OcrCache(default_cache_dir()).clear()


__all__ = [
    "clear_ocr_cache",
    "engine_name",
    "engine_problem",
    "installed_engine_names",
    "ocr_cache_usage",
    "ocr_status",
    "validate_ocr",
]
