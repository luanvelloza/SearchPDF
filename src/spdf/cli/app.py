"""Command-line interface (contract: specs/001-extract-pages/contracts/cli-extract.md).

The CLI only knows ``spdf.search`` and ``spdf.shared`` (docs/ARQUITETURA.md §4).
"""

from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from spdf import __version__
from spdf.cli import options as opt
from spdf.cli.aliases import AliasGroup
from spdf.cli.config_cmd import config_app, warn
from spdf.search import (
    ConfigUsageError,
    ExtractRequest,
    ExtractSettings,
    ListFormatError,
    ListPlan,
    ListUsageError,
    blocking_file,
    build_list_plan,
    clear_ocr_cache,
    effective_extract_settings,
    engine_name,
    list_engines,
    list_file,
    list_guard,
    ocr_status,
    read_list,
    run_extract,
    run_extract_list,
    run_find,
    typed_engine,
    validate_ocr,
    validate_target,
)
from spdf.shared import (
    ROTATE_CHOICES,  # noqa: F401 - old name kept (moved to spdf.shared in 009)
    ExtractOptions,
    FindOptions,
    GuardViolation,
    InputGuard,
    MatchMode,
    Verbosity,
    clean_user_path,
    format_bytes,
    format_int,
    resolve,
    same_path,
    typed_as_folder,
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


def _check_parent(path: Path, what: str) -> None:
    """Usage error if the folder of a file to write cannot exist (a file is in the way)."""
    blocker = blocking_file(path)
    if blocker is not None:
        _usage_error(f"{what} não pode ser gravado em {path}: {blocker} é um arquivo, "
                     "não uma pasta.")


def _validated_input(raw: str | None) -> Path:
    """ExtractOptions.input_dir: must exist and be a folder."""
    path = resolve(clean_user_path(raw)) if raw else resolve(Path.cwd())
    if not path.exists():
        _usage_error(f"A pasta de entrada não existe: {path}")
    if not path.is_dir():
        _usage_error(f"A entrada precisa ser uma pasta: {path}")
    return path


@dataclass(frozen=True)
class _Prepared:
    """What extract and find have in common, validated (007 research R7)."""

    term: str
    mode: MatchMode
    input_path: Path
    guard: InputGuard
    log_path: Path | None
    workers: int
    verbosity: Verbosity
    settings: ExtractSettings
    fields: dict  # keyword arguments shared by ExtractOptions and FindOptions


def _prepare(*, target, input_dir, no_recursive, include, exclude, skip_cloud, exact, regex,
             fuzzy, no_fuzzy, fuzzy_threshold, workers, quiet, verbose, log_file, ocr, no_ocr,
             ocr_engine, ocr_force, ocr_min_chars, ocr_dpi, no_cache, ocr_rotate,
             guard: InputGuard | None = None, from_list: bool = False) -> _Prepared:
    """Validate the common options in the order of 0.3.0-0.5.0 and resolve the configuration
    (command line > config.toml > default). Exits with 2 on a usage error. ``guard``
    replaces the input folder's guard (extract --from-csv: the folders of the listed PDFs)."""
    term = _validated_target(target)
    request = ExtractRequest(
        ocr=ocr, no_ocr=no_ocr, engine=ocr_engine, dpi=ocr_dpi, rotate=ocr_rotate,
        min_chars=ocr_min_chars, ocr_force=ocr_force, no_cache=no_cache,
        fuzzy=fuzzy, no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, exact=exact,
        regex=regex, from_list=from_list,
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
    guard = guard or InputGuard(input_path)
    try:
        log_path = guard.validate_log_file(clean_user_path(log_file)) if log_file else None
    except GuardViolation as exc:
        _usage_error(str(exc))
    if log_path is not None:
        if log_path.is_dir() or typed_as_folder(log_file):
            _usage_error(f"--log precisa ser um arquivo, não uma pasta: {log_path}")
        _check_parent(log_path, "O arquivo de log")
    if workers is not None and workers < 1:
        _usage_error("--workers deve ser 1 ou mais.")
    verbosity = Verbosity.QUIET if quiet else Verbosity.VERBOSE if verbose else Verbosity.NORMAL
    n_workers = workers or os.cpu_count() or 1
    fields = dict(
        target=term,
        input_dir=input_path,
        mode=mode,
        recursive=not no_recursive,
        include=tuple(include or ()),
        exclude=tuple(exclude or ()),
        skip_cloud=skip_cloud,
        workers=n_workers,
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
    return _Prepared(term, mode, input_path, guard, log_path, n_workers, verbosity, settings,
                     fields)


_LIST_ONLY = (("--target", "target"), ("--input", "input_dir"),
              ("--no-recursive", "no_recursive"), ("--include", "include"),
              ("--exclude", "exclude"))


def _list_plan(from_csv: str, given: dict, exact: bool, regex: bool) -> ListPlan:
    """Read the find list and decide what to extract (010 contract). Exits with 2 on a usage
    error: options that do not combine with --from-csv, an unusable list, several terms or
    modes, a mode option that contradicts the list."""
    for flag, name in _LIST_ONLY:
        if given[name]:
            comes = "o termo vem" if name == "target" else "os PDFs vêm"
            _usage_error(f"{flag} não combina com --from-csv: {comes} da lista.")
    if exact and regex:
        _usage_error("--exact e --regex não podem ser usados juntos.")
    path = resolve(clean_user_path(from_csv))
    try:
        return build_list_plan(read_list(path), exact=exact, regex=regex)
    except (ListFormatError, ListUsageError) as exc:
        _usage_error(str(exc))


def _check_list_ocr(options: ExtractOptions, plan: ListPlan) -> None:
    """Every OCR engine the list run will use must be ready before starting (010 contract):
    the engines named in via_ocr, or the typed --ocr-engine instead."""
    typed = typed_engine(options)
    for name in list_engines(options, plan):
        if options.ocr and name == engine_name(options):
            continue  # checked by _run_checked, with the usual message
        try:
            validate_ocr(dataclasses.replace(options, ocr=True, ocr_engine=name))
        except ValueError as exc:
            if typed:
                _usage_error(str(exc))
            _usage_error(f"A lista tem páginas lidas pelo motor {name} (via_ocr={name}). {exc}\n"
                         "  Instale o motor, escolha outro com --ocr-engine ou use --no-ocr "
                         "(essas páginas não serão conferidas).")


def _run_checked(options, runner) -> NoReturn:
    """Check the OCR engine, run the pipeline and exit with its code."""
    if options.ocr:
        try:
            validate_ocr(options)
        except ValueError as exc:
            _usage_error(str(exc))
    try:
        report = runner(options)
    except GuardViolation as exc:  # e.g. SPDF_CACHE_DIR inside the input, or a last-moment refusal
        _usage_error(str(exc))
    raise typer.Exit(code=report.exit_code())


@app.command()
def extract(
    target: opt.Target = None,
    input_dir: opt.InputDir = None,
    output_dir: Annotated[
        str | None,
        typer.Option("--output", "-o", help="Onde salvar o resultado. Padrão: pasta atual."),
    ] = None,
    no_recursive: opt.NoRecursive = False,
    include: opt.Include = None,
    exclude: opt.Exclude = None,
    skip_cloud: opt.SkipCloud = False,
    exact: opt.Exact = False,
    regex: opt.Regex = False,
    fuzzy: opt.Fuzzy = False,
    no_fuzzy: opt.NoFuzzy = False,
    fuzzy_threshold: opt.FuzzyThreshold = None,
    per_page: Annotated[
        bool, typer.Option("--per-page", help="Gera um PDF por página encontrada.")
    ] = False,
    workers: opt.Workers = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Só lista onde encontrou; não gera nenhum arquivo."),
    ] = False,
    no_report: Annotated[
        bool, typer.Option("--no-report", help="Não gera o relatorio.csv.")
    ] = False,
    quiet: opt.Quiet = False,
    verbose: opt.Verbose = False,
    log_file: opt.LogFile = None,
    ocr: opt.Ocr = False,
    no_ocr: opt.NoOcr = False,
    ocr_engine: opt.OcrEngine = None,
    ocr_force: opt.OcrForce = False,
    ocr_min_chars: opt.OcrMinChars = None,
    ocr_dpi: opt.OcrDpi = None,
    no_cache: opt.NoCache = False,
    ocr_rotate: opt.OcrRotate = None,
    from_csv: Annotated[
        str | None,
        typer.Option("--from-csv", help="Extrai só as páginas da lista do spdf find --csv "
                                        "(revisada no Excel ou feita à mão), sem varrer pastas. "
                                        "O termo vem da lista."),
    ] = None,
) -> None:
    r"""Procura o termo e gera PDFs só com as páginas encontradas. Atalho: spdf e.

    Exemplos:
      spdf extract -t "maria jose" -i D:\RH -o C:\Processos
      spdf extract --from-csv C:\Processos\lista.csv -o C:\Processos
    """
    plan = guard = None
    if from_csv is not None:
        given = dict(target=target, input_dir=input_dir, no_recursive=no_recursive,
                     include=include, exclude=exclude)
        plan = _list_plan(from_csv, given, exact, regex)
        target, input_dir = [plan.term], str(plan.path.parent)
        exact, regex = plan.mode is MatchMode.EXACT, plan.mode is MatchMode.REGEX
        guard = list_guard(plan)
    prepared = _prepare(
        target=target, input_dir=input_dir, no_recursive=no_recursive, include=include,
        exclude=exclude, skip_cloud=skip_cloud, exact=exact, regex=regex, fuzzy=fuzzy,
        no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, workers=workers, quiet=quiet,
        verbose=verbose, log_file=log_file, ocr=ocr, no_ocr=no_ocr, ocr_engine=ocr_engine,
        ocr_force=ocr_force, ocr_min_chars=ocr_min_chars, ocr_dpi=ocr_dpi, no_cache=no_cache,
        ocr_rotate=ocr_rotate, guard=guard, from_list=plan is not None,
    )
    if plan is not None and prepared.log_path is not None and same_path(plan.path,
                                                                         prepared.log_path):
        _usage_error("--log não pode ser a própria lista: a lista é somente leitura.")
    try:
        output_path = prepared.guard.validate_output_dir(
            clean_user_path(output_dir) if output_dir else Path.cwd()
        )
    except GuardViolation as exc:
        _usage_error(str(exc))
    options = ExtractOptions(
        **prepared.fields,
        output_dir=output_path,
        started_at=datetime.now(),
        per_page=per_page,
        write_report=not no_report,
        dry_run=dry_run,
    )
    if plan is None:
        _run_checked(options, run_extract)
    options = dataclasses.replace(options, from_csv=plan.path, mode_source=plan.mode_source,
                                  no_ocr=no_ocr, no_fuzzy=no_fuzzy)
    _check_list_ocr(options, plan)
    _run_checked(options, lambda o: run_extract_list(o, plan))


@app.command()
def find(
    target: opt.Target = None,
    input_dir: opt.InputDir = None,
    no_recursive: opt.NoRecursive = False,
    include: opt.Include = None,
    exclude: opt.Exclude = None,
    skip_cloud: opt.SkipCloud = False,
    exact: opt.Exact = False,
    regex: opt.Regex = False,
    fuzzy: opt.FuzzyFind = False,
    no_fuzzy: opt.NoFuzzy = False,
    fuzzy_threshold: opt.FuzzyThreshold = None,
    workers: opt.Workers = None,
    quiet: opt.Quiet = False,
    verbose: opt.Verbose = False,
    log_file: opt.LogFile = None,
    ocr: opt.Ocr = False,
    no_ocr: opt.NoOcr = False,
    ocr_engine: opt.OcrEngine = None,
    ocr_force: opt.OcrForce = False,
    ocr_min_chars: opt.OcrMinChars = None,
    ocr_dpi: opt.OcrDpi = None,
    no_cache: opt.NoCache = False,
    ocr_rotate: opt.OcrRotate = None,
    csv_file: Annotated[
        str | None,
        typer.Option("--csv", help="Grava a lista (termo, arquivo, página) neste arquivo CSV ou "
                                   "nesta pasta (nome automático: lista-<termo>.csv), fora da "
                                   "entrada; nunca sobrescreve: cria \"lista (2).csv\"."),
    ] = None,
    files_only: Annotated[
        bool,
        typer.Option("--files-only", help="Só a lista de PDFs (1ª página encontrada); mais rápido."),
    ] = False,
) -> None:
    r"""Lista onde o termo aparece (arquivo e página), sem gerar PDFs. Atalho: spdf f.

    Exemplos:
      spdf find -t "maria jose" -i D:\RH --csv C:\Processos\lista.csv
      spdf find -t "maria jose" -i D:\RH --csv D:\Listas    (cria lista-maria-jose.csv)
    """
    prepared = _prepare(
        target=target, input_dir=input_dir, no_recursive=no_recursive, include=include,
        exclude=exclude, skip_cloud=skip_cloud, exact=exact, regex=regex, fuzzy=fuzzy,
        no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, workers=workers, quiet=quiet,
        verbose=verbose, log_file=log_file, ocr=ocr, no_ocr=no_ocr, ocr_engine=ocr_engine,
        ocr_force=ocr_force, ocr_min_chars=ocr_min_chars, ocr_dpi=ocr_dpi, no_cache=no_cache,
        ocr_rotate=ocr_rotate,
    )
    csv_path = None
    if csv_file is not None:
        csv_path = list_file(resolve(clean_user_path(csv_file)), prepared.term, prepared.mode,
                             as_folder=typed_as_folder(csv_file))
        try:
            csv_path = prepared.guard.validate_file_target(csv_path, "O arquivo da lista")
        except GuardViolation as exc:
            _usage_error(str(exc))
        _check_parent(csv_path, "O arquivo da lista")
        if prepared.log_path is not None and same_path(csv_path, prepared.log_path):
            _usage_error("--csv e --log não podem ser o mesmo arquivo.")
    options = FindOptions(**prepared.fields, csv_path=csv_path, files_only=files_only)
    _run_checked(options, run_find)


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
