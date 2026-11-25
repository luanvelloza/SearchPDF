"""Consumer filter: console output and run aggregation (contracts/cli-extract.md)."""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeRemainingColumn

from spdf.shared import (
    ExportResult,
    FileFailure,
    FileResult,
    Match,
    PdfFile,
    RunReport,
    Verbosity,
    source_sort_key,
)

MAX_FAILURE_LINES = 10


def format_int(n: int) -> str:
    """Brazilian thousands separator: 10482 -> '10.482'."""
    return f"{n:,}".replace(",", ".")


def format_bytes(n: int) -> str:
    """Human size with a decimal comma: 2.3 GB -> '2,3 GB'."""
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            text = f"{size:.0f}" if unit == "B" else f"{size:.1f}"
            return f"{text.replace('.', ',')} {unit}"
        size /= 1024
    raise AssertionError("unreachable")


def _never_fail_on_encoding() -> None:
    """Symbols like ✔ → must not crash when output is redirected to a cp1252 stream."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        errors = getattr(stream, "errors", "strict")
        if reconfigure is not None and errors not in ("replace", "backslashreplace"):
            try:
                reconfigure(errors="replace")
            except (ValueError, OSError):
                pass


class RunAccumulator:
    """Collects FileResults, failures and exports and builds the RunReport."""

    def __init__(self) -> None:
        self.files_found = 0
        self.cloud_files = 0
        self.cloud_bytes = 0
        self.interrupted = False
        self._verified = 0
        self._pages = 0
        self._without_text = 0
        self._matches: list[tuple[PdfFile, Match]] = []
        self._failures: list[FileFailure] = []
        self._exports: list[ExportResult] = []

    def add_result(self, result: FileResult) -> None:
        if result.failure is not None:
            self._failures.append(result.failure)
            return
        self._verified += 1
        self._pages += result.pages_total
        self._without_text += result.pages_without_text
        self._matches.extend((result.file, m) for m in result.matches)

    def add_failure(self, failure: FileFailure) -> None:
        self._failures.append(failure)

    def add_exports(self, exports: list[ExportResult]) -> None:
        self._exports.extend(exports)

    def build(self, output_run_dir: Path | None, elapsed: timedelta) -> RunReport:
        matches = sorted(
            self._matches, key=lambda fm: (source_sort_key(fm[0].relative_path), fm[1].page_number)
        )
        failures = sorted(self._failures, key=lambda f: source_sort_key(f.relative_path))
        return RunReport(
            files_found=self.files_found,
            files_verified=self._verified,
            pages_verified=self._pages,
            pages_without_text=self._without_text,
            cloud_files=self.cloud_files,
            cloud_bytes=self.cloud_bytes,
            matches=tuple(matches),
            failures=tuple(failures),
            exports=tuple(self._exports),
            output_run_dir=output_run_dir,
            interrupted=self.interrupted,
            elapsed=elapsed,
        )


class ConsoleUI:
    """Everything the user sees while ``spdf extract`` runs."""

    def __init__(self, verbosity: Verbosity) -> None:
        self.verbosity = verbosity
        _never_fail_on_encoding()
        self.out = Console(highlight=False, soft_wrap=True)
        self.err = Console(stderr=True, highlight=False, soft_wrap=True)
        self._progress: Progress | None = None
        self._task = None

    def _say(self, text: str) -> None:
        self.out.print(text, markup=False)

    # -- before processing -------------------------------------------------------------
    def cloud_warning(self, count: int, nbytes: int, skip: bool) -> None:
        if self.verbosity is Verbosity.QUIET or count == 0:
            return
        if skip:
            self._say(f"☁ {format_int(count)} PDFs só na nuvem serão pulados (--skip-cloud).")
        else:
            self._say(
                f"☁ {format_int(count)} PDFs estão só na nuvem do OneDrive e serão baixados "
                f"({format_bytes(nbytes)}). Use --skip-cloud para pular."
            )

    # -- during processing -------------------------------------------------------------
    def start(self, total: int) -> None:
        if self.verbosity is not Verbosity.NORMAL or not self.err.is_terminal:
            return
        self._progress = Progress(
            TextColumn("Verificando PDFs"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeRemainingColumn(),
            console=self.err,
            transient=True,
        )
        self._progress.start()
        self._task = self._progress.add_task("pdfs", total=total)

    def advance(self, result: FileResult) -> None:
        if self._progress is not None and self._task is not None:
            self._progress.advance(self._task)
        if self.verbosity is Verbosity.VERBOSE:
            rel = result.file.relative_path
            if result.failure is not None:
                self._say(f"✖ {rel} — {result.failure.reason.label}")
            else:
                self._say(
                    f"✔ {rel} ({format_int(result.pages_total)} páginas, "
                    f"{len(result.matches)} encontradas)"
                )

    def finish(self) -> None:
        if self._progress is not None:
            self._progress.stop()
            self._progress = None

    # -- after processing --------------------------------------------------------------
    def dry_run_table(self, report: RunReport) -> None:
        """--dry-run: where the term appears; nothing was written."""
        if not report.matches:
            return
        pages: dict = {}
        for pdf_file, match in report.matches:
            pages.setdefault(pdf_file.relative_path, []).append(match.page_number)
        self._say("Onde o termo aparece (simulação: nenhum arquivo foi gravado):")
        for rel, nums in pages.items():
            label = "página" if len(nums) == 1 else "páginas"
            self._say(f"  {rel} → {label} {', '.join(map(str, nums))}")

    def summary(self, report: RunReport, *, skip_cloud: bool, dry_run: bool) -> None:
        say = self._say
        say(
            f"✔ {format_int(report.files_verified)} PDFs verificados · "
            f"{format_int(report.pages_verified)} páginas"
        )
        if report.cloud_files and not skip_cloud:
            say(
                f"✔ {format_int(report.cloud_files)} PDFs baixados do OneDrive "
                f"({format_bytes(report.cloud_bytes)})"
            )
        if report.matches:
            files_with_matches = len({fm[0].relative_path for fm in report.matches})
            say(
                f"✔ {format_int(len(report.matches))} páginas encontradas em "
                f"{format_int(files_with_matches)} PDFs"
            )
        else:
            say("✖ Nenhuma página encontrada")
        if report.pages_without_text:
            say(
                f"⚠ {format_int(report.pages_without_text)} páginas sem texto não foram "
                "verificadas (PDFs escaneados)"
            )
        if report.failures:
            say(f"⚠ {format_int(len(report.failures))} PDFs não verificados:")
            for failure in report.failures[:MAX_FAILURE_LINES]:
                say(f"    {failure.relative_path} — {failure.reason.label}")
            hidden = len(report.failures) - MAX_FAILURE_LINES
            if hidden > 0:
                say(f"    ... e mais {format_int(hidden)} (ver relatorio.csv ou o log)")
        if report.interrupted:
            say("⚠ Execução interrompida pelo usuário")
        if not dry_run and report.output_run_dir is not None:
            say(f"→ Resultado em: {report.output_run_dir}")


__all__ = ["ConsoleUI", "RunAccumulator", "format_bytes", "format_int"]
