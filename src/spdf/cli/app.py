"""Command-line interface (contract: specs/001-extract-pages/contracts/cli-extract.md).

The CLI only knows ``spdf.search`` and ``spdf.shared`` (docs/ARQUITETURA.md §4).
"""

from __future__ import annotations

from typing import Annotated

import typer

from spdf import __version__

app = typer.Typer(
    name="spdf",
    help="Procura um termo em PDFs e gera PDFs novos só com as páginas encontradas.",
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"spdf {__version__}")
        raise typer.Exit()


@app.callback()
def root(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_print_version,
            is_eager=True,
            help="Mostra a versão instalada.",
        ),
    ] = False,
) -> None:
    """spdf: procura um termo em PDFs e separa as páginas encontradas."""
