"""spdf find end to end (specs/007-find contracts)."""

import re
from datetime import datetime

import spdf.search.pipeline_common as pipeline
from spdf.report.console_listener import ConsoleListener
from spdf.search import run_extract, run_find
from spdf.shared import ExtractOptions, FailureReason, FindOptions, Verbosity

ROW = re.compile(r"│\s*(\d+)\s*│\s*$")
NAMED_ROW = re.compile(r"([^\\/│]+\.(?:pdf|PDF))\s*│\s*(\d+)\s*│\s*$")


def _page_cells(stdout: str) -> list[int]:
    """Page column of every table row (a long path may wrap over several lines)."""
    return [int(m.group(1)) for line in stdout.splitlines() if (m := ROW.search(line))]


def _rows(stdout: str) -> list[tuple[str, int]]:
    """(file name, page) of the rows whose path fits in one line."""
    return [(m.group(1).strip(), int(m.group(2)))
            for line in stdout.splitlines() if (m := NAMED_ROW.search(line))]


# -- US1 (T011) -------------------------------------------------------------------------
def test_find_lists_pages_and_writes_nothing(sample_tree, run_spdf, tmp_path):
    work = tmp_path / "trabalho"
    work.mkdir()
    r = run_spdf("find", "-t", "maria jose", "-i", str(sample_tree.root), cwd=work)
    assert r.code == 3, r.stdout + r.stderr  # the sample has encrypted and corrupt PDFs
    expected = sum(len(p) for p in sample_tree.expected.values())
    assert len(_page_cells(r.stdout)) == expected
    assert "páginas encontradas em" in r.stdout and "protegido por senha" in r.stdout
    assert list(work.iterdir()) == []


def test_same_pages_as_extract_dry_run(sample_tree, tmp_path):
    """SC-001: same pages as extract for the same folder and options."""
    common = dict(target="maria jose", input_dir=sample_tree.root, workers=2,
                  verbosity=Verbosity.QUIET)
    found = run_find(FindOptions(**common))
    dry = run_extract(ExtractOptions(**common, output_dir=tmp_path / "o",
                                     started_at=datetime.now(), dry_run=True))

    def pages(report):
        return sorted((str(f.relative_path), m.page_number) for f, m in report.matches)

    assert pages(found) == pages(dry) and pages(found)


def test_alias_and_exit_codes(clean_tree, run_spdf):
    full = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root))
    short = run_spdf("f", "-t", "maria jose", "-i", str(clean_tree.root))
    assert full.code == short.code == 0 and _rows(full.stdout) == _rows(short.stdout)
    assert len(_rows(full.stdout)) == 3
    none = run_spdf("find", "-t", "ninguem aqui", "-i", str(clean_tree.root))
    assert none.code == 1 and "✖ Nenhuma página encontrada" in none.stdout


def test_extract_only_options_are_refused_and_help_has_an_example(clean_tree, run_spdf, tmp_path):
    for extra in (["-o", str(tmp_path / "o")], ["--dry-run"], ["--per-page"], ["--no-report"]):
        r = run_spdf("find", "-t", "x", "-i", str(clean_tree.root), *extra)
        assert r.code == 2, extra
    h = run_spdf("find", "--help")
    assert h.code == 0 and "spdf find -t" in h.stdout
    for absent in ("--output", "--dry-run", "--per-page", "--no-report"):
        assert absent not in h.stdout


def test_source_options_are_wired(sample_tree, run_spdf):
    r = run_spdf("find", "-t", "maria jose", "-i", str(sample_tree.root), "--include", "*Marco*")
    names = {name for name, _ in _rows(r.stdout)}
    assert names and names <= {"folha.pdf", "ponto_marco.pdf"}
    r = run_spdf("find", "-t", "maria jose", "-i", str(sample_tree.root), "-n")
    assert {name for name, _ in _rows(r.stdout)} == {"raiz.pdf"}


def test_interruption_keeps_what_was_found(clean_tree, monkeypatch):
    real = pipeline.process_file
    calls = {"n": 0}

    def interrupt_on_second(pdf_file, *args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(pdf_file, *args)

    monkeypatch.setattr(pipeline, "process_file", interrupt_on_second)
    report = run_find(FindOptions(target="maria jose", input_dir=clean_tree.root, workers=1,
                                  verbosity=Verbosity.QUIET))
    assert report.interrupted and report.exit_code() == 3
    assert report.matches  # the first file was processed
    assert any(f.reason is FailureReason.INTERRUPTED for f in report.failures)


# -- US2 (T016) -------------------------------------------------------------------------
def _csv(path):
    return path.read_bytes().decode("utf-8-sig").splitlines()


def test_csv_is_written_and_never_overwritten(clean_tree, run_spdf, tmp_path):
    target = tmp_path / "listas" / "lista.csv"
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", str(target))
    assert r.code == 0, r.stdout + r.stderr
    assert f"→ Lista gravada em: {target}" in r.stdout
    first = _csv(target)
    assert first[0] == "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"
    assert len(first) == 4 and all(line.endswith(";ok;tolerante") for line in first[1:])
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", str(target))
    second = target.with_name("lista (2).csv")
    assert f"→ Lista gravada em: {second}" in r.stdout and second.exists()
    assert _csv(target) == first


def test_csv_mode_column_with_exact_and_regex(clean_tree, run_spdf, tmp_path):
    """010 research R12: the list says how the search was made."""
    for flag, name, term in (("--exact", "exato", "MARIA JOS"),
                             ("--regex", "regex", r"MARIA\s+JOS")):
        target = tmp_path / f"{name}.csv"
        r = run_spdf("find", "-t", term, "-i", str(clean_tree.root), flag, "--csv", str(target))
        assert r.code == 0, r.stdout + r.stderr
        lines = _csv(target)
        assert lines[0].endswith(";modo") and len(lines) == 4
        assert all(x.endswith(f";{name}") for x in lines[1:])


def test_csv_inside_input_or_equal_to_log_is_refused(clean_tree, run_spdf, tmp_path):
    r = run_spdf("find", "-t", "x", "-i", str(clean_tree.root), "--csv",
                 str(clean_tree.root / "lista.csv"))
    assert r.code == 2 and "O arquivo da lista" in r.stderr
    same = tmp_path / "mesmo.txt"
    r = run_spdf("find", "-t", "x", "-i", str(clean_tree.root), "--csv", str(same), "--log",
                 str(same))
    assert r.code == 2 and "--csv e --log não podem ser o mesmo arquivo." in r.stderr
    assert not same.exists()


def test_csv_after_interruption(clean_tree, monkeypatch, tmp_path):
    real = pipeline.process_file
    calls = {"n": 0}

    def interrupt_on_second(pdf_file, *args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(pdf_file, *args)

    monkeypatch.setattr(pipeline, "process_file", interrupt_on_second)
    report = run_find(FindOptions(target="maria jose", input_dir=clean_tree.root, workers=1,
                                  verbosity=Verbosity.QUIET, csv_path=tmp_path / "l.csv"))
    lines = _csv(report.csv_path)
    assert any(line.endswith(";ok;tolerante") for line in lines)
    assert any(line.endswith("não verificado: execução interrompida;tolerante") for line in lines)



def test_csv_accepts_a_folder(clean_tree, run_spdf, tmp_path):
    """An existing folder, or a path typed with a final separator, gets lista-<termo>.csv."""
    folder = tmp_path / "Listas"
    folder.mkdir()
    for _ in range(2):
        r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", str(folder))
        assert r.code == 0, r.stdout + r.stderr
    assert sorted(p.name for p in folder.iterdir()) == ["lista-maria-jose (2).csv",
                                                         "lista-maria-jose.csv"]
    assert f"→ Lista gravada em: {folder / 'lista-maria-jose (2).csv'}" in r.stdout
    new = tmp_path / "nova"
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv", f"{new}\\")
    assert r.code == 0 and (new / "lista-maria-jose.csv").exists()


def test_csv_and_log_paths_are_checked_before_searching(clean_tree, run_spdf, tmp_path):
    a_file = tmp_path / "x.txt"
    a_file.write_text("x")
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv",
                 str(a_file / "lista.csv"))
    assert r.code == 2 and "é um arquivo, não uma pasta" in r.stderr and r.stdout == ""
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--log", str(tmp_path))
    assert r.code == 2 and "--log precisa ser um arquivo, não uma pasta" in r.stderr
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--csv",
                 str(clean_tree.root))  # the input itself: lista-... would be inside it
    assert r.code == 2 and "O arquivo da lista" in r.stderr


def test_a_failed_list_write_keeps_the_result(clean_tree, monkeypatch, tmp_path, capsys):
    import spdf.search.find_pipeline as find_pipeline

    def no_permission(*args):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(find_pipeline, "write_find_csv", no_permission)
    options = FindOptions(target="maria jose", input_dir=clean_tree.root, workers=1,
                          verbosity=Verbosity.NORMAL, csv_path=tmp_path / "l.csv")
    report = run_find(options, ConsoleListener("find", Verbosity.NORMAL, term=options.target,
                                               input_dir=options.input_dir))
    out = capsys.readouterr().out
    assert report.csv_path is None and report.csv_error and report.exit_code() == 3
    assert len(_page_cells(out)) == 3
    assert "✖ A lista não foi gravada" in out and "sem permissão" in out


# -- US3 (T021) -------------------------------------------------------------------------
def test_fuzzy_in_find(fuzzy_tree, run_spdf, write_config, tmp_path):
    from tests.conftest import FUZZY_APPROX, FUZZY_TERM

    def approx_pages(stdout):
        return sum(1 for line in stdout.splitlines() if "aproximado" in line and "│" in line)

    expected = sum(len(p) for p in FUZZY_APPROX.values())
    r = run_spdf("find", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "--fuzzy")
    assert r.code == 0, r.stdout + r.stderr
    assert approx_pages(r.stdout) == expected
    assert "outras.pdf" not in r.stdout  # Souza and Josefa are other people
    write_config("[fuzzy]\nenabled = true\n[ocr]\ndpi = 5000\n")
    log = tmp_path / "find.log"
    r = run_spdf("find", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "--log", str(log))
    assert "ligada pela configuração (fuzzy.enabled)" in r.stdout
    assert approx_pages(r.stdout) == expected
    assert "valor inválido para ocr.dpi" in r.stderr
    assert "config-warning" in log.read_text(encoding="utf-8")
    r = run_spdf("find", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "--no-fuzzy")
    assert approx_pages(r.stdout) == 0


def test_invalid_combinations_exit_2(clean_tree, run_spdf):
    for extra in (["--fuzzy", "--exact"], ["--ocr", "--no-ocr"], ["--ocr-dpi", "400"]):
        r = run_spdf("find", "-t", "x", "-i", str(clean_tree.root), *extra)
        assert r.code == 2, extra


def test_ocr_marks_scanned_pages(ocr_tree, run_spdf):
    from tests.conftest import windows_ocr_ready

    if not windows_ocr_ready():
        import pytest
        pytest.skip("OCR do Windows (pt-BR) indisponível")
    r = run_spdf("find", "-t", "maria jose", "-i", str(ocr_tree.root), "--ocr",
                 "--include", "*ponto*")
    rows = [line for line in r.stdout.splitlines() if "ponto" in line and "│" in line]
    assert rows and any("✓" in line for line in rows)


# -- US4 (T025) -------------------------------------------------------------------------
def test_files_only(clean_tree, run_spdf, tmp_path):
    target = tmp_path / "arquivos.csv"
    r = run_spdf("find", "-t", "maria jose", "-i", str(clean_tree.root), "--files-only",
                 "--csv", str(target))
    assert r.code == 0, r.stdout + r.stderr
    assert "1ª página" in r.stdout and "✔ 2 PDFs com o termo" in r.stdout
    assert _rows(r.stdout) == [("folha.pdf", 1), ("folha.pdf", 2)]
    lines = _csv(target)
    assert len(lines) == 3 and all(line.split(";")[2] == "" for line in lines[1:])
