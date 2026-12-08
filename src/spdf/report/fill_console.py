"""What the user sees while `spdf ocr fill` runs (contract: specs/011-ocr-command/contracts/cli-ocr.md).

Survey bar (the one of extract), the estimate lines, a bar per page with the time left
(research R7) and the summary.
"""

from __future__ import annotations

from datetime import timedelta

from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeRemainingColumn

from spdf.report.console import MAX_FAILURE_LINES, ConsoleUI
from spdf.shared import (
    FillEstimate,
    FillFileResult,
    FillReport,
    SurveyResult,
    Verbosity,
    format_bytes,
    format_duration,
    format_int,
)

VALIDITY_NOTE = ("ℹ O texto guardado vale enquanto o arquivo (caminho, tamanho e data), o motor, "
                 "o DPI e a\n  orientação não mudarem. Para refazer depois de atualizar um motor:")


def format_clock(elapsed: timedelta) -> str:
    """H:MM:SS (or M:SS under one hour)."""
    seconds = int(elapsed.total_seconds())
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


def _decimal(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


class FillConsole(ConsoleUI):
    """Console of `spdf ocr fill`; the survey bar and the OneDrive notice are the extract ones."""

    @property
    def quiet(self) -> bool:
        return self.verbosity is Verbosity.QUIET

    # -- survey ---------------------------------------------------------------------------
    def survey_advance(self, result: SurveyResult) -> None:
        if self._progress is not None and self._task is not None:
            self._progress.update(self._task, advance=1, found="")

    # -- estimate (before any OCR) --------------------------------------------------------
    def estimate_lines(self, estimate: FillEstimate, engine: str, no_cache: bool) -> None:
        if self.quiet or estimate.pages_to_read == 0:
            return
        stored = (f"{format_int(estimate.pages_redo)} já guardadas serão refeitas" if no_cache
                  else f"{format_int(estimate.pages_stored)} já guardadas")
        self._say(f"ℹ {format_int(estimate.pages_to_read)} páginas para o OCR ({engine}) em "
                  f"{format_int(estimate.files_to_read)} PDFs · {stored} · "
                  f"{format_int(estimate.pages_not_needed)} com texto")
        fits = "cabe no teto" if estimate.fits else "não cabe no teto"
        self._say(f"ℹ Volume estimado: cerca de {format_bytes(estimate.bytes_estimated)} · "
                  f"{fits} ({format_bytes(estimate.limit_bytes)})")
        if estimate.fits and estimate.bytes_to_evict:
            self._say(f"⚠ Cerca de {format_bytes(estimate.bytes_to_evict)} de texto antigo "
                      "(o usado há mais tempo) vai sair para caber o novo.")

    def time_line(self, estimate: FillEstimate) -> None:
        if self.quiet:
            return
        if estimate.seconds_estimated is None or estimate.seconds_per_page is None:
            self._say("ℹ Tempo estimado: não foi possível medir (nenhuma página da amostra foi "
                      "lida)")
            return
        self._say(f"ℹ Tempo estimado: {format_duration(estimate.seconds_estimated)} (amostra de "
                  f"{format_int(estimate.sample_pages)} páginas: "
                  f"{_decimal(estimate.seconds_per_page)} s por página)")

    # -- OCR (sample and fill) ------------------------------------------------------------
    def start_pages(self, total: int, label: str = "Passando o OCR") -> None:
        if self.verbosity is not Verbosity.NORMAL or not self.err.is_terminal or total == 0:
            return
        self._progress = Progress(TextColumn(label), BarColumn(), MofNCompleteColumn(),
                                  TextColumn("páginas · restam"), TimeRemainingColumn(),
                                  console=self.err, transient=True)
        self._progress.start()
        self._task = self._progress.add_task("pages", total=total)

    def pages_advance(self, result: FillFileResult, pages: int) -> None:
        if self._progress is not None and self._task is not None:
            self._progress.update(self._task, advance=pages)
        if self.verbosity is Verbosity.VERBOSE:
            rel = result.file.relative_path
            if result.failure is not None:
                self._say(f"✖ {rel} — {result.failure.reason.label}")
            else:
                stored = (f", {format_int(result.pages_stored)} já guardadas"
                          if result.pages_stored else "")
                failed = (f", {format_int(len(result.ocr_failures))} com falha"
                          if result.ocr_failures else "")
                self._say(f"✔ {rel} ({format_int(result.pages_done)} páginas lidas pelo OCR"
                          f"{stored}{failed})")

    # -- summary --------------------------------------------------------------------------
    def fill_summary(self, report: FillReport, *, skip_cloud: bool = False) -> None:
        say = self._say
        est = report.estimate
        if report.files_found == 0 or est is None:
            say("✖ Nenhum PDF encontrado")
            self._fill_tail(report)
            return
        if report.cloud_files and not skip_cloud and not self.quiet:
            say(f"✔ {format_int(report.cloud_files)} PDFs baixados do OneDrive "
                f"({format_bytes(report.cloud_bytes)})")
        if report.interrupted_in_survey:
            say("⚠ Interrompido no levantamento: nenhuma página passou pelo OCR.")
            say(f"  {format_int(est.files)} PDFs verificados · {format_int(est.pages_to_read)} "
                f"páginas precisariam de OCR · {format_int(est.pages_stored)} já guardadas")
            self._fill_tail(report)
            return
        if report.dry_run:
            say(f"Simulação: só as {format_int(report.pages_done)} páginas da amostra passaram "
                "pelo OCR (guardadas). Para preencher: rode sem --dry-run.")
        elif est.pages_to_read == 0:
            say(f"✔ Nenhuma página precisava de OCR: {format_int(est.pages_not_needed)} com "
                f"texto · {format_int(report.pages_stored)} já guardadas")
        else:
            if report.interrupted:
                say("⚠ Interrompido: o texto das páginas já lidas ficou guardado. Rode de novo "
                    "para continuar.")
            say(f"✔ {format_int(report.pages_done)} páginas passaram pelo OCR ({report.engine}) "
                "e foram guardadas")
            if not self.quiet:
                say(f"  {format_int(report.pages_stored)} já estavam guardadas · "
                    f"{format_int(est.pages_not_needed)} não precisavam de OCR")
        if not self.quiet:
            say(f"  {format_int(est.files)} PDFs verificados em {format_clock(report.elapsed)}")
            stats = report.cache_after
            say(f"Texto guardado: {format_bytes(stats.size_bytes)} de "
                f"{format_bytes(stats.limit_bytes)}")
        if report.evicted_from_run:
            say(f"⚠ O teto do cache foi atingido: {format_int(report.evicted_from_run)} páginas "
                "deste preenchimento saíram (as usadas há mais tempo).")
        self._fill_tail(report)
        if report.pages_done and not report.dry_run and not self.quiet:
            say(VALIDITY_NOTE)
            say(f"  spdf ocr clear --ocr-engine {report.engine}")

    def _fill_tail(self, report: FillReport) -> None:
        """OCR failures and unverified PDFs (principle III), as in extract."""
        say = self._say
        details = "ver o --log"
        if report.ocr_failures:
            say(f"⚠ {format_int(len(report.ocr_failures))} páginas falharam no OCR (não "
                "guardadas; serão tentadas de novo):")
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


__all__ = ["FillConsole", "format_clock"]
