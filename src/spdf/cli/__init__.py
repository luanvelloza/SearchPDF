"""Entry point of the ``spdf`` command."""

from __future__ import annotations

import sys

from spdf.cli.app import app


def _configure_streams() -> None:
    # Never crash on characters the console encoding cannot show (e.g. redirected output).
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")


def main() -> None:
    _configure_streams()
    args = sys.argv[1:] or ["--help"]  # no arguments: show help and exit 0
    app(args=args, prog_name="spdf")


__all__ = ["main"]
