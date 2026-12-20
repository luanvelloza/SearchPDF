"""Command-line interface (contract: specs/001-extract-pages/contracts/cli-extract.md).

The CLI knows ``spdf.search`` and ``spdf.shared``, and the terminal listener of
``spdf.report.console_listener`` that shows the events of a run (docs/ARQUITETURA.md §4, 012).
"""

from __future__ import annotations

import dataclasses
from typing import Annotated, NoReturn

import typer

from spdf import __version__
from spdf.cli import options as opt
from spdf.cli.aliases import AliasGroup
from spdf.cli.common import (
    check_parent,
    console_listener,
    listener_error,
    settle_keep_text,
    usage_error,
)
from spdf.cli.config_cmd import config_app, warn
from spdf.cli.gui_cmd import gui
from spdf.cli.ocr_cmd import ocr_app
from spdf.search import (
    ListFormatError,
    ListPlan,
    ListUsageError,
    PreparedRun,
    SearchRequest,
    SearchUsageError,
    build_list_plan,
    engine_name,
    list_engines,
    list_file,
    list_guard,
    read_list,
    run_extract,
    run_extract_list,
    prepare_extract,
    prepare_find,
    run_find,
    typed_engine,
    validate_ocr,
)
from spdf.shared import (
    ROTATE_CHOICES,  # noqa: F401 - old name kept (moved to spdf.shared in 009)
    ExtractOptions,
    GuardViolation,
    ListenerError,
    MatchMode,
    clean_user_path,
    current_edition,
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
app.add_typer(ocr_app, name="ocr")  # no one-letter alias (011 research R12)


def _print_version(value: bool) -> None:
    if value:
        edition = current_edition()
        suffix = f" ({edition.name})" if edition is not None else ""  # 005: which spdf runs
        typer.echo(f"spdf {__version__}{suffix}")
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


def _validated_target(values: list[str] | None) -> str:
    """ExtractOptions.target: exactly one non-empty value (FR-004)."""
    if not values:
        usage_error("--target é obrigatório. Ex.: spdf extract -t \"Maria Jose\" -i D:\\RH")
    if len(values) > 1:
        usage_error("Informe apenas um --target por execução.")
    target = values[0]
    if not target.strip():
        usage_error("O termo não pode ser vazio.")
    return target


def _request(*, target, input_dir, no_recursive, include, exclude, skip_cloud, exact, regex,
             fuzzy, no_fuzzy, fuzzy_threshold, workers, quiet, verbose, log_file, ocr, no_ocr,
             ocr_engine, ocr_force, ocr_min_chars, ocr_dpi, no_cache, ocr_rotate,
             output_dir=None, per_page=False, no_report=False, dry_run=False,
             from_list: bool = False) -> SearchRequest:
    """The options typed, as a SearchRequest (spdf.search.requests, 013 research R6)."""
    return SearchRequest(
        term=_validated_target(target), input_dir=input_dir, output_dir=output_dir,
        exact=exact, regex=regex, recursive=not no_recursive, include=tuple(include or ()),
        exclude=tuple(exclude or ()), skip_cloud=skip_cloud, per_page=per_page,
        write_report=not no_report, dry_run=dry_run, ocr=ocr, no_ocr=no_ocr,
        ocr_engine=ocr_engine, ocr_dpi=ocr_dpi, ocr_rotate=ocr_rotate,
        ocr_min_chars=ocr_min_chars, ocr_force=ocr_force, no_cache=no_cache, fuzzy=fuzzy,
        no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, workers=workers,
        log_file=log_file, quiet=quiet, verbose=verbose, from_list=from_list,
    )


def _prepared(prepare, request: SearchRequest, **kwargs) -> PreparedRun:
    """Validate and resolve the configuration (command line > config.toml > default). Prints
    the configuration warnings (stderr, also with --quiet: FR-016 of 009) and exits with 2 on a
    usage error, with the messages of 0.3.0-0.10.0."""
    try:
        prepared = prepare(request, **kwargs)
    except SearchUsageError as exc:
        warn(exc.warnings)
        usage_error(exc.message)
    warn(prepared.warnings)
    return prepared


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
            usage_error(f"{flag} não combina com --from-csv: {comes} da lista.")
    if exact and regex:
        usage_error("--exact e --regex não podem ser usados juntos.")
    path = resolve(clean_user_path(from_csv))
    try:
        return build_list_plan(read_list(path), exact=exact, regex=regex)
    except (ListFormatError, ListUsageError) as exc:
        usage_error(str(exc))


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
                usage_error(str(exc))
            usage_error(f"A lista tem páginas lidas pelo motor {name} (via_ocr={name}). {exc}\n"
                         "  Instale o motor, escolha outro com --ocr-engine ou use --no-ocr "
                         "(essas páginas não serão conferidas).")


def _run_checked(options, command: str, runner, keep_choice: str,
                 uses_ocr: bool | None = None) -> NoReturn:
    """Check the OCR engine, settle whether its text is kept (014), run the pipeline with the
    terminal listener and exit with its code."""
    if options.ocr:
        try:
            validate_ocr(options)
        except ValueError as exc:
            usage_error(str(exc))
    options = settle_keep_text(options, keep_choice,
                               uses_ocr=options.ocr if uses_ocr is None else uses_ocr)
    try:
        report = runner(options, console_listener(command, options))
    except GuardViolation as exc:  # e.g. SPDF_CACHE_DIR inside the input, or a last-moment refusal
        usage_error(str(exc))
    except ListenerError as exc:
        listener_error(exc)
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
    request = _request(
        target=target, input_dir=input_dir, no_recursive=no_recursive, include=include,
        exclude=exclude, skip_cloud=skip_cloud, exact=exact, regex=regex, fuzzy=fuzzy,
        no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, workers=workers, quiet=quiet,
        verbose=verbose, log_file=log_file, ocr=ocr, no_ocr=no_ocr, ocr_engine=ocr_engine,
        ocr_force=ocr_force, ocr_min_chars=ocr_min_chars, ocr_dpi=ocr_dpi, no_cache=no_cache,
        ocr_rotate=ocr_rotate, output_dir=output_dir, per_page=per_page, no_report=no_report,
        dry_run=dry_run, from_list=plan is not None,
    )
    prepared = _prepared(prepare_extract, request, guard=guard,
                         list_path=plan.path if plan is not None else None)
    options, keep_choice = prepared.options, prepared.settings.keep_text
    if plan is None:
        _run_checked(options, "extract", run_extract, keep_choice)
    options = dataclasses.replace(options, from_csv=plan.path, mode_source=plan.mode_source,
                                  no_ocr=no_ocr, no_fuzzy=no_fuzzy)
    _check_list_ocr(options, plan)
    _run_checked(options, "extract_list", lambda o, listener: run_extract_list(o, plan, listener),
                 keep_choice, uses_ocr=options.ocr or bool(list_engines(options, plan)))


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
    request = _request(
        target=target, input_dir=input_dir, no_recursive=no_recursive, include=include,
        exclude=exclude, skip_cloud=skip_cloud, exact=exact, regex=regex, fuzzy=fuzzy,
        no_fuzzy=no_fuzzy, fuzzy_threshold=fuzzy_threshold, workers=workers, quiet=quiet,
        verbose=verbose, log_file=log_file, ocr=ocr, no_ocr=no_ocr, ocr_engine=ocr_engine,
        ocr_force=ocr_force, ocr_min_chars=ocr_min_chars, ocr_dpi=ocr_dpi, no_cache=no_cache,
        ocr_rotate=ocr_rotate,
    )
    prepared = _prepared(prepare_find, request)
    options = prepared.options
    csv_path = None
    if csv_file is not None:
        csv_path = list_file(resolve(clean_user_path(csv_file)), options.target, options.mode,
                             as_folder=typed_as_folder(csv_file))
        try:
            csv_path = prepared.guard.validate_file_target(csv_path, "O arquivo da lista")
        except GuardViolation as exc:
            usage_error(str(exc))
        check_parent(csv_path, "O arquivo da lista")
        if options.log_file is not None and same_path(csv_path, options.log_file):
            usage_error("--csv e --log não podem ser o mesmo arquivo.")
    options = dataclasses.replace(options, csv_path=csv_path, files_only=files_only)
    _run_checked(options, "find", run_find, prepared.settings.keep_text)


# 013: the window app. No one-letter alias, like config and ocr.
app.command(name="gui", help="Abre a janela do SearchPDF. Sem atalho.")(gui)
