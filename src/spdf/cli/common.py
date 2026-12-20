"""What the commands that read PDFs share (extract, find, ocr fill): the usage error, the check
of a file to write, the terminal listener of a run and the exit after its failure (012). The
options are checked by spdf.search.requests (013).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NoReturn

import typer

from spdf.report.console_listener import ConsoleListener
from spdf.search import blocking_file, clean_legacy_data
from spdf.shared import ListenerError, format_int


def usage_error(message: str) -> NoReturn:
    typer.echo(f"✖ {message}", err=True)
    raise typer.Exit(code=2)


_ONLY_SHOWS = {"--version", "-V", "--help", "-h"}


def clean_older_data(args: list[str]) -> None:
    """What older versions left readable goes away at the first run, with one notice about the
    text (014 contracts/cli.md §5); also with -q, because data was deleted. The window does it
    itself, where the person sees the notice."""
    if args[:1] == ["gui"] or _ONLY_SHOWS & set(args):
        return
    pages = clean_legacy_data()
    if pages:
        amount = "1 página" if pages == 1 else f"{format_int(pages)} páginas"
        typer.echo(f"ℹ O texto guardado pela versão anterior ({amount}) não era criptografado e "
                   "foi apagado.\n  As páginas escaneadas serão lidas de novo quando forem "
                   "necessárias.", err=True)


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
