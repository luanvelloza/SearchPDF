"""Task functions for tests with real worker processes (012): they must live in an importable
module, because the spawned processes import them by name."""

from __future__ import annotations

import os
import time


def die_after(pdf_file, *args, seconds: float = 0.4):
    """A worker that dies abruptly, as one still starting dies of Ctrl+C on Windows."""
    time.sleep(seconds)
    os._exit(1)
