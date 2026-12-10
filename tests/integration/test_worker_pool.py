"""Ctrl+C at the start of a run (012): on Windows, the worker processes never receive it, so
none dies of it while starting (no wall of tracebacks), and this process still does."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows console Ctrl+C")

ROOT = Path(__file__).resolve().parents[2]


def _ctrl_c_while_workers_start(mode: str) -> tuple[dict, str]:
    """Run tests.ctrl_c_driver in a hidden console of its own (Ctrl+C reaches only it)."""
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = 0  # SW_HIDE
    done = subprocess.run([sys.executable, "-m", "tests.ctrl_c_driver", mode], cwd=ROOT,
                          capture_output=True, text=True, timeout=120,
                          creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startupinfo)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1]), done.stderr


def test_a_plain_pool_loses_its_starting_workers():
    """The problem itself, so the test below proves something."""
    outcome, stderr = _ctrl_c_while_workers_start("plain")
    assert outcome == {"interrupted": True, "result": "broken"}
    assert "KeyboardInterrupt" in stderr


def test_the_workers_of_worker_pool_never_receive_ctrl_c():
    outcome, stderr = _ctrl_c_while_workers_start("worker_pool")
    assert outcome == {"interrupted": True, "result": "ok"}  # this process still gets Ctrl+C
    assert "Traceback" not in stderr
