"""`spdf ocr`, `spdf ocr clear` and `spdf ocr fill` (contract: specs/011-ocr-command/contracts/cli-ocr.md).

Presentation only: options, messages and exit codes. The rules (cap, sample, engine names
accepted by clear) live in spdf.search, so that another interface can reuse them.

Note: Typer vendors its own copy of Click, so this module must not import ``click``.
"""

from __future__ import annotations

from typing import Annotated, Any

import typer
from typer.core import TyperCommand

from spdf.cli import options as opt
from spdf.cli.common import (
    check_quiet_verbose,
    usage_error,
    validated_input,
    validated_log,
    validated_workers,
    verbosity,
)
from spdf.cli.config_cmd import warn
from spdf.search import (
    ConfigUsageError,
    ExtractRequest,
    FillUsageError,
    effective_extract_settings,
    run_fill,
    validate_ocr,
)
from spdf.shared import FillOptions, GuardViolation, InputGuard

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


# -- spdf ocr fill ----------------------------------------------------------------------------
# Options of extract/find that make no sense in the fill: an explanation instead of Click's
# "No such option" (research R12, FR-011).
SEARCH_AND_OUTPUT = ("-t", "--target", "-o", "--output", "--fuzzy", "--no-fuzzy",
                     "--fuzzy-threshold", "--exact", "--regex", "--per-page", "--no-report",
                     "--csv", "--files-only", "--from-csv", "--no-ocr")
NOT_A_SEARCH = ("{option} não existe no spdf ocr fill: ele só passa o OCR e guarda o texto; não "
                "procura termos nem gera arquivos.\n  Para buscar depois: spdf find -t TERMO "
                "-i PASTA --ocr")
OCR_ALWAYS_ON = "--ocr não é necessário no spdf ocr fill: o OCR é sempre ligado nele."


def refused_option(args: list[str]) -> str | None:
    """The message for the first search/output option typed, or None."""
    for arg in args:
        if arg == "--":
            return None
        name = arg.split("=", 1)[0] if arg.startswith("--") else arg[:2]
        if name == "--ocr":
            return OCR_ALWAYS_ON
        if name in SEARCH_AND_OUTPUT:
            return NOT_A_SEARCH.format(option=name)
    return None


class FillCommand(TyperCommand):
    """Explains the refused options before Click parses them (contract: Recusadas)."""

    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        message = refused_option(args)
        if message is not None:
            usage_error(message)
        return super().parse_args(ctx, args)


@ocr_app.command("fill", cls=FillCommand)
def fill(
    input_dir: opt.InputDir = None,
    no_recursive: opt.NoRecursive = False,
    include: opt.Include = None,
    exclude: opt.Exclude = None,
    skip_cloud: opt.SkipCloud = False,
    ocr_engine: opt.OcrEngine = None,
    ocr_force: opt.OcrForce = False,
    ocr_min_chars: opt.OcrMinChars = None,
    ocr_dpi: opt.OcrDpi = None,
    ocr_rotate: opt.OcrRotate = None,
    no_cache: opt.NoCache = False,
    workers: opt.Workers = None,
    quiet: opt.Quiet = False,
    verbose: opt.Verbose = False,
    log_file: opt.LogFile = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Só a estimativa e a amostra de tempo (o texto da amostra "
                                       "fica guardado); não passa o OCR no resto."),
    ] = False,
) -> None:
    r"""Passa o OCR antes e só guarda o texto, para as buscas com --ocr ficarem rápidas.

    Lê só as páginas que o extract --ocr leria e que ainda não estão guardadas. Mostra antes o
    volume e o tempo estimados.

    Exemplos:
      spdf ocr fill -i D:\RH
      spdf ocr fill -i D:\RH --dry-run
    """
    # contract order: options, configuration, input and --log, engine, cache, cap
    check_quiet_verbose(quiet, verbose)
    n_workers = validated_workers(workers)
    if ocr_engine is not None and "," in ocr_engine:
        usage_error("Use um motor de OCR por execução (--ocr-engine windows ou --ocr-engine "
                    "rapidocr).")
    request = ExtractRequest(ocr=True, engine=ocr_engine, dpi=ocr_dpi, rotate=ocr_rotate,
                             min_chars=ocr_min_chars, ocr_force=ocr_force, no_cache=no_cache)
    try:
        settings = effective_extract_settings(request)
    except ConfigUsageError as exc:
        usage_error(str(exc))
    warn(w.message for w in settings.warnings)
    input_path = validated_input(input_dir)
    log_path = validated_log(InputGuard(input_path), log_file)
    options = FillOptions(
        input_dir=input_path,
        recursive=not no_recursive,
        include=tuple(include or ()),
        exclude=tuple(exclude or ()),
        skip_cloud=skip_cloud,
        workers=n_workers,
        verbosity=verbosity(quiet, verbose),
        log_file=log_path,
        ocr_engine=settings.engine,
        ocr_engine_source=settings.engine_source.value,
        ocr_min_chars=settings.min_chars,
        ocr_dpi=settings.dpi,
        ocr_force=ocr_force,
        use_cache=not no_cache,
        ocr_rotate=settings.rotate,
        ocr_cache_limit=settings.cache_limit,
        config_warnings=tuple(w.message for w in settings.warnings),
        dry_run=dry_run,
    )
    try:
        validate_ocr(options)  # the message of extract --ocr, with the configuration hints
    except ValueError as exc:
        usage_error(str(exc))
    try:
        report = run_fill(options)
    except (FillUsageError, GuardViolation) as exc:  # unusable cache, above the cap
        usage_error(str(exc))
    raise typer.Exit(code=report.exit_code())
