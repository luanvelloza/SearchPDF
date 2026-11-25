"""Throughput measurement (research R2). Not run by default: pytest -m benchmark -s"""

import os
import shutil
import time
from datetime import datetime
from pathlib import Path, PurePath

import pytest

from spdf.search import run_extract
from spdf.search.worker import process_file
from spdf.shared import ExtractOptions, MatchMode, PdfFile, Verbosity
from tests.pdf_factory import filler, maria, make_text_pdf

PAGES = 1000


@pytest.mark.benchmark
def test_pages_per_second(tmp_path: Path):
    base = make_text_pdf(
        tmp_path / "RH" / "folha_000.pdf",
        [maria(i) if i % 250 == 0 else filler(i) + ["linha extra de conteúdo " * 4] * 25
         for i in range(1, PAGES + 1)],
    )
    pdf = PdfFile(base, PurePath(base.name), base.stat().st_size)

    t0 = time.perf_counter()
    result = process_file(pdf, MatchMode.NORMALIZED, "maria jose")
    single = PAGES / (time.perf_counter() - t0)
    assert len(result.matches) == PAGES // 250

    workers = os.cpu_count() or 1
    for i in range(1, workers):
        shutil.copy(base, base.with_name(f"folha_{i:03d}.pdf"))
    options = ExtractOptions(
        target="maria jose", input_dir=tmp_path / "RH", output_dir=tmp_path / "saida",
        started_at=datetime.now(), workers=workers, verbosity=Verbosity.QUIET, dry_run=True,
    )
    t0 = time.perf_counter()
    report = run_extract(options)
    parallel = report.pages_verified / (time.perf_counter() - t0)

    print(f"\n1 processo: {single:,.0f} páginas/s")
    print(f"{workers} processos: {parallel:,.0f} páginas/s "
          f"({report.pages_verified:,} páginas em {report.files_verified} PDFs)")
    print(f"Projeção para 1.000.000 de páginas: {1_000_000 / parallel / 60:.1f} min")
