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
from spdf.cli.config_cmd import config_app, warn
from spdf.search import (
    ConfigUsageError,
    ExtractRequest,
    clear_ocr_cache,
    effective_extract_settings,
    ocr_status,
    run_extract,
    validate_ocr,
    validate_target,
)
from spdf.shared import (
    ROTATE_CHOICES,  # noqa: F401 - old name kept (moved to spdf.shared in 009)
    ExtractOptions,
    GuardViolation,
    InputGuard,
    MatchMode,
    Verbosity,
    clean_user_path,
    format_bytes,
    format_int,
    resolve,
)


app = typer.Typer(
    cls=AliasGroup,
    name="spdf",
    help="Procura um termo em PDFs e gera PDFs novos só com as páginas encontradas.",
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)
app.add_typer(config_app, name="config")  # no one-letter alias (FR-012 of 009)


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
    fuzzy: Annotated[
        bool,
        typer.Option("--fuzzy", help="Busca aproximada: aceita erros de OCR; os resultados vão "
                                     "para a subpasta aproximados, para revisão."),
    ] = False,
    no_fuzzy: Annotated[
        bool,
        typer.Option("--no-fuzzy", help="Desliga a busca aproximada nesta busca, mesmo com "
                                        "fuzzy.enabled na configuração."),
    ] = False,
    fuzzy_threshold: Annotated[
        int | None,
        typer.Option("--fuzzy-threshold", help="Similaridade mínima da busca aproximada, 0 a 100 "
                                               "(padrão 85)."),
    ] = None,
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
    ocr: Annotated[
        bool, typer.Option("--ocr", help="Lê também páginas escaneadas (OCR).")
    ] = False,
    no_ocr: Annotated[
        bool,
        typer.Option("--no-ocr", help="Desliga o OCR nesta busca, mesmo com ocr.enabled na "
                                      "configuração."),
    ] = False,
    ocr_engine: Annotated[
        str | None,
        typer.Option("--ocr-engine", help="Motor de OCR (padrão: windows). Ver: spdf check-ocr."),
    ] = None,
    ocr_force: Annotated[
        bool,
        typer.Option("--ocr-force", help="OCR também em páginas ≥ 80% imagem, mesmo com texto."),
    ] = False,
    ocr_min_chars: Annotated[
        int | None,
        typer.Option("--ocr-min-chars", help="Abaixo desse nº de caracteres, faz OCR (padrão 50)."),
    ] = None,
    ocr_dpi: Annotated[
        int | None,
        typer.Option("--ocr-dpi", help="Resolução para o OCR, 72 a 600 (padrão 300)."),
    ] = None,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Refaz o OCR sem reaproveitar o texto guardado."),
    ] = False,
    ocr_rotate: Annotated[
        str | None,
        typer.Option(
            "--ocr-rotate",
            help="Orientação do conteúdo na folha: auto (padrão), cw (girado no sentido "
                 "horário), ccw, 180 ou none.",
        ),
    ] = None,
) -> None:
    """Procura o termo e gera PDFs só com as páginas encontradas. Atalho: spdf e."""
    term = _validated_target(target)
    request = ExtractRequest(
        ocr=ocr, no_ocr=no_ocr, engine=ocr_engine, dpi=ocr_dpi, rotate=ocr_rotate,
        min_chars=ocr_min_chars, ocr_force=ocr_force, no_cache=no_cache,
        fuzzy=fuzzy, no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, exact=exact,
        regex=regex,
    )
    try:  # command line > config.toml > default; OCR on/off rules (specs/009-config)
        settings = effective_extract_settings(request)
    except ConfigUsageError as exc:
        _usage_error(str(exc))
    warn(w.message for w in settings.warnings)  # stderr, also with --quiet (FR-016 of 009)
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
        ocr=settings.ocr,
        ocr_engine=settings.engine,
        ocr_engine_source=settings.engine_source.value,
        ocr_source=settings.ocr_source,
        ocr_cache_limit=settings.cache_limit,
        ocr_force=ocr_force,
        ocr_min_chars=settings.min_chars,
        ocr_dpi=settings.dpi,
        use_cache=not no_cache,
        ocr_rotate=settings.rotate,
        config_warnings=tuple(w.message for w in settings.warnings),
        fuzzy=settings.fuzzy,
        fuzzy_threshold=settings.fuzzy_threshold,
        fuzzy_source=settings.fuzzy_source,
        fuzzy_skipped=settings.fuzzy_skipped,
    )
    if settings.ocr:
        try:
            validate_ocr(options)
        except ValueError as exc:
            _usage_error(str(exc))
    try:
        report = run_extract(options)
    except GuardViolation as exc:  # e.g. SPDF_CACHE_DIR inside the input, or a last-moment refusal
        _usage_error(str(exc))
    raise typer.Exit(code=report.exit_code())


@app.command("check-ocr")
def check_ocr() -> None:
    """Mostra os motores de OCR instalados, se estão prontos e o uso do texto guardado."""
    settings = effective_extract_settings(ExtractRequest())
    warn(w.message for w in settings.warnings)
    statuses, stats = ocr_status(settings.engine, settings.cache_limit)
    from_config = settings.engine_source.value == "config"
    default_label = "   (padrão, da configuração)" if from_config else "   (padrão)"
    typer.echo("Motores de OCR:")
    if not statuses:
        typer.echo("  nenhum motor instalado. Instale com: pip install spdf[windows-ocr]")
    if not any(s.is_default for s in statuses):  # engine from config.toml that is not installed
        typer.echo(f"  ✖ {settings.engine:<10} não está instalado{default_label}")
    for status in statuses:
        mark = "✔" if status.ready else "✖"
        state = "pronto" if status.ready else status.reason
        default = default_label if status.is_default else ""
        typer.echo(f"  {mark} {status.name:<10} {state}{default}")
    typer.echo(
        f"Texto guardado: {format_bytes(stats.size_bytes)} de {format_bytes(stats.limit_bytes)} · "
        f"{format_int(stats.pages)} páginas"
    )
    typer.echo(f"  {stats.path}")
    typer.echo("  Contém texto de documentos (dados pessoais). Apague com: spdf clear-cache")
    default_ready = any(s.is_default and s.ready for s in statuses)
    raise typer.Exit(code=0 if default_ready else 1)


@app.command("clear-cache")
def clear_cache() -> None:
    """Apaga o texto guardado pelo OCR (contém dados pessoais)."""
    freed = clear_ocr_cache()
    if freed:
        typer.echo(f"✔ Texto guardado apagado: {format_bytes(freed)} liberados.")
    else:
        typer.echo("Nenhum texto guardado.")
