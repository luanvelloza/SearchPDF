"""The pool of worker processes, born deaf to Ctrl+C on Windows (012).

Windows sends Ctrl+C to every process of the console. A worker process still starting (before
``init_worker`` ignores Ctrl+C) dies of it and prints a traceback, one per worker: a wall of
text when the user stops a run right after starting it. Windows lets a process ignore Ctrl+C
and hands that to the processes it creates, so the main process ignores Ctrl+C only while it
creates a worker. The workers stop through the stop request of the run (research R5), never
through Ctrl+C. Elsewhere, ``init_worker`` ignoring SIGINT is enough.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor


@contextlib.contextmanager
def _ctrl_c_ignored() -> Iterator[None]:
    """Ctrl+C ignored by this process (and by the processes it creates meanwhile), on Windows.

    A Ctrl+C pressed in these few milliseconds is lost; pressing it again works."""
    if sys.platform != "win32":
        yield
        return
    import ctypes

    kernel32 = ctypes.windll.kernel32
    ignored = bool(kernel32.SetConsoleCtrlHandler(None, True))
    try:
        yield
    finally:
        if ignored:
            kernel32.SetConsoleCtrlHandler(None, False)


class WorkerPool(ProcessPoolExecutor):
    """A ProcessPoolExecutor whose worker processes never receive Ctrl+C (see the module)."""

    def _spawn_process(self) -> None:
        with _ctrl_c_ignored():
            super()._spawn_process()
