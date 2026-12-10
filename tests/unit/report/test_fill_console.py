"""Console of `spdf ocr fill` (contract: specs/011-ocr-command/contracts/cli-ocr.md, Saída)."""

import dataclasses
from datetime import timedelta
from pathlib import Path, PurePath

from spdf.report.fill_console import FillConsole
from spdf.report.fill_console import format_clock
from spdf.shared import (
    CacheStats,
    FailureReason,
    FileFailure,
    FillEstimate,
    FillReport,
    OcrPageFailure,
    Verbosity,
)

MB = 1024 ** 2
GB = 1024 ** 3

ESTIMATE = FillEstimate(files=1204, pages_total=64460, pages_to_read=4210, pages_stored=18950,
                        pages_redo=0, pages_not_needed=41300, bytes_estimated=int(9.4 * MB),
                        limit_bytes=GB, usage_bytes=48 * MB, fits=True, bytes_to_evict=0,
                        sample_pages=16, seconds_per_page=2.7, seconds_estimated=11400,
                        files_to_read=312)
CACHE = CacheStats(Path("c.sqlite3"), int(57.6 * MB), 23160, GB)


def _report(**changes) -> FillReport:
    base = FillReport(estimate=ESTIMATE, files_found=1204, elapsed=timedelta(hours=3, seconds=131),
                      cache_after=CACHE, engine="windows", pages_done=4210, pages_stored=18950)
    return dataclasses.replace(base, **changes)


def _out(capsys) -> str:
    return capsys.readouterr().out


def test_estimate_lines(capsys):
    ui = FillConsole(Verbosity.NORMAL)
    ui.estimate_lines(ESTIMATE, "windows", no_cache=False)
    ui.time_line(ESTIMATE)
    out = _out(capsys)
    assert ("ℹ 4.210 páginas para o OCR (windows) em 312 PDFs · 18.950 já guardadas · "
            "41.300 com texto") in out
    assert "ℹ Volume estimado: cerca de 9,4 MB · cabe no teto (1,0 GB)" in out
    assert "ℹ Tempo estimado: cerca de 3 h 10 min (amostra de 16 páginas: 2,7 s por página)" in out
    assert "texto antigo" not in out


def test_old_text_warning_and_no_cache(capsys):
    ui = FillConsole(Verbosity.NORMAL)
    estimate = dataclasses.replace(ESTIMATE, bytes_to_evict=120 * MB, pages_redo=18950,
                                   pages_stored=0)
    ui.estimate_lines(estimate, "windows", no_cache=True)
    out = _out(capsys)
    assert "⚠ Cerca de 120,0 MB de texto antigo (o usado há mais tempo) vai sair para caber o novo." in out
    assert "18.950 já guardadas serão refeitas" in out


def test_summary_with_the_validity_note(capsys):
    FillConsole(Verbosity.NORMAL).fill_summary(_report())
    out = _out(capsys)
    assert "✔ 4.210 páginas passaram pelo OCR (windows) e foram guardadas" in out
    assert "18.950 já estavam guardadas · 41.300 não precisavam de OCR" in out
    assert "1.204 PDFs verificados em 3:02:11" in out
    assert "Texto guardado: 57,6 MB de 1,0 GB" in out
    assert "ℹ O texto guardado vale enquanto o arquivo (caminho, tamanho e data)" in out
    assert "spdf ocr clear --ocr-engine windows" in out


def test_nothing_to_read(capsys):
    estimate = dataclasses.replace(ESTIMATE, pages_to_read=0, sample_pages=0,
                                   seconds_estimated=None, seconds_per_page=None)
    FillConsole(Verbosity.NORMAL).fill_summary(_report(estimate=estimate, pages_done=0))
    out = _out(capsys)
    assert "✔ Nenhuma página precisava de OCR: 41.300 com texto · 18.950 já guardadas" in out
    assert "Tempo estimado" not in out and "spdf ocr clear" not in out


def test_dry_run(capsys):
    FillConsole(Verbosity.NORMAL).fill_summary(_report(dry_run=True, pages_done=16))
    out = _out(capsys)
    assert ("Simulação: só as 16 páginas da amostra passaram pelo OCR (guardadas). Para "
            "preencher: rode sem --dry-run.") in out
    assert "passaram pelo OCR (windows)" not in out


def test_interruption_failures_and_cap_reached(capsys):
    report = _report(
        interrupted=True, evicted_from_run=12,
        ocr_failures=(OcrPageFailure(PurePath("a.pdf"), 3, "x"),),
        failures=(FileFailure(PurePath("b.pdf"), FailureReason.INTERRUPTED),
                  FileFailure(PurePath("c.pdf"), FailureReason.PASSWORD)))
    FillConsole(Verbosity.NORMAL).fill_summary(report)
    out = _out(capsys)
    assert ("⚠ Interrompido: o texto das páginas já lidas ficou guardado. Rode de novo para "
            "continuar.") in out
    assert "⚠ 1 páginas falharam no OCR (não guardadas; serão tentadas de novo):" in out
    assert "a.pdf p. 3 — falha no OCR" in out
    assert "⚠ 2 PDFs não verificados:" in out and "c.pdf — " in out
    assert ("⚠ O teto do cache foi atingido: 12 páginas deste preenchimento saíram (as usadas "
            "há mais tempo).") in out


def test_interrupted_in_the_survey(capsys):
    FillConsole(Verbosity.NORMAL).fill_summary(
        _report(interrupted=True, interrupted_in_survey=True, pages_done=0))
    out = _out(capsys)
    assert "⚠ Interrompido no levantamento: nenhuma página passou pelo OCR." in out
    assert "passaram pelo OCR (windows)" not in out


def test_no_pdf(capsys):
    FillConsole(Verbosity.NORMAL).fill_summary(_report(estimate=None, files_found=0))
    assert "✖ Nenhum PDF encontrado" in _out(capsys)


def test_quiet_has_no_estimate_and_a_minimal_summary(capsys):
    ui = FillConsole(Verbosity.QUIET)
    ui.estimate_lines(ESTIMATE, "windows", no_cache=False)
    ui.time_line(ESTIMATE)
    ui.fill_summary(_report(ocr_failures=(OcrPageFailure(PurePath("a.pdf"), 3, "x"),)))
    out = _out(capsys)
    assert "Volume estimado" not in out and "Tempo estimado" not in out
    assert "Texto guardado" not in out and "vale enquanto" not in out
    assert "✔ 4.210 páginas passaram pelo OCR (windows) e foram guardadas" in out
    assert "falharam no OCR" in out


def test_format_clock():
    assert format_clock(timedelta(seconds=75)) == "1:15"
    assert format_clock(timedelta(hours=3, minutes=2, seconds=11)) == "3:02:11"
