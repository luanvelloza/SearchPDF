"""Data contracts that flow through the pipeline pipes.

Canonical definitions: specs/001-extract-pages/data-model.md.
This module must not import anything else from the project.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path, PurePath


class MatchMode(enum.Enum):
    """How the target is compared with the page text (ExtractOptions.mode)."""

    NORMALIZED = "normalized"
    EXACT = "exact"
    REGEX = "regex"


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

    def exit_code(self) -> int:
        """Exit code per FR-029 (usage errors, code 2, are handled by the CLI)."""
        if self.failures or self.ocr_failures or self.interrupted or self.csv_error:
            return 3
        if self.matches:
            return 0
        return 1


def source_sort_key(relative_path: PurePath) -> tuple[str, ...]:
    """Deterministic, case-insensitive ordering by source path."""
    return tuple(part.casefold() for part in relative_path.parts)
