"""`spdf config` (contract: specs/009-config/contracts/cli-config.md).

Presentation only: arguments, printing and exit codes. The rules live in
spdf.search.config_admin so that another interface can reuse them.
"""

from __future__ import annotations

from typing import Annotated, NoReturn

import typer

from spdf.search import ConfigFileError, ConfigUsageError, get_setting, update_setting

config_app = typer.Typer(
    name="config",
    help="Mostra e altera as preferências guardadas (config.toml). Sem atalho.",
    invoke_without_command=True,
    add_completion=False,
)


def _fail(exc: ValueError) -> NoReturn:
    """ConfigUsageError -> exit 2; ConfigFileError -> exit 1 (FR-011)."""
    typer.echo(f"✖ {exc}", err=True)
    raise typer.Exit(code=1 if isinstance(exc, ConfigFileError) else 2)


def warn(messages) -> None:
    for message in messages:
        typer.echo(f"⚠ {message}", err=True)


@config_app.callback()
def config_main(ctx: typer.Context) -> None:
    """Sem subcomando: lista todas as chaves com valor, origem e descrição."""
    if ctx.invoked_subcommand is None:
        typer.echo("Use: spdf config get <chave> | set <chave> <valor>")


@config_app.command("get")
def get(key: Annotated[str, typer.Argument(help="Chave, ex.: ocr.engine")]) -> None:
    """Mostra só o valor em vigor da chave."""
    try:
        view = get_setting(key)
    except (ConfigUsageError, ConfigFileError) as exc:
        _fail(exc)
    typer.echo(view.display)


@config_app.command("set")
def set_(
    key: Annotated[str, typer.Argument(help="Chave, ex.: ocr.engine")],
    value: Annotated[str, typer.Argument(help="Novo valor, ex.: rapidocr")],
) -> None:
    """Valida e grava um valor."""
    try:
        outcome = update_setting(key, value)
    except (ConfigUsageError, ConfigFileError) as exc:
        _fail(exc)
    if outcome.back_to_default:
        typer.echo(f"✔ {outcome.key.name} voltou ao padrão ({outcome.display}).")
    else:
        typer.echo(f"✔ {outcome.key.name} = {outcome.display}")
        typer.echo(f"Gravado em {outcome.path}")
    warn(outcome.warnings)
