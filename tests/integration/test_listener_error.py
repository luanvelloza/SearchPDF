"""A listener that fails stops the run as an interruption (012 FR-017, contracts/events.md §6).

The run keeps what finished, writes it, closes the log, and then raises ListenerError; the CLI
says so and exits with code 3. The input folder is never touched (the fixtures check it).
"""

from __future__ import annotations

import importlib
import multiprocessing
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from spdf.cli import app
from spdf.search import run_extract, run_find
from spdf.shared import ExtractOptions, FindOptions, ListenerError, Verbosity
from tests.conftest import run_dirs
from tests.listeners import RecordingListener


class Boom(RuntimeError):
    pass


def _extract(root: Path, tmp_path: Path, workers: int = 1) -> ExtractOptions:
    return ExtractOptions(target="maria jose", input_dir=root, output_dir=tmp_path / "out",
                          started_at=datetime(2026, 12, 9, 9, 30), workers=workers,
                          verbosity=Verbosity.QUIET, log_file=tmp_path / "run.log")


def test_a_failure_on_file_finished(clean_tree, tmp_path):
    listener = RecordingListener(fail_on=("file_finished", Boom("tela fechada")))
    with pytest.raises(ListenerError) as caught:
        run_extract(_extract(clean_tree.root, tmp_path), listener)
    error = caught.value
    assert isinstance(error.original, Boom) and str(error) == "Boom: tela fechada"
    assert error.report.interrupted and error.report.exit_code() == 3
    assert listener.kinds() == ["run_started", "processing_started", "file_finished"]
    log = (tmp_path / "run.log").read_text(encoding="utf-8")
    assert "listener-error Boom: tela fechada" in log
    assert "end exit_code=3 interrupted=True" in log  # the log was finished and closed
    [run] = run_dirs(tmp_path / "out")
    assert (run / "relatorio.csv").exists()  # what finished was written


def test_a_failure_with_several_processes(clean_tree, tmp_path):
    listener = RecordingListener(fail_on=("file_finished", Boom("x")))
    options = FindOptions(target="maria jose", input_dir=clean_tree.root, workers=2,
                          verbosity=Verbosity.QUIET)
    with pytest.raises(ListenerError) as caught:
        run_find(options, listener)
    assert caught.value.report.interrupted
    assert multiprocessing.active_children() == []


def test_the_cli_says_so_and_exits_with_3(clean_tree, tmp_path, monkeypatch):
    app_module = importlib.import_module("spdf.cli.app")
    monkeypatch.setattr(app_module, "console_listener",
                        lambda command, options: RecordingListener(
                            fail_on=("run_started", Boom("sem terminal"))))
    result = CliRunner().invoke(app, ["extract", "-t", "maria jose", "-i",
                                      str(clean_tree.root), "-o", str(tmp_path / "out"),
                                      "-w", "1"])
    assert result.exit_code == 3
    assert "✖ Erro ao mostrar o andamento: Boom: sem terminal" in result.stderr
