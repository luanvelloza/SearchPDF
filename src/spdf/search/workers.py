"""How many worker processes a run uses when -w is not typed (013, research R10)."""

from __future__ import annotations

import os


def default_workers() -> int:
    """One per processor (T013 adds the run.workers key)."""
    return os.cpu_count() or 1
