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
    console_listener,
    listener_error,
    usage_error,
    validated_input,
    validated_log,
    validated_workers,
    verbosity,
)
from spdf.cli.config_cmd import warn
from spdf.search import (
    CacheInUseError,
    ConfigUsageError,
    ExtractRequest,
    FillUsageError,
    clear_ocr_cache,
    effective_extract_settings,
    ocr_status,
    run_fill,
    validate_ocr,
)
from spdf.shared import (
    OTHER_ENGINES_HINT,
    FillOptions,
    GuardViolation,
    InputGuard,
    ListenerError,
    current_edition,
    format_bytes,
    format_int,
)

ocr_app = typer.Typer(
    name="ocr",
    help="Motores de OCR e texto guardado: situação, limpeza e preenchimento. Sem atalho.",
    invoke_without_command=True,
    add_completion=False,
)


@ocr_app.callback()
def ocr_main(ctx: typer.Context) -> None:
    """Sem subcomando: mostra os motores de OCR, se estão prontos e o uso do texto guardado
    (no total e por motor)."""
    if ctx.invoked_subcommand is None:
        raise typer.Exit(code=show_status())


def show_status() -> int:
    """Engines, the default and the cache usage per engine (contract: spdf ocr); 0 if the
    engine in effect is ready, 1 otherwise."""
    settings = effective_extract_settings(ExtractRequest())
    warn(w.message for w in settings.warnings)
    statuses, stats = ocr_status(settings.engine, settings.cache_limit)
    from_config = settings.engine_source.value == "config"
    default_label = "   (padrão, da configuração)" if from_config else "   (padrão)"
    typer.echo("Motores de OCR:")
    if not statuses:
        typer.echo('  nenhum motor instalado. Veja "Motores de OCR" no guia de instalação '
                   "(INSTALACAO.md).")
    if not any(s.is_default for s in statuses):  # engine from config.toml that is not installed
        typer.echo(f"  ✖ {settings.engine:<10} não está instalado{default_label}")
    for status in statuses:
        mark = "✔" if status.ready else "✖"
        state = "pronto" if status.ready else status.reason
        default = default_label if status.is_default else ""
        typer.echo(f"  {mark} {status.name:<10} {state}{default}")
    if current_edition() is not None:  # the executable ships one engine (005, FR-021)
        typer.echo(f"  ℹ {OTHER_ENGINES_HINT}")
    typer.echo(
        f"Texto guardado: {format_bytes(stats.size_bytes)} de {format_bytes(stats.limit_bytes)} · "
        f"{format_int(stats.pages)} páginas"
    )
    width = max((len(format_int(e.pages)) for e in stats.engines), default=0)
    for usage in stats.engines:
        typer.echo(f"  {usage.engine:<10} {format_int(usage.pages):>{width}} páginas  "
                   f"≈ {format_bytes(usage.approx_bytes)}")
    typer.echo(f"  {stats.path}")
    typer.echo("  Contém texto de documentos (dados pessoais). Apague com: spdf ocr clear")
    return 0 if any(s.is_default and s.ready for s in statuses) else 1


# -- spdf ocr clear ---------------------------------------------------------------------------
@ocr_app.command("clear")
def clear(
    ocr_engine: Annotated[
        str | None,
        typer.Option("--ocr-engine", help="Apaga só o texto deste motor; o dos outros continua "
                                          "guardado. O motor não precisa estar instalado."),
    ] = None,
) -> None:
    r"""Apaga o texto guardado pelo OCR (contém dados pessoais): todo, ou só o de um motor.

    Exemplos:
      spdf ocr clear
      spdf ocr clear --ocr-engine rapidocr
    """
    try:
        result = clear_ocr_cache(ocr_engine)
    except ValueError as exc:
        usage_error(str(exc))
    except CacheInUseError as exc:
        typer.echo(f"✖ O texto guardado não pôde ser apagado agora: {exc}. Feche outros "
                   "programas que o usem e rode de novo.", err=True)
        raise typer.Exit(code=1) from None
    of_engine = f" do motor {ocr_engine}" if ocr_engine else ""
    if not result.compacted:
        typer.echo(f"⚠ {format_int(result.pages)} páginas{of_engine} apagadas, mas o arquivo está "
                   "em uso por outra execução do\n  spdf e não pôde ser compactado agora. "
                   "Rode de novo depois para liberar o espaço.")
        raise typer.Exit(code=1)
    if ocr_engine is None:
        if result.pages or result.freed_bytes:
            typer.echo(f"✔ Texto guardado apagado: {format_bytes(result.freed_bytes)} liberados.")
        else:
            typer.echo("Nenhum texto guardado.")
    elif result.pages:
        typer.echo(f"✔ Texto do motor {ocr_engine} apagado: {format_int(result.pages)} páginas, "
                   f"{format_bytes(result.freed_bytes)} liberados.")
        typer.echo("  O texto dos outros motores continua guardado.")
    else:
        typer.echo(f"Nenhum texto guardado do motor {ocr_engine}.")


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
        report = run_fill(options, console_listener("fill", options))
    except (FillUsageError, GuardViolation) as exc:  # unusable cache, above the cap
        usage_error(str(exc))
    except ListenerError as exc:
        listener_error(exc)
    raise typer.Exit(code=report.exit_code())
