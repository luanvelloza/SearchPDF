"""`spdf ocr`, `spdf ocr clear` and `spdf ocr fill` (contract: specs/011-ocr-command/contracts/cli-ocr.md).

Presentation only: options, messages and exit codes. The rules (cap, sample, engine names
accepted by clear) live in spdf.search, so that another interface can reuse them.
"""

from __future__ import annotations

import typer

ocr_app = typer.Typer(
    name="ocr",
    help="Motores de OCR e texto guardado: situação, limpeza e preenchimento. Sem atalho.",
    invoke_without_command=True,
    add_completion=False,
)


@ocr_app.callback()
def ocr_main(ctx: typer.Context) -> None:
    """Sem subcomando: mostra os motores de OCR e o uso do texto guardado."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
