"""What the commands that read PDFs share (extract, find, ocr fill): the usage error, the check
of a file to write, the terminal listener of a run and the exit after its failure (012). The
options are checked by spdf.search.requests (013).
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path
from typing import Any, NoReturn

import typer

from spdf.report.console_listener import ConsoleListener
from spdf.search import (
    NOT_KEPT_MESSAGE,
    ConfigFileError,
    blocking_file,
    clean_legacy_data,
    update_setting,
)
from spdf.shared import ListenerError, Verbosity, format_int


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


KEEP_QUESTION = ("O texto lido das páginas escaneadas pode ficar guardado neste computador,\n"
                 "criptografado, para as próximas buscas serem mais rápidas.\n"
                 "O SearchPDF não envia seus documentos a ninguém.")
KEEP_PROMPT = "Guardar? [s/n]: "
NOT_CHOSEN = ("ℹ O texto lido não será guardado: ainda não foi escolhido se ele pode ficar neste "
              "computador.\n  Para escolher: spdf config set ocr.keep_text yes (ou no)")
_YES = {"s", "sim"}
_NO = {"n", "não", "nao"}


def has_terminal() -> bool:
    """Someone can answer: a terminal on the input and on the error output (contracts/cli.md §2)."""
    return sys.stdin.isatty() and sys.stderr.isatty()


def _answer() -> bool:
    """Ask until s/sim or n/não/nao; Ctrl+C (or the end of the input) leaves, nothing saved."""
    typer.echo(KEEP_QUESTION, err=True)
    while True:
        typer.echo(KEEP_PROMPT, err=True, nl=False)
        try:
            reply = sys.stdin.readline()
        except KeyboardInterrupt:
            reply = ""
        if not reply:  # Ctrl+C or no more input: the code of an interruption (3)
            typer.echo("\n✖ Interrompido: nada foi lido nem gravado.", err=True)
            raise typer.Exit(code=3)
        word = reply.strip().casefold()
        if word in _YES or word in _NO:
            return word in _YES


def settle_keep_text(options: Any, choice: str, *, uses_ocr: bool, needs_keep: bool = False) -> Any:
    """The options with the answer to "keep the text read?" (014 FR-014 to FR-016).

    ``choice`` is ocr.keep_text. Asked only when the run reads scanned pages and nobody chose
    yet; without a terminal the text is not kept and nothing is saved. ``needs_keep`` (the
    fill) exits with 2 when the text would not be kept.
    """
    if uses_ocr and choice == "ask":
        if has_terminal():
            keep = _answer()
            try:
                update_setting("ocr.keep_text", "yes" if keep else "no")
            except ConfigFileError as exc:
                typer.echo(f"⚠ A escolha não foi gravada: {exc}", err=True)
            else:
                typer.echo("Para mudar depois: spdf config set ocr.keep_text yes|no", err=True)
            options = dataclasses.replace(options, keep_text=keep)
        elif not needs_keep and options.verbosity is not Verbosity.QUIET:
            typer.echo(NOT_CHOSEN, err=True)
    if needs_keep and not options.keep_text:
        usage_error(NOT_KEPT_MESSAGE)
    return options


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
