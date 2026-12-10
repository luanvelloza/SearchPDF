"""spdf extract --from-csv end to end (specs/010-extract-from-csv contracts)."""

from __future__ import annotations

import csv
import dataclasses
import hashlib
from datetime import datetime
from pathlib import Path

import pytest

import spdf.discovery.listing as listing
from spdf.report.console_listener import ConsoleListener
from spdf.search import build_list_plan, read_list, run_extract_list
from spdf.shared import ExtractOptions, FailureReason, Verbosity
from tests.conftest import (
    FUZZY_TERM,
    needs_rapidocr,
    needs_windows_ocr,
    page_texts,
    run_dirs,
)

W = ("-w", "2")
TERM = "maria jose"


def _find(run_spdf, root: Path, lista: Path, *extra: str, term: str = TERM):
    r = run_spdf("find", "-t", term, "-i", str(root), "--csv", str(lista), "-q", *W, *extra)
    assert r.code in (0, 3), r.stdout + r.stderr
    return lista


def _extract(run_spdf, lista: Path, out: Path, *extra: str):
    return run_spdf("extract", "--from-csv", str(lista), "-o", str(out), *W, *extra)


def _report(run: Path) -> list[dict]:
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _outputs(out: Path) -> dict[str, list[str]]:
    """Generated PDFs (path inside the run folder) -> texts of their pages."""
    [run] = run_dirs(out)
    return {p.relative_to(run).as_posix(): page_texts(p) for p in sorted(run.rglob("*.pdf"))}


def _list_rows(lista: Path) -> list[list[str]]:
    with open(lista, encoding="utf-8-sig", newline="") as fh:
        return list(csv.reader(fh, delimiter=";"))


def _write_rows(lista: Path, rows: list[list[str]], encoding: str = "utf-8-sig",
                delimiter: str = ";") -> Path:
    with open(lista, "w", encoding=encoding, newline="") as fh:
        csv.writer(fh, delimiter=delimiter, lineterminator="\r\n").writerows(rows)
    return lista


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# -- US1 (T013) -------------------------------------------------------------------------
def test_same_pdfs_names_and_pages_as_extract(sample_tree, run_spdf, tmp_path):
    """SC-001: find --csv + extract --from-csv = extract -t -i for the same folder."""
    lista = _find(run_spdf, sample_tree.root, tmp_path / "lista.csv")
    before = _hash(lista)
    direct = run_spdf("extract", "-t", TERM, "-i", str(sample_tree.root), "-o",
                      str(tmp_path / "direto"), *W)
    assert direct.code == 3  # encrypted and corrupt PDFs
    r = _extract(run_spdf, lista, tmp_path / "lista_out")
    assert r.code == 0, r.stdout + r.stderr  # rows not verified by find are only ignored
    assert _outputs(tmp_path / "lista_out") == _outputs(tmp_path / "direto")
    [run_list], [run_direct] = run_dirs(tmp_path / "lista_out"), run_dirs(tmp_path / "direto")
    found = [row for row in _report(run_direct) if row["pagina"]]
    assert _report(run_list) == found
    assert all(Path(row["arquivo_origem"]).is_absolute() for row in found)
    assert f"Lista: {lista}" in r.stdout and "linhas · modo tolerante (coluna modo)" in r.stdout
    assert "9 páginas reconferidas" in r.stdout
    assert "2 linhas não verificadas pelo find ignoradas" in r.stdout
    assert _hash(lista) == before  # SC-006 (the folders: sample_tree teardown)


def test_deleted_rows_are_not_extracted(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    header, *rows = _list_rows(lista)
    assert [(Path(r[1]).name, r[2]) for r in rows] == [
        ("folha.pdf", "1"), ("folha.pdf", "3"), ("folha.pdf", "2")]
    _write_rows(lista, [header, rows[0]])  # rows 3 and 4 deleted after review
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    outputs = _outputs(tmp_path / "o")
    assert list(outputs) == ["folha-maria-jose.pdf"] and len(outputs["folha-maria-jose.pdf"]) == 1
    assert "1 páginas reconferidas" in r.stdout


def test_dry_run_creates_nothing_and_per_page_splits(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    dry = _extract(run_spdf, lista, tmp_path / "o", "--dry-run")
    assert dry.code == 0, dry.stdout + dry.stderr
    assert not (tmp_path / "o").exists() and "folha" in dry.stdout
    r = _extract(run_spdf, lista, tmp_path / "o", "--per-page")
    assert r.code == 0, r.stdout + r.stderr
    direct = run_spdf("extract", "-t", TERM, "-i", str(clean_tree.root), "-o",
                      str(tmp_path / "direto"), "--per-page", *W)
    assert direct.code == 0
    outputs = _outputs(tmp_path / "o")
    assert outputs == _outputs(tmp_path / "direto") and len(outputs) == 3
    assert all("-p00" in name for name in outputs)


def test_approximate_rows_go_to_the_approximate_folder(fuzzy_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, fuzzy_tree.root, tmp_path / "lista.csv", "--fuzzy", term=FUZZY_TERM)
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    direct = run_spdf("extract", "-t", FUZZY_TERM, "-i", str(fuzzy_tree.root), "-o",
                      str(tmp_path / "direto"), "--fuzzy", *W)
    assert direct.code == 0
    outputs = _outputs(tmp_path / "o")
    assert outputs == _outputs(tmp_path / "direto")
    assert any(name.startswith("aproximados/") for name in outputs)
    assert "folha-maria-jose-da-silva.pdf" in outputs


@pytest.mark.parametrize("extra", [["-t", "x"], ["-i", "."], ["-n"], ["--include", "*a*"],
                                   ["--exclude", "*a*"]])
def test_source_options_are_refused(clean_tree, run_spdf, tmp_path, extra):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    r = _extract(run_spdf, lista, tmp_path / "o", *extra)
    comes = "o termo vem" if extra[0] == "-t" else "os PDFs vêm"
    assert r.code == 2 and f"não combina com --from-csv: {comes} da lista." in r.stderr
    assert not (tmp_path / "o").exists()


def test_output_inside_a_listed_folder_is_refused(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    inside = clean_tree.root / "2025" / "04-Abril" / "saida"
    r = _extract(run_spdf, lista, inside)
    text = r.stdout + r.stderr
    assert r.code == 2 and "está dentro da pasta de um PDF da lista" in text
    assert "Use --output para escolher outro destino" in text
    assert not inside.exists()


def test_the_list_itself_is_never_the_log(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    before = _hash(lista)
    r = _extract(run_spdf, lista, tmp_path / "o", "--log", str(lista).upper())
    assert r.code == 2 and "--log não pode ser a própria lista" in r.stderr
    assert _hash(lista) == before and not (tmp_path / "o").exists()


def _options(lista: Path, output: Path, **kwargs) -> ExtractOptions:
    return ExtractOptions(target=TERM, input_dir=lista.parent, output_dir=output,
                          started_at=datetime(2026, 12, 5, 9, 30), from_csv=lista,
                          mode_source="list", workers=1, verbosity=Verbosity.QUIET, **kwargs)


def test_final_write_check_uses_the_listed_folders(clean_tree, run_spdf, tmp_path):
    """Without the CLI checks, the exporter still refuses to write inside a listed folder."""
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    plan = build_list_plan(read_list(lista))
    inside = clean_tree.root / "2025" / "03-Marco" / "saida"
    with pytest.raises(Exception, match="PDF da lista"):
        run_extract_list(_options(lista, inside), plan)
    assert not inside.exists()


def test_cloud_only_listed_pdfs(clean_tree, run_spdf, tmp_path, monkeypatch, capsys):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    monkeypatch.setattr(listing, "is_cloud_only", lambda attributes: True)
    plan = build_list_plan(read_list(lista))
    assert all(lf.file.cloud_only for lf in plan.files)
    options = _options(lista, tmp_path / "o")
    report = run_extract_list(dataclasses.replace(options, verbosity=Verbosity.NORMAL), plan,
                              ConsoleListener("extract_list", Verbosity.NORMAL))
    assert report.exit_code() == 0 and "só na nuvem do OneDrive" in capsys.readouterr().out
    skipped = run_extract_list(dataclasses.replace(options, skip_cloud=True,
                                                   output_dir=tmp_path / "o2"), plan)
    assert skipped.exit_code() == 3
    assert {f.reason for f in skipped.failures} == {FailureReason.CLOUD_SKIPPED}


# -- US2 (T022) -------------------------------------------------------------------------
@pytest.fixture
def own_tree(tmp_path):
    """A tree the test may change after the find (the shared trees check integrity)."""
    from tests.pdf_factory import filler, maria, make_text_pdf

    root = tmp_path / "RH"
    make_text_pdf(root / "2025" / "folha.pdf", [maria(1), filler(2), maria(3)])
    make_text_pdf(root / "2025" / "ponto.pdf", [filler(1), maria(2)])
    return root


def _swap(path: Path) -> None:
    from tests.pdf_factory import filler, make_text_pdf

    path.unlink()
    make_text_pdf(path, [filler(1), filler(2), filler(3)])


def test_pages_that_no_longer_match_are_skipped(own_tree, run_spdf, tmp_path):
    """SC-003: a PDF swapped after the find."""
    lista = _find(run_spdf, own_tree, tmp_path / "lista.csv")
    _swap(own_tree / "2025" / "ponto.pdf")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3, r.stdout + r.stderr
    assert list(_outputs(tmp_path / "o")) == ["folha-maria-jose.pdf"]
    assert "⚠ 1 páginas não conferem mais com a lista (não extraídas):" in r.stdout
    assert "ponto.pdf p. 2 — o termo não está mais na página (linha 4)" in r.stdout
    [run] = run_dirs(tmp_path / "o")
    [row] = [row for row in _report(run) if row["situacao"].startswith("não confere")]
    assert (Path(row["arquivo_origem"]).name, row["pagina"]) == ("ponto.pdf", "2")
    assert row["situacao"] == "não confere com a lista: o termo não está mais na página"


def test_nothing_is_created_when_no_page_matches_anymore(own_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, own_tree, tmp_path / "lista.csv")
    _swap(own_tree / "2025" / "ponto.pdf")
    _swap(own_tree / "2025" / "folha.pdf")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3 and "✖ Nenhuma página para extrair" in r.stdout
    assert run_dirs(tmp_path / "o") == []


def _scanned_list(ocr_tree, lista: Path, via_ocr: str = "windows") -> Path:
    ponto = ocr_tree.root / "2025" / "03-Marco" / "Ponto" / "ponto_marco.pdf"
    folha = ocr_tree.root / "2025" / "03-Marco" / "Folha" / "folha.pdf"
    return _write_rows(lista, [
        ["termo", "arquivo", "pagina", "tipo", "similaridade", "via_ocr", "situacao", "modo"],
        [TERM, str(folha), "1", "exato", "100%", "não", "ok", "tolerante"],
        [TERM, str(ponto), "2", "exato", "100%", via_ocr, "ok", "tolerante"]])


@needs_windows_ocr
def test_pages_read_by_ocr_are_checked_again_with_ocr(ocr_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, ocr_tree.root, tmp_path / "lista.csv", "--ocr")
    assert "windows" in [row[5] for row in _list_rows(lista)]  # the engine, not "sim"
    r = _extract(run_spdf, lista, tmp_path / "o")  # no --ocr
    assert r.code == 0, r.stdout + r.stderr
    assert "ponto_marco-maria-jose.pdf" in _outputs(tmp_path / "o")
    assert "1 páginas passaram pelo OCR" in r.stdout  # only the listed scanned page
    [run] = run_dirs(tmp_path / "o")
    assert {row["via_ocr"] for row in _report(run)} == {"não", "windows"}
    off = _extract(run_spdf, lista, tmp_path / "o2", "--no-ocr")
    assert off.code == 3
    assert "lida por OCR na lista; o OCR foi desligado com --no-ocr" in off.stdout


@needs_windows_ocr
@needs_rapidocr
def test_the_list_engine_is_used_again(ocr_tree, run_spdf, tmp_path):
    """The real case of 2026-12-07: a list made with rapidocr is checked with rapidocr, even
    with windows as the default engine; --ocr-engine typed (without --ocr) wins."""
    lista = _find(run_spdf, ocr_tree.root, tmp_path / "lista.csv", "--ocr", "--ocr-engine",
                  "rapidocr")
    assert "rapidocr" in [row[5] for row in _list_rows(lista)]
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    assert "passaram pelo OCR (rapidocr)" in r.stdout
    typed = _extract(run_spdf, lista, tmp_path / "o2", "--ocr-engine", "windows")
    assert "passaram pelo OCR (windows)" in typed.stdout, typed.stdout + typed.stderr
    assert typed.code in (0, 3)  # the other engine may read the page differently
    if typed.code == 3:
        assert "lida com rapidocr na lista; reconferida com windows" in typed.stdout


def test_ocr_engine_needs_ocr_unless_reading_a_list(clean_tree, run_spdf, tmp_path):
    r = run_spdf("extract", "-t", TERM, "-i", str(clean_tree.root), "-o", str(tmp_path / "o"),
                 "--ocr-engine", "windows")
    assert r.code == 2 and "--ocr-engine só pode ser usado junto com --ocr" in r.stderr
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    ok = _extract(run_spdf, lista, tmp_path / "o", "--ocr-engine", "windows")
    assert ok.code == 0, ok.stdout + ok.stderr
    assert "passaram pelo OCR" not in ok.stdout  # no page of the list was read by OCR


def test_sim_in_via_ocr_is_an_invalid_row(ocr_tree, run_spdf, tmp_path):
    lista = _scanned_list(ocr_tree, tmp_path / "lista.csv", via_ocr="sim")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3, r.stdout + r.stderr
    assert 'linha 3: ' in r.stdout and 'via_ocr "sim" desconhecido' in r.stdout


def test_engine_of_the_list_not_ready_is_refused(ocr_tree, tmp_path, monkeypatch):
    """In process, so the engine check can be faked (both engines are ready on this machine)."""
    import importlib

    from typer.testing import CliRunner

    cli = importlib.import_module("spdf.cli.app")  # the module, not the Typer app it exports

    def fake_validate(options):
        if options.ocr_engine == "rapidocr":
            raise ValueError("O motor de OCR 'rapidocr' não está instalado: motivo de teste")
        return options.workers

    monkeypatch.setattr(cli, "validate_ocr", fake_validate)
    lista = _scanned_list(ocr_tree, tmp_path / "lista.csv", via_ocr="rapidocr")
    r = CliRunner().invoke(cli.app, ["extract", "--from-csv", str(lista), "-o",
                                     str(tmp_path / "o")])
    assert r.exit_code == 2, r.output
    assert "A lista tem páginas lidas pelo motor rapidocr (via_ocr=rapidocr)" in r.output
    assert "--ocr-engine" in r.output and "--no-ocr" in r.output
    assert not (tmp_path / "o").exists()


def test_regex_list(clean_tree, run_spdf, tmp_path):
    pattern = r"(?i)maria\s+jos[eé]"
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv", "--regex", term=pattern)
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    assert "modo regex (coluna modo)" in r.stdout and "3 páginas encontradas" in r.stdout
    exact = _extract(run_spdf, lista, tmp_path / "o2", "--exact")
    assert exact.code == 2 and "--exact contradiz" in exact.stderr
    # Without the modo column the list is tolerant unless --regex is typed.
    rows = [row[:7] for row in _list_rows(lista)]
    _write_rows(lista, rows)
    tolerant = _extract(run_spdf, lista, tmp_path / "o3")
    assert tolerant.code == 3 and "modo tolerante (padrão)" in tolerant.stdout
    typed = _extract(run_spdf, lista, tmp_path / "o4", "--regex")
    assert typed.code == 0 and "modo regex (opção --regex)" in typed.stdout


def test_several_modes_are_refused(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    rows = _list_rows(lista)
    rows[2][7] = "exato"
    _write_rows(lista, rows)
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 2 and "A lista tem mais de um modo" in r.stderr
    assert not (tmp_path / "o").exists()


def _hand_row(fuzzy_tree, page: str, tipo: str = "", sim: str = "") -> list[str]:
    folha = fuzzy_tree.root / "2025" / "03-Marco" / "folha.pdf"
    return [FUZZY_TERM, str(folha), page, tipo, sim, "", "", ""]


def test_config_and_options_apply_to_the_list(fuzzy_tree, run_spdf, write_config, tmp_path):
    lista = _find(run_spdf, fuzzy_tree.root, tmp_path / "lista.csv", term=FUZZY_TERM)
    rows = _list_rows(lista)
    _write_rows(lista, [*rows, _hand_row(fuzzy_tree, "3")])  # misread name, row "exato"
    plain = _extract(run_spdf, lista, tmp_path / "o1")
    assert plain.code == 3 and "o termo não está mais na página" in plain.stdout
    write_config("[fuzzy]\nenabled = true\n")
    fuzzy = _extract(run_spdf, lista, tmp_path / "o2")
    assert fuzzy.code == 0, fuzzy.stdout + fuzzy.stderr
    assert "aproximados/folha-maria-jose-da-silva.pdf" in _outputs(tmp_path / "o2")
    write_config("")
    _write_rows(lista, [*rows, _hand_row(fuzzy_tree, "3", "aproximado")])  # no similaridade
    loose = _extract(run_spdf, lista, tmp_path / "o3")
    assert loose.code == 0, loose.stdout + loose.stderr
    # The threshold in effect applies to rows without similaridade; as in extract,
    # --fuzzy-threshold needs --fuzzy, and fuzzy.threshold works on its own.
    strict = _extract(run_spdf, lista, tmp_path / "o4", "--fuzzy", "--fuzzy-threshold", "99")
    assert strict.code == 3 and "o termo não está mais na página" in strict.stdout
    write_config("[fuzzy]\nthreshold = 99\n")
    stored = _extract(run_spdf, lista, tmp_path / "o5")
    assert stored.code == 3 and "o termo não está mais na página" in stored.stdout
    write_config("[ocr]\nenabled = true\n")
    ocr_on = _extract(run_spdf, lista, tmp_path / "o6")
    assert "OCR ligado pela configuração" in ocr_on.stdout


# -- US3 (T031) -------------------------------------------------------------------------
@pytest.mark.parametrize("encoding,delimiter", [("cp1252", ";"), ("utf-8", ",")])
def test_list_saved_again_by_excel(clean_tree, run_spdf, tmp_path, encoding, delimiter):
    """SC-004: Excel in Portuguese saves Windows-1252 with ';'; others save UTF-8 with ','."""
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    _write_rows(lista, _list_rows(lista), encoding=encoding, delimiter=delimiter)
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    assert "3 páginas encontradas em 2 PDFs" in r.stdout


def test_invalid_rows_are_skipped_and_reported(own_tree, run_spdf, tmp_path):
    """SC-005: the good rows are extracted; the bad ones are in the summary and the report."""
    folha, ponto = own_tree / "2025" / "folha.pdf", own_tree / "2025" / "ponto.pdf"
    lista = _write_rows(tmp_path / "lista.csv", [
        ["termo", "arquivo", "pagina"],
        [TERM, str(folha), "1"],                       # 2
        [TERM, str(own_tree / "nao.pdf"), "1"],        # 3
        [TERM, str(ponto), "999"],                     # 4
        [TERM, str(ponto), "abc"],                     # 5
        [],                                            # 6 (blank, not counted)
        [TERM, str(folha), "1"],                       # 7 repeats 2
        [TERM, str(ponto), "2"],                       # 8
    ])
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3, r.stdout + r.stderr
    outputs = _outputs(tmp_path / "o")
    assert sorted(outputs) == ["folha-maria-jose.pdf", "ponto-maria-jose.pdf"]
    assert len(outputs["folha-maria-jose.pdf"]) == 1  # the repeated page once
    assert "⚠ 3 linhas inválidas puladas:" in r.stdout
    assert f"linha 3: {own_tree / 'nao.pdf'} — arquivo não encontrado" in r.stdout
    assert f"linha 4: {ponto} — página 999 não existe (o PDF tem 2 páginas)" in r.stdout
    assert 'linha 5: ' in r.stdout and 'página "abc" não é um número' in r.stdout
    assert "ℹ 1 linhas repetidas consideradas uma vez (linhas 7)" in r.stdout
    [run] = run_dirs(tmp_path / "o")
    situations = [row["situacao"] for row in _report(run)]
    assert "linha 3 da lista inválida: arquivo não encontrado" in situations
    assert "linha 4 da lista inválida: página 999 não existe (o PDF tem 2 páginas)" in situations


def test_another_term_added_by_hand_is_refused(clean_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, clean_tree.root, tmp_path / "lista.csv")
    rows = _list_rows(lista)
    other = list(rows[1])
    other[0] = "joao pereira"
    _write_rows(lista, [*rows, other])
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 2 and '"maria jose" (3 linhas) e "joao pereira" (1 linha)' in r.stderr
    assert not (tmp_path / "o").exists()


def test_scanned_page_added_by_hand_without_ocr(ocr_tree, run_spdf, tmp_path):
    lista = _scanned_list(ocr_tree, tmp_path / "lista.csv", via_ocr="")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3, r.stdout + r.stderr
    assert "ponto_marco.pdf p. 2 — página sem texto (escaneada?)" in r.stdout


def test_list_without_the_required_columns(tmp_path, run_spdf):
    lista = _write_rows(tmp_path / "lista.csv", [["nome", "arquivo"], ["x", "y.pdf"]])
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 2 and "A lista não tem as colunas obrigatórias" in r.stderr
    assert "spdf find" in r.stderr and not (tmp_path / "o").exists()


# -- US4 (T037) -------------------------------------------------------------------------
def test_files_only_list_extracts_like_extract(sample_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, sample_tree.root, tmp_path / "lista.csv", "--files-only",
                  "--include", "*Marco*")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr
    direct = run_spdf("extract", "-t", TERM, "-i", str(sample_tree.root), "-o",
                      str(tmp_path / "direto"), "--include", "*Marco*", *W)
    assert direct.code == 0, direct.stdout + direct.stderr
    assert _outputs(tmp_path / "o") == _outputs(tmp_path / "direto")


def test_rows_not_verified_by_find_are_ignored(sample_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, sample_tree.root, tmp_path / "lista.csv", "--include", "*2023*")
    rows = _list_rows(lista)
    assert any(row[6].startswith("não verificado") for row in rows[1:])
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 0, r.stdout + r.stderr  # MAIUSCULO.PDF extracted; the rest ignored
    assert "2 linhas não verificadas pelo find ignoradas" in r.stdout
    assert list(_outputs(tmp_path / "o")) == ["MAIUSCULO-maria-jose.pdf"]


def test_header_only_list(tmp_path, run_spdf):
    lista = _write_rows(tmp_path / "lista.csv", [["termo", "arquivo", "pagina"]])
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 1, r.stdout + r.stderr
    assert "✖ Nenhuma página para extrair" in r.stdout and not (tmp_path / "o").exists()


def test_files_only_pdf_swapped_after_find(own_tree, run_spdf, tmp_path):
    lista = _find(run_spdf, own_tree, tmp_path / "lista.csv", "--files-only")
    _swap(own_tree / "2025" / "ponto.pdf")
    r = _extract(run_spdf, lista, tmp_path / "o")
    assert r.code == 3, r.stdout + r.stderr
    assert "ponto.pdf — o termo não está mais no PDF (linha 3)" in r.stdout
    [run] = run_dirs(tmp_path / "o")
    assert "não confere com a lista: o termo não está mais no PDF" in [
        row["situacao"] for row in _report(run)]
