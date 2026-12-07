"""Consumer filter: console output and run aggregation (contracts/cli-extract.md, cli-ocr.md)."""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeRemainingColumn
from rich.table import Table
from rich.text import Text

from spdf.shared import (
    ExportResult,
    FileFailure,
    FileResult,
    ListIssue,
    ListIssueKind,
    Match,
    MatchKind,
    MatchMode,
    OcrPageFailure,
    PdfFile,
    RunReport,
    Verbosity,
    format_bytes,
    format_int,
    source_sort_key,
    strip_extended,
)

MAX_FAILURE_LINES = 10
BIG_RESULT = 200  # find: above this many rows, suggest --csv (007 FR-010)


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


_ISSUE_ORDER = {ListIssueKind.UNCONFIRMED: 0, ListIssueKind.INVALID: 1,
                ListIssueKind.DUPLICATE: 2, ListIssueKind.IGNORED: 3}
_MODE_SOURCES = {"list": "coluna modo", "default": "padrão"}


def _issue_key(issue: ListIssue) -> tuple:
    """By kind, then path, page and line (010 research R13)."""
    page = int(issue.page) if issue.page.isdigit() else 0
    return (_ISSUE_ORDER[issue.kind], issue.file.casefold(), page, issue.lines)


def lines_label(lines: tuple[int, ...]) -> str:
    numbers = [str(n) for n in lines]
    if len(numbers) == 1:
        return f"linha {numbers[0]}"
    return "linhas " + ", ".join(numbers[:-1]) + " e " + numbers[-1]


class RunAccumulator:
    """Collects FileResults, failures and exports and builds the RunReport."""

    def __init__(self) -> None:
        self.files_found = 0
        self.cloud_files = 0
        self.cloud_bytes = 0
        self.interrupted = False
        self.ocr_engine: str | None = None
        self.ocr_from_config = False
        self.fuzzy = False
        self.fuzzy_skipped: str | None = None
        self.fuzzy_from_config = False
        self.files_only = False
        # extract --from-csv (010)
        self.list_path: Path | None = None
        self.list_rows = 0
        self.list_mode: MatchMode | None = None
        self.list_mode_source: str | None = None
        self.pages_requested = 0
        self.list_issues: list[ListIssue] = []
        self._verified = 0
        self._pages = 0
        self._without_text = 0
        self._pages_ocr = 0
        self._pages_ocr_cached = 0
        self._matches: list[tuple[PdfFile, Match]] = []
        self._failures: list[FileFailure] = []
        self._ocr_failures: list[OcrPageFailure] = []
        self._exports: list[ExportResult] = []

    def add_result(self, result: FileResult) -> None:
        if result.failure is not None:
            self._failures.append(result.failure)
            return
        self._verified += 1
        self._pages += result.pages_total
        self._without_text += result.pages_without_text
        self._pages_ocr += result.pages_ocr
        self._pages_ocr_cached += result.pages_ocr_cached
        self._ocr_failures.extend(result.ocr_failures)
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
        ocr_failures = sorted(self._ocr_failures,
                              key=lambda f: (source_sort_key(f.relative_path), f.page_number))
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
            pages_ocr=self._pages_ocr,
            pages_ocr_cached=self._pages_ocr_cached,
            ocr_failures=tuple(ocr_failures),
            ocr_engine=self.ocr_engine,
            ocr_from_config=self.ocr_from_config,
            fuzzy=self.fuzzy,
            fuzzy_skipped=self.fuzzy_skipped,
            fuzzy_from_config=self.fuzzy_from_config,
            files_only=self.files_only,
            list_path=self.list_path,
            list_rows=self.list_rows,
            list_mode=self.list_mode,
            list_mode_source=self.list_mode_source,
            pages_requested=self.pages_requested,
            list_issues=tuple(sorted(self.list_issues, key=_issue_key)),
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
        self.show_found = False   # find: live count of what was found (007 FR-006a)
        self.files_only = False   # find --files-only: count PDFs
        self._found_pages = 0
        self._found_files = 0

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
        columns = [TextColumn("Verificando PDFs"), BarColumn(), MofNCompleteColumn()]
        if self.show_found:
            columns.append(TextColumn("· {task.fields[found]}"))
        self._progress = Progress(*columns, TimeRemainingColumn(), console=self.err, transient=True)
        self._progress.start()
        self._task = self._progress.add_task("pdfs", total=total, found=self.found_text())

    def advance(self, result: FileResult) -> None:
        if self.show_found:
            self.count_found(result)
        if self._progress is not None and self._task is not None:
            self._progress.update(self._task, advance=1, found=self.found_text())
        if self.verbosity is Verbosity.VERBOSE:
            rel = result.file.relative_path
            if result.failure is not None:
                self._say(f"✖ {rel} — {result.failure.reason.label}")
            else:
                ocr = f", {result.pages_ocr} via OCR" if result.pages_ocr else ""
                self._say(
                    f"✔ {rel} ({format_int(result.pages_total)} páginas, "
                    f"{len(result.matches)} encontradas{ocr})"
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
            label = str(match.page_number)
            if match.kind is MatchKind.APPROXIMATE:  # 003: approximate pages marked
                label += f" (aprox. {match.similarity}%)"
            pages.setdefault(pdf_file.relative_path, []).append(label)
        self._say("Onde o termo aparece (simulação: nenhum arquivo foi gravado):")
        for rel, labels in pages.items():
            word = "página" if len(labels) == 1 else "páginas"
            self._say(f"  {rel} → {word} {', '.join(labels)}")

    def _fuzzy_lines(self, report: RunReport, hint: str = "revisar em aproximados\\") -> None:
        """With fuzzy search: exact and approximate counted apart (003, cli-fuzzy.md)."""
        exact = [(f, m) for f, m in report.matches if m.kind is MatchKind.EXACT]
        approx = [(f, m) for f, m in report.matches if m.kind is MatchKind.APPROXIMATE]
        if exact:
            via_ocr = sum(1 for _, m in exact if m.via_ocr)
            suffix = f" ({format_int(via_ocr)} via OCR)" if via_ocr else ""
            files = len({f.relative_path for f, _ in exact})
            self._say(f"✔ {format_int(len(exact))} páginas exatas em {format_int(files)} PDFs{suffix}")
        else:
            self._say("✖ Nenhuma página exata")
        if approx:
            files = len({f.relative_path for f, _ in approx})
            self._say(f"⚠ {format_int(len(approx))} páginas aproximadas em {format_int(files)} PDFs, "
                      f"{hint}")

    def _head_lines(self, report: RunReport, skip_cloud: bool) -> None:
        """First lines of every summary: verified, OneDrive, OCR and configuration notes."""
        say = self._say
        if report.list_path is not None:  # extract --from-csv (010 contract)
            mode = report.list_mode.list_name if report.list_mode else "tolerante"
            source = _MODE_SOURCES.get(report.list_mode_source or "",
                                       f"opção --{'regex' if mode == 'regex' else 'exact'}")
            say(f"ℹ Lista: {report.list_path} · {format_int(report.list_rows)} linhas · "
                f"modo {mode} ({source})")
            via_ocr = f" ({format_int(report.pages_ocr)} via OCR)" if report.pages_ocr else ""
            say(f"✔ {format_int(report.files_verified)} PDFs verificados · "
                f"{format_int(report.pages_verified)} páginas reconferidas{via_ocr}")
        else:
            say(
                f"✔ {format_int(report.files_verified)} PDFs verificados · "
                f"{format_int(report.pages_verified)} páginas"
            )
        if report.cloud_files and not skip_cloud:
            say(
                f"✔ {format_int(report.cloud_files)} PDFs baixados do OneDrive "
                f"({format_bytes(report.cloud_bytes)})"
            )
        if report.ocr_engine is not None:
            if report.ocr_from_config:
                say("ℹ OCR ligado pela configuração (ocr.enabled). Para desligar nesta busca: --no-ocr")
            say(
                f"✔ {format_int(report.pages_ocr)} páginas passaram pelo OCR ({report.ocr_engine}) · "
                f"{format_int(report.pages_ocr_cached)} reaproveitadas do cache"
            )
        if report.fuzzy_from_config:
            say("ℹ Busca aproximada ligada pela configuração (fuzzy.enabled). "
                "Para desligar nesta busca: --no-fuzzy")
        if report.fuzzy_skipped in ("exact", "regex"):
            say(f"ℹ Busca aproximada desligada nesta busca: não combina com --{report.fuzzy_skipped}")
        if report.fuzzy_skipped == "short_term":
            say("ℹ Busca aproximada não se aplica a termos com menos de 3 letras")

    def _found_lines(self, report: RunReport, approx_hint: str) -> None:
        approximate = any(m.kind is MatchKind.APPROXIMATE for _, m in report.matches)
        if report.fuzzy or approximate:  # extract --from-csv: rows marked aproximado (010)
            self._fuzzy_lines(report, approx_hint)
        elif report.matches:
            files_with_matches = len({fm[0].relative_path for fm in report.matches})
            via_ocr = sum(1 for _, m in report.matches if m.via_ocr)
            suffix = f" ({format_int(via_ocr)} via OCR)" if via_ocr else ""
            self._say(
                f"✔ {format_int(len(report.matches))} páginas encontradas em "
                f"{format_int(files_with_matches)} PDFs{suffix}"
            )
        else:
            self._say("✖ Nenhuma página encontrada")

    def _tail_lines(self, report: RunReport, details: str) -> None:
        """Pages without text, OCR failures, unverified files, interruption (constitution III)."""
        say = self._say
        if report.pages_without_text and report.ocr_engine is None:
            say(
                f"⚠ {format_int(report.pages_without_text)} páginas sem texto não foram "
                "verificadas (PDFs escaneados). Use --ocr para incluí-las."
            )
        if report.ocr_failures:
            say(f"⚠ {format_int(len(report.ocr_failures))} páginas com falha no OCR:")
            for failure in report.ocr_failures[:MAX_FAILURE_LINES]:
                say(f"    {failure.relative_path} p. {failure.page_number} — falha no OCR")
            hidden = len(report.ocr_failures) - MAX_FAILURE_LINES
            if hidden > 0:
                say(f"    ... e mais {format_int(hidden)} ({details})")
        if report.failures:
            say(f"⚠ {format_int(len(report.failures))} PDFs não verificados:")
            for failure in report.failures[:MAX_FAILURE_LINES]:
                say(f"    {failure.relative_path} — {failure.reason.label}")
            hidden = len(report.failures) - MAX_FAILURE_LINES
            if hidden > 0:
                say(f"    ... e mais {format_int(hidden)} ({details})")
        if report.interrupted:
            say("⚠ Execução interrompida pelo usuário")

    def _list_lines(self, report: RunReport) -> None:
        """extract --from-csv: pages that no longer match, invalid, repeated and ignored rows
        (010 contract, constitution III)."""
        say = self._say
        by_kind: dict[ListIssueKind, list[ListIssue]] = {}
        for issue in report.list_issues:
            by_kind.setdefault(issue.kind, []).append(issue)

        def block(issues: list[ListIssue], title: str, render) -> None:
            say(title)
            for issue in issues[:MAX_FAILURE_LINES]:
                say(f"    {render(issue)}")
            hidden = len(issues) - MAX_FAILURE_LINES
            if hidden > 0:
                say(f"    ... e mais {format_int(hidden)} (ver relatorio.csv ou o log)")

        unconfirmed = by_kind.get(ListIssueKind.UNCONFIRMED, [])
        if unconfirmed:
            block(unconfirmed,
                  f"⚠ {format_int(len(unconfirmed))} páginas não conferem mais com a lista "
                  "(não extraídas):",
                  lambda i: (f"{i.file} p. {i.page}" if i.page else i.file)
                  + f" — {i.detail} ({lines_label(i.lines)})")
        invalid = by_kind.get(ListIssueKind.INVALID, [])
        if invalid:
            block(invalid, f"⚠ {format_int(len(invalid))} linhas inválidas puladas:",
                  lambda i: f"{lines_label(i.lines)}: {i.file or '(sem arquivo)'} — {i.detail}")
        duplicate = by_kind.get(ListIssueKind.DUPLICATE, [])
        if duplicate:
            numbers = sorted(n for i in duplicate for n in i.lines)
            shown = ", ".join(str(n) for n in numbers[:MAX_FAILURE_LINES])
            more = ", ..." if len(numbers) > MAX_FAILURE_LINES else ""
            say(f"ℹ {format_int(len(duplicate))} linhas repetidas consideradas uma vez "
                f"(linhas {shown}{more})")
        ignored = by_kind.get(ListIssueKind.IGNORED, [])
        if ignored:
            say(f"ℹ {format_int(len(ignored))} linhas não verificadas pelo find ignoradas. "
                "Para conferir esses PDFs, rode o find de novo.")

    def summary(self, report: RunReport, *, skip_cloud: bool, dry_run: bool) -> None:
        self._head_lines(report, skip_cloud)
        if report.list_path is not None and not report.matches:
            self._say("✖ Nenhuma página para extrair")
        else:
            self._found_lines(report, "revisar em aproximados\\")
        if report.list_path is not None:
            self._list_lines(report)
        self._tail_lines(report, "ver relatorio.csv ou o log")
        if not dry_run and report.output_run_dir is not None:
            self._say(f"→ Resultado em: {report.output_run_dir}")

    # -- spdf find (007) ------------------------------------------------------------------
    def count_found(self, result: FileResult) -> None:
        if result.matches:
            self._found_files += 1
            self._found_pages += len(result.matches)

    def found_text(self) -> str:
        if self.files_only:
            return f"{format_int(self._found_files)} PDFs até agora"
        return (f"{format_int(self._found_pages)} páginas em {format_int(self._found_files)} "
                "PDFs até agora")

    def find_table(self, report: RunReport, term: str, input_dir: Path) -> None:
        """One row per page found (per PDF with --files-only), sorted (007 contracts)."""
        if not report.matches:
            return
        approx_style = "yellow"
        table = Table(title=f"Termo: {term} · {input_dir}", title_justify="left")
        table.add_column("Arquivo", overflow="fold")
        table.add_column("1ª página" if report.files_only else "Página", justify="right")
        if report.fuzzy:
            table.add_column("Tipo")
            table.add_column("Similaridade", justify="right")
        has_ocr = any(m.via_ocr for _, m in report.matches)
        if has_ocr:
            table.add_column("OCR", justify="center")
        rows = sorted(report.matches,
                      key=lambda fm: (source_sort_key(fm[0].relative_path), fm[1].page_number))
        for pdf_file, match in rows:
            path = strip_extended(pdf_file.path)
            cells: list = [Text(path, style=f"link {Path(path).as_uri()}"), str(match.page_number)]
            if report.fuzzy:
                cells += [match.kind.value, f"{match.similarity}%"]
            if has_ocr:
                cells.append("✓" if match.via_ocr else "")
            approximate = match.kind is MatchKind.APPROXIMATE
            table.add_row(*cells, style=approx_style if approximate else None)
        self.out.print(table)

    def find_summary(self, report: RunReport, *, skip_cloud: bool = False) -> None:
        self._head_lines(report, skip_cloud)
        if report.files_only and report.matches:
            files = len({f.relative_path for f, _ in report.matches})
            self._say(f"✔ {format_int(files)} PDFs com o termo")
        else:
            self._found_lines(report, "revisar")
        self._tail_lines(report, "ver a lista com --csv ou o log")
        rows = len(report.matches)
        if report.csv_path is not None:
            self._say(f"→ Lista gravada em: {report.csv_path}")
        elif report.csv_error is not None:
            self._say(f"✖ A lista não foi gravada ({report.csv_error}). "
                      "O resultado está na tabela acima.")
        elif rows > BIG_RESULT:
            self._say(f"ℹ {format_int(rows)} linhas: para trabalhar com a lista, use --csv ARQUIVO")

__all__ = ["ConsoleUI", "RunAccumulator", "format_bytes", "format_int"]
