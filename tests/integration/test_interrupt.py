"""Ctrl+C behavior (spec edge case, quickstart Q7): collected results are still exported,
pending files are reported as interrupted and the exit code is 3."""

from datetime import datetime

import spdf.search.pipeline_common as pipeline  # process_file is called from here (007)
from spdf.search import run_extract
from spdf.shared import ExtractOptions, FailureReason, Verbosity
from tests.conftest import run_dirs


def test_interruption_exports_what_was_found(clean_tree, tmp_path, monkeypatch):
    real = pipeline.process_file
    calls = {"n": 0}

    def interrupt_on_second(pdf_file, *args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(pdf_file, *args)

    monkeypatch.setattr(pipeline, "process_file", interrupt_on_second)
    options = ExtractOptions(
        target="maria jose", input_dir=clean_tree.root, output_dir=tmp_path / "saida",
        started_at=datetime(2026, 11, 25, 9, 30), workers=1, verbosity=Verbosity.QUIET,
    )
    report = run_extract(options)

    assert report.interrupted
    assert report.exit_code() == 3
    interrupted = [f for f in report.failures if f.reason is FailureReason.INTERRUPTED]
    assert len(interrupted) == 2  # 3 files: 1 done, 2 pending
    [run] = run_dirs(tmp_path / "saida")
    assert [p.name for p in run.glob("*.pdf")] == ["folha-maria-jose.pdf"]
    csv_text = (run / "relatorio.csv").read_text(encoding="utf-8-sig")
    assert csv_text.count("não verificado: execução interrompida") == 2
