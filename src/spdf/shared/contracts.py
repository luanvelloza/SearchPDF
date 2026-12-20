"""Data contracts that flow through the pipeline pipes.

Canonical definitions: specs/001-extract-pages/data-model.md.
This module must not import anything else from the project.
"""

from __future__ import annotations

import enum
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path, PurePath

from spdf.shared.ocr import CacheStats


class MatchMode(enum.Enum):
    """How the target is compared with the page text (ExtractOptions.mode)."""

    NORMALIZED = "normalized"
    EXACT = "exact"
    REGEX = "regex"

    @property
    def list_name(self) -> str:
        """Value of the ``modo`` column of the find list (010 research R12)."""
        return _LIST_NAMES[self]

    @classmethod
    def from_list_name(cls, text: str) -> MatchMode | None:
        """The mode named in a ``modo`` cell (case, accents and surrounding spaces ignored)."""
        key = fold(text)
        for mode, name in _LIST_NAMES.items():
            if name == key:
                return mode
        return None


_LIST_NAMES = {MatchMode.NORMALIZED: "tolerante", MatchMode.EXACT: "exato",
               MatchMode.REGEX: "regex"}


def fold(text: str) -> str:
    """Lower case, no accents, no surrounding spaces: how list headers and values are compared."""
    decomposed = unicodedata.normalize("NFKD", text.strip().casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


class MatchKind(enum.Enum):
    """Exact or approximate match (003); the value is the report's "tipo" column."""

    EXACT = "exato"
    APPROXIMATE = "aproximado"


class Verbosity(enum.Enum):
    """Console verbosity (ExtractOptions.verbosity)."""

    QUIET = "quiet"
    NORMAL = "normal"
    VERBOSE = "verbose"


class TextSource(enum.Enum):
    """Where a page text came from (PageText.source)."""

    LAYER = "layer"
    OCR = "ocr"


class FailureReason(enum.Enum):
    """Why a file could not be verified (FileFailure.reason)."""

    PASSWORD = "protegido por senha"
    CORRUPT = "arquivo corrompido ou inválido"
    CLOUD_DOWNLOAD = "falha ao baixar do OneDrive"
    CLOUD_SKIPPED = "só na nuvem (pulado com --skip-cloud)"
    READ_ERROR = "falha de leitura"
    WRITE_ERROR = "falha ao gravar o resultado"
    OCR_ERROR = "falha no OCR"
    UNEXPECTED = "erro inesperado"
    INTERRUPTED = "execução interrompida"

    @property
    def label(self) -> str:
        """Human-readable reason, in Portuguese."""
        return self.value


class ListIssueKind(enum.Enum):
    """A problem with a row of the find list (010). INVALID and UNCONFIRMED give exit code 3."""

    INVALID = "inválida"
    UNCONFIRMED = "não confere"
    DUPLICATE = "repetida"
    IGNORED = "ignorada"


class UnconfirmedReason(enum.Enum):
    """Why a listed page (or whole PDF) no longer matches (010 research R8, R9)."""

    NOT_FOUND = "o termo não está mais na página"
    NO_TEXT = "página sem texto (escaneada?): use --ocr ou o nome do motor em via_ocr"
    OCR_OFF = "lida por OCR na lista; o OCR foi desligado com --no-ocr"
    FUZZY_OFF = "aproximada na lista; a busca aproximada foi desligada com --no-fuzzy"
    NOT_IN_FILE = "o termo não está mais no PDF"
    ENGINE_CHANGED = "lida por outro motor de OCR na lista"  # detail names both engines

    @property
    def label(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class ExtractOptions:
    """Validated configuration of one ``spdf extract`` run."""

    target: str
    input_dir: Path
    output_dir: Path
    started_at: datetime
    mode: MatchMode = MatchMode.NORMALIZED
    recursive: bool = True
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    skip_cloud: bool = False
    per_page: bool = False
    write_report: bool = True
    dry_run: bool = False
    workers: int = 1
    verbosity: Verbosity = Verbosity.NORMAL
    log_file: Path | None = None
    # Feature 002 (OCR). All defaults keep the 0.2.0 behavior.
    ocr: bool = False
    ocr_engine: str | None = None
    ocr_min_chars: int = 50
    ocr_dpi: int = 300
    ocr_force: bool = False
    use_cache: bool = True
    keep_text: bool = True  # False: the text read is not kept (ocr.keep_text no or unanswered)
    ocr_rotate: str = "auto"  # auto | cw | ccw | 180 | none (how the content is rotated)
    # Feature 009 (configuration). All defaults keep the 0.3.0 behavior.
    ocr_engine_source: str = "default"  # cli | config | default: where ocr_engine came from
    ocr_cache_limit: int = 1 << 30  # cap of the OCR text cache in effect (ocr.cache_max)
    ocr_source: str | None = None  # "cli" (--ocr) or "config" (ocr.enabled) when ocr is on
    config_warnings: tuple[str, ...] = ()  # problems reading config.toml, also logged
    # Feature 003 (fuzzy search). All defaults keep the 0.4.0 behavior.
    fuzzy: bool = False
    fuzzy_threshold: int = 85  # 0-100, only used with fuzzy
    fuzzy_source: str | None = None  # "cli" (--fuzzy) or "config" (fuzzy.enabled) when fuzzy
    fuzzy_skipped: str | None = None  # "exact" | "regex": config fuzzy turned off by the option
    # Feature 010 (extract --from-csv). All defaults keep the 0.6.0 behavior.
    from_csv: Path | None = None  # the list read; input_dir is then the list's folder (messages)
    mode_source: str = "default"  # list | cli | default: where the mode came from (from_csv only)
    no_ocr: bool = False  # --no-ocr typed: wins over via_ocr=sim rows of the list (010 R8)
    no_fuzzy: bool = False  # --no-fuzzy typed: wins over tipo=aproximado rows of the list


@dataclass(frozen=True, slots=True)
class FindOptions:
    """Validated configuration of one ``spdf find`` run (specs/007-find data-model).

    Fields shared with ExtractOptions have the same names and defaults (a test checks it),
    so the shared pipeline plumbing accepts both.
    """

    target: str
    input_dir: Path
    mode: MatchMode = MatchMode.NORMALIZED
    recursive: bool = True
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    skip_cloud: bool = False
    workers: int = 1
    verbosity: Verbosity = Verbosity.NORMAL
    log_file: Path | None = None
    ocr: bool = False
    ocr_engine: str | None = None
    ocr_min_chars: int = 50
    ocr_dpi: int = 300
    ocr_force: bool = False
    use_cache: bool = True
    keep_text: bool = True
    ocr_rotate: str = "auto"
    ocr_engine_source: str = "default"
    ocr_cache_limit: int = 1 << 30
    ocr_source: str | None = None
    config_warnings: tuple[str, ...] = ()
    fuzzy: bool = False
    fuzzy_threshold: int = 85
    fuzzy_source: str | None = None
    fuzzy_skipped: str | None = None
    # Own fields
    csv_path: Path | None = None  # --csv: outside the input, not the log file (FR-015)
    files_only: bool = False      # --files-only: stop each PDF at the first page found


@dataclass(frozen=True, slots=True)
class PdfFile:
    """A PDF found inside the input folder."""

    path: Path
    relative_path: PurePath
    size: int
    cloud_only: bool = False


@dataclass(frozen=True, slots=True)
class PageText:
    """The text of one page (page_number is 1-based)."""

    page_number: int
    text: str
    source: TextSource = TextSource.LAYER


@dataclass(frozen=True, slots=True)
class Match:
    """A page that contains the target."""

    page_number: int
    snippet: str
    via_ocr: bool = False
    kind: MatchKind = MatchKind.EXACT  # APPROXIMATE only when no text of the page matched exactly
    similarity: int = 100  # 0-100; 100 for exact matches
    ocr_engine: str | None = None  # engine that read the page when via_ocr (010, 2026-12-07)


@dataclass(frozen=True, slots=True)
class OcrPageFailure:
    """A page that needed OCR and could not be recognized."""

    relative_path: PurePath
    page_number: int
    detail: str = ""


@dataclass(frozen=True, slots=True)
class FileFailure:
    """A file that could not be verified (or whose result could not be written)."""

    relative_path: PurePath
    reason: FailureReason
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ListedPage:
    """A page asked for by the find list (010 data-model); merged when listed more than once."""

    page_number: int
    lines: tuple[int, ...]
    approximate: bool = False  # some row said tipo=aproximado
    min_similarity: int | None = None  # lowest valid similaridade of those rows
    ocr_engine: str | None = None  # engine named in via_ocr: OCR this page with it, always


@dataclass(frozen=True, slots=True)
class ListedFile:
    """One PDF of the find list: the pages asked for, or the whole PDF (--files-only rows)."""

    file: PdfFile
    pages: tuple[ListedPage, ...] = ()
    whole: bool = False
    whole_lines: tuple[int, ...] = ()
    whole_approximate: bool = False
    whole_ocr_engine: str | None = None
    whole_min_similarity: int | None = None


@dataclass(frozen=True, slots=True)
class ListIssue:
    """A row of the list that was skipped, merged, ignored or no longer matches."""

    kind: ListIssueKind
    lines: tuple[int, ...]
    file: str  # as typed (INVALID) or the full path
    page: str  # as typed (INVALID), the number, or "" for a whole PDF
    detail: str  # reason in Portuguese


@dataclass(frozen=True, slots=True)
class UnconfirmedPage:
    """A listed page that was read but no longer matches (returned by the worker)."""

    page_number: int
    lines: tuple[int, ...]
    reason: UnconfirmedReason
    detail: str = ""  # replaces the reason's label when set (ENGINE_CHANGED names the engines)

    @property
    def text(self) -> str:
        return self.detail or self.reason.label


@dataclass(frozen=True, slots=True)
class FileResult:
    """What a worker returns for one PdfFile."""

    file: PdfFile
    pages_total: int = 0
    pages_without_text: int = 0
    matches: tuple[Match, ...] = ()
    failure: FileFailure | None = None
    pages_ocr: int = 0
    pages_ocr_cached: int = 0
    ocr_failures: tuple[OcrPageFailure, ...] = ()
    # extract --from-csv (010): pages_total counts the pages read
    unconfirmed: tuple[UnconfirmedPage, ...] = ()
    out_of_range: tuple[tuple[ListedPage, int], ...] = ()  # (page asked for, pages in the PDF)
    # 012: stopped by a request after this page, of the pages to read (failure INTERRUPTED)
    stopped_at: tuple[int, int] | None = None


@dataclass(frozen=True, slots=True)
class ExportResult:
    """One PDF written to the run folder."""

    source: PurePath
    pages: tuple[int, ...]
    output_path: Path
    approximate: bool = False  # written to the "aproximados" subfolder (003)


@dataclass(frozen=True, slots=True)
class RunReport:
    """Consolidated result of one run."""

    files_found: int = 0
    files_verified: int = 0
    pages_verified: int = 0
    pages_without_text: int = 0
    cloud_files: int = 0
    cloud_bytes: int = 0
    matches: tuple[tuple[PdfFile, Match], ...] = ()
    failures: tuple[FileFailure, ...] = ()
    exports: tuple[ExportResult, ...] = ()
    output_run_dir: Path | None = None
    interrupted: bool = False
    elapsed: timedelta = field(default_factory=timedelta)
    pages_ocr: int = 0
    pages_ocr_cached: int = 0
    ocr_failures: tuple[OcrPageFailure, ...] = ()
    ocr_engine: str | None = None
    ocr_from_config: bool = False  # OCR turned on by ocr.enabled (009)
    fuzzy: bool = False  # fuzzy search ran in this run (003)
    fuzzy_from_config: bool = False  # turned on by fuzzy.enabled
    fuzzy_skipped: str | None = None  # "exact" | "regex" | "short_term": informative summary line
    files_only: bool = False  # find --files-only (007): the summary counts PDFs
    csv_path: Path | None = None  # find --csv: the path really written (with " (2)" if needed)
    csv_error: str | None = None  # find --csv: why the list could not be written
    # extract --from-csv (010)
    list_path: Path | None = None
    list_rows: int = 0  # data rows of the list
    list_mode: MatchMode | None = None
    list_mode_source: str | None = None  # list | cli | default
    pages_requested: int = 0
    list_issues: tuple[ListIssue, ...] = ()

    def exit_code(self) -> int:
        """Exit code per FR-029 (usage errors, code 2, are handled by the CLI)."""
        if self.failures or self.ocr_failures or self.interrupted or self.csv_error:
            return 3
        if any(i.kind in (ListIssueKind.INVALID, ListIssueKind.UNCONFIRMED)
               for i in self.list_issues):
            return 3
        if self.matches:
            return 0
        return 1


def source_sort_key(relative_path: PurePath) -> tuple[str, ...]:
    """Deterministic, case-insensitive ordering by source path."""
    return tuple(part.casefold() for part in relative_path.parts)


# -- spdf ocr fill (011 data-model) -------------------------------------------------------
@dataclass(frozen=True, slots=True)
class FillOptions:
    """Validated configuration of one ``spdf ocr fill`` run.

    Fields shared with ExtractOptions have the same names and defaults (a test checks it), so
    the shared pipeline plumbing accepts it; ``ocr`` is always on.
    """

    input_dir: Path
    recursive: bool = True
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    skip_cloud: bool = False
    workers: int = 1
    verbosity: Verbosity = Verbosity.NORMAL
    log_file: Path | None = None
    ocr: bool = True  # always on: OCR is what fill is for
    ocr_engine: str | None = None
    ocr_min_chars: int = 50
    ocr_dpi: int = 300
    ocr_force: bool = False
    use_cache: bool = True  # False with --no-cache: stored pages are read again and replaced
    keep_text: bool = True  # the fill refuses False: keeping the text is what it is for
    ocr_rotate: str = "auto"
    ocr_engine_source: str = "default"
    ocr_cache_limit: int = 1 << 30
    ocr_source: str | None = "fill"  # only for the log
    config_warnings: tuple[str, ...] = ()
    dry_run: bool = False  # estimate + time sample only


@dataclass(frozen=True, slots=True)
class SurveyResult:
    """What the survey found in one PDF (no OCR, 011 research R2)."""

    file: PdfFile
    pages_total: int = 0
    to_read: tuple[int, ...] = ()  # pages that will go through OCR, in order
    stored: int = 0  # pages that need OCR and are already stored (and valid)
    not_needed: int = 0  # pages with enough text
    failure: FileFailure | None = None


@dataclass(frozen=True, slots=True)
class FillTask:
    """Pages of one PDF to read in one worker task (sample or fill)."""

    file: PdfFile
    pages: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class FillFileResult:
    """What the fill worker returns for one FillTask."""

    file: PdfFile
    pages_done: int = 0  # went through OCR now and were stored
    pages_stored: int = 0  # stored meanwhile by another run (cache read before OCR)
    ocr_seconds: float = 0.0  # time spent in OCR only (research R6)
    text_bytes: int = 0  # bytes of the texts stored now
    ocr_failures: tuple[OcrPageFailure, ...] = ()
    failure: FileFailure | None = None
    stopped_at: tuple[int, int] | None = None  # 012: as FileResult.stopped_at


@dataclass(frozen=True, slots=True)
class FillEstimate:
    """Volume and time estimate shown before the fill (and by --dry-run)."""

    files: int
    pages_total: int
    pages_to_read: int
    pages_stored: int
    pages_redo: int  # stored pages read again (--no-cache)
    pages_not_needed: int
    bytes_estimated: int
    limit_bytes: int
    usage_bytes: int
    fits: bool  # bytes_estimated <= 90% of the cap (research R5)
    bytes_to_evict: int  # old text that will leave to make room (0 = none)
    sample_pages: int = 0
    seconds_per_page: float | None = None
    seconds_estimated: float | None = None
    files_to_read: int = 0  # PDFs with at least one page to read (line of the estimate)


@dataclass(frozen=True, slots=True)
class FillReport:
    """Consolidated result of one ``spdf ocr fill`` run."""

    estimate: FillEstimate | None  # None when no PDF was found
    files_found: int
    elapsed: timedelta
    cache_after: CacheStats
    engine: str = ""
    cloud_files: int = 0
    cloud_bytes: int = 0
    pages_done: int = 0  # read by OCR and stored (sample + fill)
    pages_stored: int = 0  # already stored (survey + meanwhile)
    ocr_failures: tuple[OcrPageFailure, ...] = ()
    failures: tuple[FileFailure, ...] = ()
    interrupted: bool = False
    interrupted_in_survey: bool = False
    dry_run: bool = False
    evicted_from_run: int = 0  # pages of this fill evicted by the cap at the end
    declined: bool = False  # 012: the OCR question was answered "no" (then dry_run is True)

    def exit_code(self) -> int:
        """0 ok, 1 no PDF, 3 not verified / OCR failure / interrupted (2 is the CLI's)."""
        if self.files_found == 0 and not self.failures:
            return 1
        if self.failures or self.ocr_failures or self.interrupted:
            return 3
        return 0
