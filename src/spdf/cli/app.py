"""Command-line interface (contract: specs/001-extract-pages/contracts/cli-extract.md).

The CLI only knows ``spdf.search`` and ``spdf.shared`` (docs/ARQUITETURA.md §4).
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from spdf import __version__
from spdf.cli.aliases import AliasGroup
from spdf.search import run_extract, validate_target
from spdf.shared import (
    ExtractOptions,
    GuardViolation,
    InputGuard,
    MatchMode,
    Verbosity,
    clean_user_path,
    resolve,
)

app = typer.Typer(
    cls=AliasGroup,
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


def _usage_error(message: str) -> NoReturn:
    typer.echo(f"✖ {message}", err=True)
    raise typer.Exit(code=2)


def _validated_target(values: list[str] | None) -> str:
    """ExtractOptions.target: exactly one non-empty value (FR-004)."""
    if not values:
        _usage_error("--target é obrigatório. Ex.: spdf extract -t \"Maria Jose\" -i D:\\RH")
    if len(values) > 1:
        _usage_error("Informe apenas um --target por execução.")
    target = values[0]
    if not target.strip():
        _usage_error("O termo não pode ser vazio.")
    return target


def _validated_input(raw: str | None) -> Path:
    """ExtractOptions.input_dir: must exist and be a folder."""
    path = resolve(clean_user_path(raw)) if raw else resolve(Path.cwd())
    if not path.exists():
        _usage_error(f"A pasta de entrada não existe: {path}")
    if not path.is_dir():
        _usage_error(f"A entrada precisa ser uma pasta: {path}")
    return path


@app.command()
def extract(
    target: Annotated[
        list[str] | None,
        typer.Option("--target", "-t", help="Texto a procurar (nome, CPF, matrícula...)."),
    ] = None,
    input_dir: Annotated[
        str | None,
        typer.Option("--input", "-i", help="Pasta onde a busca começa. Padrão: pasta atual."),
    ] = None,
    output_dir: Annotated[
        str | None,
        typer.Option("--output", "-o", help="Onde salvar o resultado. Padrão: pasta atual."),
    ] = None,
    no_recursive: Annotated[
        bool,
        typer.Option("--no-recursive", "-n", help="Só a pasta de entrada, sem subpastas."),
    ] = False,
    include: Annotated[
        list[str] | None,
        typer.Option("--include", help="Só caminhos que casem com o padrão (pode repetir)."),
    ] = None,
    exclude: Annotated[
        list[str] | None,
        typer.Option("--exclude", help="Ignora caminhos que casem com o padrão (pode repetir)."),
    ] = None,
    skip_cloud: Annotated[
        bool,
        typer.Option("--skip-cloud", help="Não baixa arquivos que estão só na nuvem do OneDrive."),
    ] = False,
    exact: Annotated[
        bool, typer.Option("--exact", help="Busca literal (maiúsculas, acentos e espaços).")
    ] = False,
    regex: Annotated[
        bool, typer.Option("--regex", help="Trata o termo como expressão regular.")
    ] = False,
    per_page: Annotated[
        bool, typer.Option("--per-page", help="Gera um PDF por página encontrada.")
    ] = False,
    workers: Annotated[
        int | None,
        typer.Option("--workers", "-w", help="Quantos PDFs processar em paralelo."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Só lista onde encontrou; não gera nenhum arquivo."),
    ] = False,
    no_report: Annotated[
        bool, typer.Option("--no-report", help="Não gera o relatorio.csv.")
    ] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Mostra só o resumo final.")] = False,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Mostra uma linha por arquivo processado.")
    ] = False,
    log_file: Annotated[
        str | None,
        typer.Option("--log", help="Salva o log completo neste arquivo (fora da entrada)."),
    ] = None,
) -> None:
    """Procura o termo e gera PDFs só com as páginas encontradas. Atalho: spdf e."""
    term = _validated_target(target)
    if exact and regex:
        _usage_error("--exact e --regex não podem ser usados juntos.")
    if quiet and verbose:
        _usage_error("--quiet e --verbose não podem ser usados juntos.")
    mode = MatchMode.REGEX if regex else MatchMode.EXACT if exact else MatchMode.NORMALIZED
    try:
        validate_target(mode, term)
    except ValueError as exc:
        _usage_error(str(exc))
    input_path = _validated_input(input_dir)
    guard = InputGuard(input_path)
    try:
        output_path = guard.validate_output_dir(
            clean_user_path(output_dir) if output_dir else Path.cwd()
        )
        log_path = guard.validate_log_file(clean_user_path(log_file)) if log_file else None
    except GuardViolation as exc:
        _usage_error(str(exc))
    if workers is not None and workers < 1:
        _usage_error("--workers deve ser 1 ou mais.")
    verbosity = Verbosity.QUIET if quiet else Verbosity.VERBOSE if verbose else Verbosity.NORMAL

    options = ExtractOptions(
        target=term,
        input_dir=input_path,
        output_dir=output_path,
        started_at=datetime.now(),
        mode=mode,
        recursive=not no_recursive,
        include=tuple(include or ()),
        exclude=tuple(exclude or ()),
        skip_cloud=skip_cloud,
        per_page=per_page,
        write_report=not no_report,
        dry_run=dry_run,
        workers=workers or os.cpu_count() or 1,
        verbosity=verbosity,
        log_file=log_path,
    )
    try:
        report = run_extract(options)
    except GuardViolation as exc:  # defensive: the guard refused a write at the last moment
        _usage_error(str(exc))
    raise typer.Exit(code=report.exit_code())
