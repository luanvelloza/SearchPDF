"""Consumer filter: writes the new PDFs. The only place that writes PDFs (ARQUITETURA §7)."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

import pypdfium2 as pdfium

from spdf.export.naming import candidates, output_file_name, run_dir_name, sanitize_term
from spdf.shared import (
    ExportResult,
    ExtractOptions,
    FailureReason,
    FileFailure,
    FileResult,
    InputGuard,
    MatchKind,
    source_sort_key,
    to_extended,
)


APPROX_DIR = "aproximados"  # subfolder of the run folder for approximate pages (003)


class Exporter:
    """Copies the matching pages of each source PDF into new PDFs in one run folder."""

    def __init__(self, options: ExtractOptions, guard: InputGuard) -> None:
        self._options = options
        self._guard = guard
        self._term = sanitize_term(options.target, options.mode)
        self.run_dir: Path | None = None
        self._approx_dir: Path | None = None
        self.failures: list[FileFailure] = []

    def export_all(self, results: Iterable[FileResult]) -> list[ExportResult]:
        """Export in source-path order, so " (2)" numbering is deterministic.

        A write error on one file is recorded in ``failures`` and does not stop the others.
        """
        exported: list[ExportResult] = []
        ordered = sorted(results, key=lambda r: source_sort_key(r.file.relative_path))
        for result in ordered:
            if result.failure is not None or not result.matches:
                continue
            try:
                exported.extend(self.export(result))
            except OSError as exc:
                self.failures.append(
                    FileFailure(result.file.relative_path, FailureReason.WRITE_ERROR, str(exc))
                )
        return exported

    def export(self, result: FileResult) -> list[ExportResult]:
        """Write the PDF(s) for one source file. Raises GuardViolation for unsafe targets."""
        if not result.matches:
            return []
        run_dir = self._ensure_run_dir()
        exact = [m.page_number for m in result.matches if m.kind is MatchKind.EXACT]
        approx = [m.page_number for m in result.matches if m.kind is MatchKind.APPROXIMATE]
        exported: list[ExportResult] = []
        with open(to_extended(result.file.path), "rb") as fh:
            src = pdfium.PdfDocument(fh)
            try:
                for pages, approximate in ((exact, False), (approx, True)):
                    if not pages:
                        continue
                    folder = self._ensure_approx_dir() if approximate else run_dir
                    groups = [[p] for p in pages] if self._options.per_page else [pages]
                    for group in groups:
                        name = output_file_name(
                            result.file.relative_path,
                            self._term,
                            page=group[0] if self._options.per_page else None,
                        )
                        path = self._write(src, group, folder / name)
                        exported.append(ExportResult(result.file.relative_path, tuple(group), path,
                                                     approximate))
            finally:
                src.close()
        return exported

    def _ensure_approx_dir(self) -> Path:
        """``<run folder>/aproximados``, created on the first approximate page (FR-010)."""
        if self._approx_dir is None:
            path = self._ensure_run_dir() / APPROX_DIR
            self._guard.check_write_target(path)
            os.makedirs(to_extended(path), exist_ok=True)
            self._approx_dir = path
        return self._approx_dir

    def _ensure_run_dir(self) -> Path:
        if self.run_dir is not None:
            return self.run_dir
        output_dir = self._options.output_dir
        self._guard.check_write_target(output_dir)
        os.makedirs(to_extended(output_dir), exist_ok=True)
        base = output_dir / run_dir_name(self._term, self._options.started_at)
        for candidate in candidates(base):
            self._guard.check_write_target(candidate)
            try:
                os.mkdir(to_extended(candidate))
            except FileExistsError:
                continue
            self.run_dir = candidate
            return candidate
        raise AssertionError("unreachable")

    def _write(self, src: pdfium.PdfDocument, pages: list[int], target: Path) -> Path:
        dst = pdfium.PdfDocument.new()
        try:
            dst.import_pages(src, [p - 1 for p in pages])
            for candidate in candidates(target):
                self._guard.check_write_target(candidate)
                try:
                    fo = open(to_extended(candidate), "xb")  # never overwrites
                except FileExistsError:
                    continue
                try:
                    with fo:
                        dst.save(fo)
                except BaseException:
                    os.remove(to_extended(candidate))  # no partial files left behind
                    raise
                return candidate
        finally:
            dst.close()
        raise AssertionError("unreachable")
