"""How many worker processes a run uses when -w is not typed (013, research R10)."""

from __future__ import annotations

import os

from spdf.config import load_config


def default_workers() -> int:
    """The run.workers key: a number, or "auto" (the default) = one per processor.

    An invalid value in config.toml is dropped by load_config (with its warning), so it falls
    back to one per processor here.
    """
    value = load_config().values.get("run.workers", "auto")
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    return os.cpu_count() or 1
