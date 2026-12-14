"""Validations shared by the commands that read PDFs (extract, find, ocr fill; 011 research R12).

Each one prints the usage error and exits with code 2, with the messages of 0.3.0-0.7.0. Also
the terminal listener of a run and the exit after its failure (012).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NoReturn

import typer

from spdf.report.console_listener import ConsoleListener
from spdf.search import blocking_file, default_workers
from spdf.shared import (
    GuardViolation,
    InputGuard,
    ListenerError,
    Verbosity,
    clean_user_path,
    resolve,
    typed_as_folder,
)


def usage_error(message: str) -> NoReturn:
    typer.echo(f"✖ {message}", err=True)
    raise typer.Exit(code=2)


def console_listener(command: str, options: Any) -> ConsoleListener:
    """The terminal of a run (``command``: extract, extract_list, find or fill)."""
    return ConsoleListener(command, options.verbosity, term=getattr(options, "target", None),
                           input_dir=options.input_dir,
                           files_only=getattr(options, "files_only", False))


def listener_error(exc: ListenerError) -> NoReturn:
    """The terminal itself failed: the run stopped as an interruption (012 FR-017)."""
    original = exc.original
    typer.echo(f"✖ Erro ao mostrar o andamento: {type(original).__name__}: {original}", err=True)
    raise typer.Exit(code=3)


def check_parent(path: Path, what: str) -> None:
    """Usage error if the folder of a file to write cannot exist (a file is in the way)."""
    blocker = blocking_file(path)
    if blocker is not None:
        usage_error(f"{what} não pode ser gravado em {path}: {blocker} é um arquivo, "
                    "não uma pasta.")


def validated_input(raw: str | None) -> Path:
    """The input folder (default: the current folder): must exist and be a folder."""
    path = resolve(clean_user_path(raw)) if raw else resolve(Path.cwd())
    if not path.exists():
        usage_error(f"A pasta de entrada não existe: {path}")
    if not path.is_dir():
        usage_error(f"A entrada precisa ser uma pasta: {path}")
    return path


def validated_log(guard: InputGuard, log_file: str | None) -> Path | None:
    """--log: a file (not a folder), outside the input, whose folder can exist."""
    if not log_file:
        return None
    try:
        log_path = guard.validate_log_file(clean_user_path(log_file))
    except GuardViolation as exc:
        usage_error(str(exc))
    if log_path.is_dir() or typed_as_folder(log_file):
        usage_error(f"--log precisa ser um arquivo, não uma pasta: {log_path}")
    check_parent(log_path, "O arquivo de log")
    return log_path


def check_quiet_verbose(quiet: bool, verbose: bool) -> None:
    if quiet and verbose:
        usage_error("--quiet e --verbose não podem ser usados juntos.")


def verbosity(quiet: bool, verbose: bool) -> Verbosity:
    return Verbosity.QUIET if quiet else Verbosity.VERBOSE if verbose else Verbosity.NORMAL


def validated_workers(workers: int | None) -> int:
    """--workers: 1 or more; default: the run.workers key (one per processor)."""
    if workers is not None and workers < 1:
        usage_error("--workers deve ser 1 ou mais.")
    return workers or default_workers()
