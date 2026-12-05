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


def test_interruption_of_a_list_exports_what_was_found(clean_tree, tmp_path, monkeypatch):
    """extract --from-csv (010): same behavior as extract when Ctrl+C is pressed."""
    import spdf.search.worker as worker
    from spdf.search import build_list_plan, read_list, run_extract_list
    from spdf.shared import MatchMode

    lista = tmp_path / "lista.csv"
    rows = [f"maria jose;{clean_tree.root / '2025' / '03-Marco' / 'folha.pdf'};1",
            f"maria jose;{clean_tree.root / '2025' / '04-Abril' / 'folha.pdf'};2",
            f"maria jose;{clean_tree.root / '2025' / '04-Abril' / 'ponto.pdf'};1"]
    lista.write_text("\r\n".join(["termo;arquivo;pagina", *rows, ""]), encoding="utf-8-sig")
    plan = build_list_plan(read_list(lista))
    real = worker.process_listed
    calls = {"n": 0}

    def interrupt_on_second(listed, *args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(listed, *args)

    monkeypatch.setattr(worker, "process_listed", interrupt_on_second)
    options = ExtractOptions(
        target=plan.term, input_dir=tmp_path, output_dir=tmp_path / "saida",
        mode=MatchMode.NORMALIZED,
        started_at=datetime(2026, 12, 5, 9, 30), workers=1, verbosity=Verbosity.QUIET,
        from_csv=lista,
    )
    report = run_extract_list(options, plan)

    assert report.interrupted and report.exit_code() == 3
    interrupted = [f for f in report.failures if f.reason is FailureReason.INTERRUPTED]
    assert len(interrupted) == 2
    [run] = run_dirs(tmp_path / "saida")
    assert len(list(run.glob("*.pdf"))) == 1
    csv_text = (run / "relatorio.csv").read_text(encoding="utf-8-sig")
    assert csv_text.count("não verificado: execução interrompida") == 2
