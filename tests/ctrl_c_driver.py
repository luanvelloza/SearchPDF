"""Run by test_worker_pool in a console of its own (Windows): it sends Ctrl+C to that console
while the workers of a pool are still starting, and prints what happened as JSON.

Usage: python -m tests.ctrl_c_driver plain|worker_pool
"""

from __future__ import annotations

import ctypes
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from spdf.search.worker_pool import WorkerPool
from tests.worker_helpers import alive, slow_start


def main() -> None:
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleCtrlHandler(None, False)  # Ctrl+C enabled here, whatever was inherited
    pool_class = WorkerPool if sys.argv[1] == "worker_pool" else ProcessPoolExecutor
    pool = pool_class(max_workers=2, initializer=slow_start, initargs=(2.0,))
    futures = [pool.submit(alive) for _ in range(2)]
    interrupted = False
    try:
        time.sleep(0.5)  # the workers are still starting
        kernel32.GenerateConsoleCtrlEvent(0, 0)  # Ctrl+C to every process of this console
        time.sleep(2.0)
    except KeyboardInterrupt:
        interrupted = True
    try:
        for future in futures:
            future.result(timeout=30)
        result = "ok"
    except BrokenProcessPool:
        result = "broken"
    pool.shutdown()
    print(json.dumps({"interrupted": interrupted, "result": result}))


if __name__ == "__main__":
    main()
