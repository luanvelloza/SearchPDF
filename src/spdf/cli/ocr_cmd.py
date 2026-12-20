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
from spdf.cli.common import console_listener, listener_error, settle_keep_text, usage_error
from spdf.cli.config_cmd import warn
from spdf.search import (
    CacheInUseError,
    ExtractRequest,
    FillUsageError,
    SearchRequest,
    SearchUsageError,
    clear_ocr_cache,
    effective_extract_settings,
    ocr_status,
    prepare_fill,
    run_fill,
    validate_ocr,
)
from spdf.shared import (
    OTHER_ENGINES_HINT,
    GuardViolation,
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
    typer.echo("  Criptografado: só a sua conta do Windows consegue ler. Apague com: spdf ocr clear")
    if settings.keep_text == "no":
        typer.echo("  Guardar: não")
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
    if ocr_engine is not None and "," in ocr_engine:
        usage_error("Use um motor de OCR por execução (--ocr-engine windows ou --ocr-engine "
                    "rapidocr).")
    try:
        prepared = prepare_fill(SearchRequest(
            term="", input_dir=input_dir, recursive=not no_recursive,
            include=tuple(include or ()), exclude=tuple(exclude or ()), skip_cloud=skip_cloud,
            dry_run=dry_run, ocr_engine=ocr_engine, ocr_dpi=ocr_dpi, ocr_rotate=ocr_rotate,
            ocr_min_chars=ocr_min_chars, ocr_force=ocr_force, no_cache=no_cache, workers=workers,
            log_file=log_file, quiet=quiet, verbose=verbose))
    except SearchUsageError as exc:
        warn(exc.warnings)
        usage_error(exc.message)
    warn(prepared.warnings)
    options = prepared.options
    try:
        validate_ocr(options)  # the message of extract --ocr, with the configuration hints
    except ValueError as exc:
        usage_error(str(exc))
    # The fill (--dry-run too: the text of the sample is kept) only runs keeping the text (014).
    options = settle_keep_text(options, prepared.settings.keep_text, uses_ocr=True,
                               needs_keep=True)
    try:
        report = run_fill(options, console_listener("fill", options))
    except (FillUsageError, GuardViolation) as exc:  # unusable cache, above the cap
        usage_error(str(exc))
    except ListenerError as exc:
        listener_error(exc)
    raise typer.Exit(code=report.exit_code())
