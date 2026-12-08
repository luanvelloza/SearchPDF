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
    # SC-003 (002): without --ocr, at most 5% slower than 0.2.0 (reference from the 001
    # validation on this machine: ~5,600 pages/s with 14 processes).
    reference = 5_600
    ratio = parallel / reference
    print(f"Sem --ocr vs referência 0.2.0: {ratio:.0%}"
          + ("" if ratio >= 0.95 else "  ⚠ abaixo de 95% (verificar)"))


@pytest.mark.benchmark
def test_pages_per_second_with_fuzzy(tmp_path: Path):
    """003: SC-005 (1 million pages in <= 30 min with --fuzzy) and the cost of --fuzzy over the
    same run without it (SC-004 is the 0.2.0 reference above, since no-fuzzy runs never load
    rapidfuzz)."""
    base = make_text_pdf(
        tmp_path / "RH" / "folha_000.pdf",
        [maria(i) if i % 250 == 0 else filler(i) + ["linha extra de conteúdo " * 4] * 25
         for i in range(1, PAGES + 1)],
    )
    workers = os.cpu_count() or 1
    for i in range(1, workers):
        shutil.copy(base, base.with_name(f"folha_{i:03d}.pdf"))
    rates = {}
    for fuzzy in (False, True):
        options = ExtractOptions(
            target="maria jose da silva", input_dir=tmp_path / "RH", output_dir=tmp_path / "s",
            started_at=datetime.now(), workers=workers, verbosity=Verbosity.QUIET, dry_run=True,
            fuzzy=fuzzy,
        )
        t0 = time.perf_counter()
        report = run_extract(options)
        rates[fuzzy] = report.pages_verified / (time.perf_counter() - t0)
        assert len(report.matches) == workers * (PAGES // 250)  # exact pages only
    print()
    print(f"sem --fuzzy: {rates[False]:,.0f} páginas/s · com --fuzzy: {rates[True]:,.0f} páginas/s "
          f"({rates[True] / rates[False]:.0%})")
    minutes = 1_000_000 / rates[True] / 60
    print(f"Projeção com --fuzzy para 1.000.000 de páginas: {minutes:.1f} min (SC-005: ≤ 30 min)")
    assert minutes <= 30


@pytest.mark.benchmark
def test_find_full_and_files_only(tmp_path: Path):
    """007: SC-002 (find over 1 million pages in <= 30 min) and SC-003 (--files-only at least
    3x faster when the term is near the start of each PDF)."""
    from spdf.search import run_find
    from spdf.shared import FindOptions

    base = make_text_pdf(
        tmp_path / "RH" / "folha_000.pdf",
        [maria(i) if i in (1, 500) else filler(i) + ["linha extra de conteúdo " * 4] * 25
         for i in range(1, PAGES + 1)],
    )
    workers = os.cpu_count() or 1
    for i in range(1, workers):
        shutil.copy(base, base.with_name(f"folha_{i:03d}.pdf"))
    seconds = {}
    for files_only in (False, True):
        options = FindOptions(target="maria jose", input_dir=tmp_path / "RH", workers=workers,
                              verbosity=Verbosity.QUIET, files_only=files_only)
        t0 = time.perf_counter()
        report = run_find(options)
        seconds[files_only] = time.perf_counter() - t0
        assert len(report.matches) == workers * (1 if files_only else 2)
    rate = workers * PAGES / seconds[False]
    speedup = seconds[False] / seconds[True]
    print()
    print(f"find completo: {rate:,.0f} páginas/s · projeção para 1.000.000 de páginas: "
          f"{1_000_000 / rate / 60:.1f} min (SC-002: ≤ 30 min)")
    print(f"--files-only: {speedup:.1f}× mais rápido (SC-003: ≥ 3×)")
    assert 1_000_000 / rate / 60 <= 30
    assert speedup >= 3


class _PeakMemory:
    """Samples the RSS of this process and its children (SC-004)."""

    def __init__(self) -> None:
        import threading

        import psutil

        self._proc = psutil.Process()
        self.peak = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        import psutil

        while not self._stop.is_set():
            total = 0
            for p in [self._proc, *self._proc.children(recursive=True)]:
                try:
                    total += p.memory_info().rss
                except psutil.Error:
                    pass
            self.peak = max(self.peak, total)
            self._stop.wait(0.05)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()


@pytest.mark.benchmark
def test_ocr_throughput_cache_and_memory(tmp_path: Path):
    from spdf.extraction import engine_statuses
    from tests.pdf_factory import make_scanned_pdf, scanned_receipt

    for i in range(4):
        make_scanned_pdf(tmp_path / "RH" / f"ponto_{i}.pdf", [scanned_receipt()] * 5)
    pages = 20
    common = dict(target="maria jose", input_dir=tmp_path / "RH", output_dir=tmp_path / "saida",
                  started_at=datetime.now(), workers=os.cpu_count() or 1,
                  verbosity=Verbosity.QUIET, dry_run=True)
    # Fixed cost (process pool, reading the PDFs) exists with or without OCR: measure it apart
    # so SC-002 compares the OCR part only.
    t0 = time.perf_counter()
    run_extract(ExtractOptions(**common))
    base_s = time.perf_counter() - t0
    for status in [s for s in engine_statuses() if s.ready]:
        os.environ["SPDF_CACHE_DIR"] = str(tmp_path / f"cache-{status.name}")
        options = ExtractOptions(**common, ocr=True, ocr_engine=status.name)
        with _PeakMemory() as mem:
            t0 = time.perf_counter()
            first = run_extract(options)
            first_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        second = run_extract(options)
        second_s = time.perf_counter() - t0
        assert first.pages_ocr == pages and second.pages_ocr_cached == pages
        ocr_first, ocr_second = max(first_s - base_s, 1e-3), max(second_s - base_s, 1e-3)
        print(f"\n{status.name}: 1ª passada {pages / first_s:.1f} páginas/s; 2ª (cache) {second_s:.2f} s "
              f"(total {first_s / second_s:.0f}×; parte de OCR {ocr_first / ocr_second:.0f}× — "
              f"SC-002: ≥ 10×); pico de memória {mem.peak / 2**30:.2f} GB (SC-004: < 8 GB)")


@pytest.mark.benchmark
def test_from_csv_list_of_1000_pages(tmp_path: Path):
    """010 SC-002: a find list of 1,000 pages in PDFs of 500 pages is extracted in <= 1 min,
    reading only the listed pages."""
    from spdf.search import build_list_plan, read_list, run_extract_list

    big = 500
    base = make_text_pdf(
        tmp_path / "RH" / "folha_000.pdf",
        [maria(i) + ["linha extra de conteúdo " * 4] * 25 for i in range(1, big + 1)],
    )
    for i in range(1, 4):
        shutil.copy(base, base.with_name(f"folha_{i:03d}.pdf"))
    rows = ["termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"]
    for pdf in sorted((tmp_path / "RH").glob("*.pdf")):
        rows += [f"maria jose;{pdf};{page};exato;100%;não;ok;tolerante"
                 for page in range(1, big + 1, 2)]  # 250 pages of each PDF
    lista = tmp_path / "lista.csv"
    lista.write_text("\r\n".join([*rows, ""]), encoding="utf-8-sig")

    t0 = time.perf_counter()
    plan = build_list_plan(read_list(lista))
    options = ExtractOptions(
        target=plan.term, input_dir=tmp_path, output_dir=tmp_path / "saida",
        started_at=datetime.now(), workers=os.cpu_count() or 1, verbosity=Verbosity.QUIET,
        from_csv=lista, mode_source=plan.mode_source,
    )
    report = run_extract_list(options, plan)
    elapsed = time.perf_counter() - t0

    print(f"\nLista de 1.000 páginas (4 PDFs de {big} páginas): {elapsed:.1f} s")
    assert report.pages_verified == 1000 and len(report.matches) == 1000
    assert report.exit_code() == 0
    assert elapsed <= 60


@pytest.mark.benchmark
def test_fill_with_nothing_to_read_vs_find(tmp_path: Path, monkeypatch):
    """011 SC-002: a second `spdf ocr fill` (only the survey) takes at most twice a `find`
    without OCR on the same tree."""
    import spdf.search.pipeline_common as common
    import spdf.search.worker as worker
    from spdf.search import run_find, run_fill
    from spdf.shared import FillOptions, FindOptions
    from tests.fake_ocr import FakeEngine
    from tests.pdf_factory import make_scanned_pdf, scanned_receipt

    base = make_text_pdf(tmp_path / "RH" / "folha_000.pdf",
                         [filler(i) + ["linha extra de conteúdo " * 4] * 25
                          for i in range(1, PAGES + 1)])
    workers = os.cpu_count() or 1
    for i in range(1, workers):
        shutil.copy(base, base.with_name(f"folha_{i:03d}.pdf"))
    make_scanned_pdf(tmp_path / "RH" / "escaneado.pdf", [scanned_receipt()] * 10)
    fake = FakeEngine()
    monkeypatch.setattr(worker, "_engine", lambda name: fake)
    monkeypatch.setattr(common, "validate_ocr", lambda options: options.workers)
    fill = FillOptions(input_dir=tmp_path / "RH", workers=1, ocr_engine="fake",
                       verbosity=Verbosity.QUIET)
    assert run_fill(fill).pages_done == 10                     # first fill: one process
    fill = FillOptions(input_dir=tmp_path / "RH", workers=workers, ocr_engine="fake",
                       verbosity=Verbosity.QUIET)
    find = FindOptions(target="zzqqxx", input_dir=tmp_path / "RH", workers=workers,
                       verbosity=Verbosity.QUIET)
    t0 = time.perf_counter()
    report = run_fill(fill)
    fill_seconds = time.perf_counter() - t0
    assert report.pages_done == 0 and report.estimate.pages_stored == 10
    t0 = time.perf_counter()
    run_find(find)
    find_seconds = time.perf_counter() - t0
    ratio = fill_seconds / find_seconds
    print(f"\nfill sem nada a ler: {fill_seconds:.2f} s · find sem OCR: {find_seconds:.2f} s · "
          f"{ratio:.2f}x ({workers * PAGES + 10:,} páginas)")
    assert ratio <= 2, "SC-002: o fill sem nada a ler passou do dobro do find"
