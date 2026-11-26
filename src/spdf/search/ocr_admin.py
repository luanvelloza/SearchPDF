"""OCR administration used by the CLI: validation before a run, status and cache cleanup.

The CLI only talks to `search`; this module composes the extraction OCR microkernel.
"""

from __future__ import annotations

from spdf.extraction import OcrCache, default_cache_dir, engine_statuses, load_engine
from spdf.shared import DEFAULT_ENGINE, CacheStats, EngineStatus, ExtractOptions


def engine_name(options: ExtractOptions) -> str:
    """ExtractOptions.ocr_engine, or the default engine."""
    return options.ocr_engine or DEFAULT_ENGINE


def validate_ocr(options: ExtractOptions) -> int:
    """Check the chosen engine before starting; return the effective number of workers.

    Raises ValueError with a user-facing message. Never falls back to another engine.
    """
    name = engine_name(options)
    engine = load_engine(name)
    ready, reason = engine.check()
    if not ready:
        raise ValueError(f"O motor de OCR '{name}' {reason}")
    limit = getattr(engine, "max_workers", None)
    return min(options.workers, limit) if limit else options.workers


def ocr_status() -> tuple[list[EngineStatus], CacheStats]:
    """Engines (default first) and cache usage, for `spdf check-ocr`."""
    cache = OcrCache(default_cache_dir())
    try:
        stats = cache.stats()
    finally:
        cache.close()
    return engine_statuses(), stats


def clear_ocr_cache() -> int:
    """Delete all OCR text kept in the cache; return the bytes freed (`spdf clear-cache`)."""
    return OcrCache(default_cache_dir()).clear()
