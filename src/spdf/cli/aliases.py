"""Subcommand aliases (specs/008-command-aliases).

The map is part of the CLI contract: an alias never changes owner. Aliases whose subcommand
does not exist yet are reserved and resolve to the standard "No such command" usage error.
"""

from __future__ import annotations

import click
from typer.core import TyperGroup

ALIASES: dict[str, str] = {
    "e": "extract",
    "f": "find",   # reserved: feature 007
    "i": "index",  # reserved: feature 006
}


class AliasGroup(TyperGroup):
    """Resolves exact one-letter aliases (no prefix matching) to the full subcommand."""

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        return super().get_command(ctx, ALIASES.get(cmd_name, cmd_name))

    def resolve_command(
        self, ctx: click.Context, args: list[str]
    ) -> tuple[str | None, click.Command | None, list[str]]:
        _, cmd, rest = super().resolve_command(ctx, args)
        # Report the full name so help and usage show "spdf extract", not "spdf e".
        return (cmd.name if cmd is not None else None), cmd, rest
