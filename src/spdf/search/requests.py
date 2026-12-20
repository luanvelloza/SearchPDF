"""The options of one run, from what the person chose, for any interface (013, research R6).

The command line and the window build a SearchRequest and call prepare_extract, prepare_find
or prepare_fill: the same configuration rules, checks and options, so the same choices give the same result
(013 FR-003, SC-003). Nothing here prints or exits: a problem is a SearchUsageError with the
field and a stable code for the window, and the command line's exact message
(data-model.md: SearchRequest, SearchUsageError).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from spdf.search.config_admin import (
    ConfigUsageError,
    ExtractRequest,
    ExtractSettings,
    effective_extract_settings,
)
from spdf.search.find_pipeline import blocking_file
from spdf.search.workers import default_workers
from spdf.matching import build_matcher
from spdf.shared import (
    ExtractOptions,
    FillOptions,
    FindOptions,
    GuardViolation,
    InputGuard,
    MatchMode,
    Verbosity,
    clean_user_path,
    resolve,
    same_path,
    typed_as_folder,
)


@dataclass(frozen=True, slots=True)
class SearchRequest:
    """What the person chose for one run, already typed (data-model.md: SearchRequest).

    The pairs exact/regex, ocr/no_ocr and fuzzy/no_fuzzy keep both sides, as typed on the
    command line: both on is a usage error, reported in the order of 0.3.0-0.7.0. The window
    turns on at most one of each. ``None`` in an OCR or fuzzy value means "the configuration".
    """

    term: str                      # "" for prepare_fill, which looks for nothing
    input_dir: str | None = None   # None: the current folder (command line only)
    output_dir: str | None = None  # extract only; None: the current folder
    exact: bool = False
    regex: bool = False
    recursive: bool = True
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    skip_cloud: bool = False
    per_page: bool = False
    write_report: bool = True
    dry_run: bool = False
    ocr: bool = False
    no_ocr: bool = False
    ocr_engine: str | None = None
    ocr_dpi: int | None = None
    ocr_rotate: str | None = None
    ocr_min_chars: int | None = None
    ocr_force: bool = False
    no_cache: bool = False
    fuzzy: bool = False
    no_fuzzy: bool = False
    fuzzy_threshold: int | None = None
    workers: int | None = None     # None: the run.workers key
    log_file: str | None = None
    quiet: bool = False
    verbose: bool = False
    from_list: bool = False        # extract --from-csv: the OCR and fuzzy rules of 010

    @property
    def mode(self) -> MatchMode:
        return MatchMode.REGEX if self.regex else MatchMode.EXACT if self.exact \
            else MatchMode.NORMALIZED


class SearchUsageError(ValueError):
    """A choice that cannot be used (data-model.md: SearchUsageError).

    ``field``: the form field (term, input_dir, output_dir, log_file, workers, fuzzy_threshold,
    ocr_dpi...) or None; ``code``: stable, for the window's texts; ``message``: the command
    line's text; ``warnings``: configuration warnings already found (the command line prints
    them before the error, as before 013).
    """

    def __init__(self, field: str | None, code: str, message: str,
                 warnings: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.field = field
        self.code = code
        self.message = message
        self.warnings = warnings


@dataclass(frozen=True, slots=True)
class PreparedRun:
    """The options of a run, ready for run_extract / run_find / run_fill."""

    options: ExtractOptions | FindOptions | FillOptions
    guard: InputGuard
    warnings: tuple[str, ...]
    settings: ExtractSettings


@dataclass(frozen=True, slots=True)
class _Common:
    fields: dict
    guard: InputGuard
    log_path: Path | None
    warnings: tuple[str, ...]
    settings: ExtractSettings


def _settings(request: SearchRequest) -> ExtractSettings:
    """Command line > config.toml > default, with the OCR and fuzzy rules (009, 003, 010)."""
    try:
        return effective_extract_settings(ExtractRequest(
            ocr=request.ocr, no_ocr=request.no_ocr, engine=request.ocr_engine,
            dpi=request.ocr_dpi, rotate=request.ocr_rotate, min_chars=request.ocr_min_chars,
            ocr_force=request.ocr_force, no_cache=request.no_cache, fuzzy=request.fuzzy,
            no_fuzzy=request.no_fuzzy, fuzzy_threshold=request.fuzzy_threshold,
            exact=request.exact, regex=request.regex, from_list=request.from_list,
        ))
    except ConfigUsageError as exc:  # no warnings yet: the CLI printed them only after this
        raise SearchUsageError(exc.field, exc.code or "options_conflict", str(exc)) from exc


def _input(raw: str | None, warnings: tuple[str, ...]) -> Path:
    """The input folder (default: the current folder): must exist and be a folder."""
    path = resolve(clean_user_path(raw)) if raw else resolve(Path.cwd())
    if not path.exists():
        raise SearchUsageError("input_dir", "input_missing",
                               f"A pasta de entrada não existe: {path}", warnings)
    if not path.is_dir():
        raise SearchUsageError("input_dir", "input_not_folder",
                               f"A entrada precisa ser uma pasta: {path}", warnings)
    return path


def _log(guard: InputGuard, log_file: str | None, warnings: tuple[str, ...]) -> Path | None:
    """--log: a file (not a folder), outside the input, whose folder can exist."""
    if not log_file:
        return None
    try:
        log_path = guard.validate_log_file(clean_user_path(log_file))
    except GuardViolation as exc:
        raise SearchUsageError("log_file", "log_inside_input", str(exc), warnings) from exc
    if log_path.is_dir() or typed_as_folder(log_file):
        raise SearchUsageError("log_file", "log_is_folder",
                               f"--log precisa ser um arquivo, não uma pasta: {log_path}",
                               warnings)
    blocker = blocking_file(log_path)
    if blocker is not None:
        raise SearchUsageError("log_file", "log_blocked",
                               f"O arquivo de log não pode ser gravado em {log_path}: {blocker} "
                               "é um arquivo, não uma pasta.", warnings)
    return log_path


def _workers(workers: int | None, warnings: tuple[str, ...]) -> int:
    """--workers: 1 or more; default: the run.workers key (013), else one per processor."""
    if workers is not None and workers < 1:
        raise SearchUsageError("workers", "workers_range", "--workers deve ser 1 ou mais.",
                               warnings)
    return workers or default_workers()


def _verbosity(request: SearchRequest, warnings: tuple[str, ...]) -> Verbosity:
    if request.quiet and request.verbose:
        raise SearchUsageError(None, "options_conflict",
                               "--quiet e --verbose não podem ser usados juntos.", warnings)
    return (Verbosity.QUIET if request.quiet else Verbosity.VERBOSE if request.verbose
            else Verbosity.NORMAL)


def _common(request: SearchRequest, guard: InputGuard | None) -> _Common:
    """What extract and find have in common, in the order of the 0.3.0-0.7.0 checks."""
    if not request.term.strip():
        raise SearchUsageError("term", "term_empty", "O termo não pode ser vazio.")
    settings = _settings(request)
    warnings = tuple(w.message for w in settings.warnings)
    if request.exact and request.regex:
        raise SearchUsageError(None, "options_conflict",
                               "--exact e --regex não podem ser usados juntos.", warnings)
    level = _verbosity(request, warnings)
    mode = request.mode
    try:
        build_matcher(mode, request.term)
    except ValueError as exc:
        code = "regex_invalid" if mode is MatchMode.REGEX else "term_invalid"
        raise SearchUsageError("term", code, str(exc), warnings) from exc
    input_path = _input(request.input_dir, warnings)
    guard = guard or InputGuard(input_path)
    log_path = _log(guard, request.log_file, warnings)
    workers = _workers(request.workers, warnings)
    fields = dict(
        target=request.term,
        input_dir=input_path,
        mode=mode,
        recursive=request.recursive,
        include=tuple(request.include),
        exclude=tuple(request.exclude),
        skip_cloud=request.skip_cloud,
        workers=workers,
        verbosity=level,
        log_file=log_path,
        ocr=settings.ocr,
        ocr_engine=settings.engine,
        ocr_engine_source=settings.engine_source.value,
        ocr_source=settings.ocr_source,
        ocr_cache_limit=settings.cache_limit,
        ocr_force=request.ocr_force,
        ocr_min_chars=settings.min_chars,
        ocr_dpi=settings.dpi,
        use_cache=not request.no_cache,
        keep_text=settings.keep_text == "yes",
        ocr_rotate=settings.rotate,
        config_warnings=warnings,
        fuzzy=settings.fuzzy,
        fuzzy_threshold=settings.fuzzy_threshold,
        fuzzy_source=settings.fuzzy_source,
        fuzzy_skipped=settings.fuzzy_skipped,
    )
    return _Common(fields, guard, log_path, warnings, settings)


def prepare_extract(request: SearchRequest, *, guard: InputGuard | None = None,
                    list_path: Path | None = None) -> PreparedRun:
    """The ExtractOptions of ``spdf extract`` (and of its --from-csv, with the list's ``guard``
    and ``list_path``). Raises SearchUsageError."""
    common = _common(request, guard)
    if list_path is not None and common.log_path is not None and same_path(list_path,
                                                                           common.log_path):
        raise SearchUsageError("log_file", "log_is_list",
                               "--log não pode ser a própria lista: a lista é somente leitura.",
                               common.warnings)
    try:
        output_path = common.guard.validate_output_dir(
            clean_user_path(request.output_dir) if request.output_dir else Path.cwd())
    except GuardViolation as exc:
        raise SearchUsageError("output_dir", "output_inside_input", str(exc),
                               common.warnings) from exc
    options = ExtractOptions(
        **common.fields,
        output_dir=output_path,
        started_at=datetime.now(),
        per_page=request.per_page,
        write_report=request.write_report,
        dry_run=request.dry_run,
    )
    return PreparedRun(options, common.guard, common.warnings, common.settings)


def prepare_find(request: SearchRequest) -> PreparedRun:
    """The FindOptions of ``spdf find`` (without --csv and --files-only, which the caller adds).
    Raises SearchUsageError."""
    common = _common(request, None)
    return PreparedRun(FindOptions(**common.fields), common.guard, common.warnings,
                       common.settings)


def prepare_fill(request: SearchRequest) -> PreparedRun:
    """The FillOptions of ``spdf ocr fill``: the OCR is always on, and the term, the output
    folder and the fuzzy search do not apply. Raises SearchUsageError, in the order of 0.8.0
    (011 contract)."""
    level = _verbosity(request, ())
    workers = _workers(request.workers, ())
    settings = _settings(dataclasses.replace(request, ocr=True, no_ocr=False))
    warnings = tuple(w.message for w in settings.warnings)
    input_path = _input(request.input_dir, warnings)
    guard = InputGuard(input_path)
    options = FillOptions(
        input_dir=input_path,
        recursive=request.recursive,
        include=tuple(request.include),
        exclude=tuple(request.exclude),
        skip_cloud=request.skip_cloud,
        workers=workers,
        verbosity=level,
        log_file=_log(guard, request.log_file, warnings),
        ocr_engine=settings.engine,
        ocr_engine_source=settings.engine_source.value,
        ocr_min_chars=settings.min_chars,
        ocr_dpi=settings.dpi,
        ocr_force=request.ocr_force,
        use_cache=not request.no_cache,
        keep_text=settings.keep_text == "yes",
        ocr_rotate=settings.rotate,
        ocr_cache_limit=settings.cache_limit,
        config_warnings=warnings,
        dry_run=request.dry_run,
    )
    return PreparedRun(options, guard, warnings, settings)


__all__ = ["PreparedRun", "SearchRequest", "SearchUsageError", "prepare_extract",
           "prepare_fill", "prepare_find"]
