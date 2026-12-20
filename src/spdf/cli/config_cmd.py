"""`spdf config` (contract: specs/009-config/contracts/cli-config.md).

Presentation only: arguments, printing and exit codes. The rules live in
spdf.search.config_admin so that another interface can reuse them.
"""

from __future__ import annotations

from typing import Annotated, NoReturn

import typer

from spdf.search import (
    ConfigFileError,
    ConfigUsageError,
    SettingsListing,
    get_setting,
    kept_pages,
    list_settings,
    reset_all,
    reset_setting,
    update_setting,
)
from spdf.shared import format_int

SOURCE_LABELS = {"default": "padrão", "config": "alterado", "cli": "linha de comando"}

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
        _print_listing(list_settings())


def _print_listing(listing: SettingsListing) -> None:
    """Layout of contracts/cli-config.md "Listagem"; read warnings go last, to stderr."""
    header = ("Chave", "Valor", "Origem", "Descrição")
    rows = [(v.key.name, v.display, SOURCE_LABELS[v.source.value], v.key.description)
            for v in listing.settings]
    widths = [max(len(r[i]) for r in [header, *rows]) for i in range(3)]
    for row in [header, *rows]:
        typer.echo("   ".join(cell.ljust(widths[i]) for i, cell in enumerate(row[:3]))
                   + "   " + row[3])
    typer.echo("")
    if listing.path is None:
        typer.echo("Arquivo: indisponível")
    elif listing.file_exists:
        typer.echo(f"Arquivo: {listing.path}")
    else:
        typer.echo(f"Arquivo: {listing.path} (ainda não existe; é criado no primeiro set)")
    if listing.backups:
        names = ", ".join(p.name for p in listing.backups)
        typer.echo(f"Cópias de segurança: {names} (apague com: spdf config reset --all)")
    typer.echo("A linha de comando sempre vence a configuração. "
               "Voltar ao padrão: spdf config reset <chave>")
    warn(w.message for w in listing.warnings)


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
    if outcome.key.name == "ocr.keep_text" and outcome.display == "no":
        pages = kept_pages()
        if pages:
            amount = "1 página guardada" if pages == 1 else f"{format_int(pages)} páginas guardadas"
            typer.echo(f"Há {amount}. Para apagar: spdf ocr clear")
    warn(outcome.warnings)


@config_app.command("reset")
def reset(
    key: Annotated[str | None, typer.Argument(help="Chave a voltar ao padrão")] = None,
    all_keys: Annotated[bool, typer.Option("--all", help="Volta tudo ao padrão.")] = False,
) -> None:
    """Volta uma chave (ou todas, com --all) ao padrão."""
    if (key is None) == (not all_keys) or (key is not None and all_keys):
        typer.echo("✖ Informe uma chave ou --all.", err=True)
        raise typer.Exit(code=2)
    try:
        outcome = reset_all() if all_keys else reset_setting(key)
    except (ConfigUsageError, ConfigFileError) as exc:
        _fail(exc)
    if outcome.key is not None:
        typer.echo(f"✔ {outcome.key.name} voltou ao padrão ({outcome.display}).")
    else:
        typer.echo("✔ Configuração apagada; tudo voltou ao padrão.")
        if outcome.backup is not None:
            typer.echo(f"O arquivo antigo foi guardado em {outcome.backup}. "
                       'O próximo "spdf config reset --all" apaga as cópias.')
        if outcome.removed_backups:
            n = outcome.removed_backups
            typer.echo("1 cópia de segurança removida." if n == 1
                       else f"{n} cópias de segurança removidas.")
    warn(outcome.warnings)
