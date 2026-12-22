"""`spdf ocr`, `spdf ocr clear` and `spdf ocr fill` (contract: specs/011-ocr-command/contracts/cli-ocr.md)."""

import pytest

from tests.conftest import needs_rapidocr, needs_windows_ocr, run_dirs, snapshot

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")


# -- spdf ocr (status; was check-ocr) ----------------------------------------------------------
def _fill_cache(cache_dir, tmp_path, engines=("windows", "windows", "rapidocr")):
    """Text of a few pages kept by hand (the engines need not be installed)."""
    from pathlib import Path, PurePath

    from spdf.extraction.ocr.cache import OcrCache
    from spdf.shared import PdfFile
    from tests.pdf_factory import filler, make_text_pdf

    path = make_text_pdf(Path(tmp_path) / "cache-src.pdf", [filler(1)])
    pdf = PdfFile(path, PurePath(path.name), path.stat().st_size)
    cache = OcrCache(cache_dir)
    for page, engine in enumerate(engines, start=1):
        cache.put(pdf, page, engine, 300, "texto guardado de exemplo " * 40)
    cache.close()


@needs_windows_ocr
def test_ocr_lists_engines_default_and_cache(run_spdf, isolated_ocr_cache, tmp_path):
    _fill_cache(isolated_ocr_cache, tmp_path)
    r = run_spdf("ocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "Motores de OCR:" in r.stdout
    lines = r.stdout.splitlines()
    windows = next(line for line in lines if "✔ windows " in line)
    assert "(padrão)" in windows
    assert "Texto guardado:" in r.stdout and "de 1,0 GB · 3 páginas" in r.stdout
    usage = [line for line in lines if line.startswith("  ") and "páginas  ≈" in line]
    assert [line.split()[0] for line in usage] == ["rapidocr", "windows"]
    assert "1 páginas  ≈" in usage[0] and "2 páginas  ≈" in usage[1]
    assert str(isolated_ocr_cache) in r.stdout
    assert "Criptografado: só a sua conta" in r.stdout and "Apague com: spdf ocr clear" in r.stdout


def test_ocr_with_an_empty_cache_and_a_default_not_ready(run_spdf, write_config):
    write_config('[ocr]\nengine = "naoexiste"\n')
    r = run_spdf("ocr")
    assert r.code == 1                                   # the engine in effect is not ready
    assert "0 páginas" in r.stdout and "≈" not in r.stdout


def test_no_engine_installed_points_to_the_guide(monkeypatch):
    """In process, so the installed engines can be faked (005, contracts/cli-changes.md)."""
    import importlib

    from typer.testing import CliRunner

    registry = importlib.import_module("spdf.extraction.ocr.registry")
    monkeypatch.setattr(registry, "discover_engines", lambda: {})
    cli = importlib.import_module("spdf.cli.app")
    r = CliRunner().invoke(cli.app, ["ocr"])
    assert r.exit_code == 1, r.output
    assert ('  nenhum motor instalado. Veja "Motores de OCR" no guia de instalação '
            "(INSTALACAO.md).") in r.output
    assert "pip install" not in r.output


# -- the executable's edition (005, contracts/cli-changes.md) ------------------------------------
HINT = ('Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no '
        "guia de instalação (INSTALACAO.md).")


@needs_windows_ocr
def test_executable_shows_the_other_engines_line_once(run_spdf, executable_edition):
    r = run_spdf("ocr")
    assert r.code == 0, r.stdout + r.stderr
    assert r.stdout.count(HINT) == 1
    assert f"  ℹ {HINT}" in r.stdout.splitlines()
    assert "rapidocr" not in r.stdout.replace(HINT, "")
    lines = r.stdout.splitlines()
    assert lines.index(f"  ℹ {HINT}") == next(
        i for i, line in enumerate(lines) if "✔ windows " in line) + 1


def test_python_install_has_no_other_engines_line(run_spdf):
    assert HINT not in run_spdf("ocr").stdout


@needs_windows_ocr
def test_the_line_is_not_shown_by_find_nor_fill(run_spdf, executable_edition, ocr_tree, tmp_path):
    r = run_spdf("find", "-t", "MARIA", "-i", str(ocr_tree.root), "--ocr", "-w", "1")
    assert r.code in (0, 1), r.stdout + r.stderr
    assert HINT not in r.stdout + r.stderr
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "-w", "1")
    assert HINT not in r.stdout + r.stderr


def test_engine_left_out_of_the_executable_is_refused(run_spdf, executable_edition, ocr_tree):
    r = run_spdf("find", "-t", "MARIA", "-i", str(ocr_tree.root), "--ocr", "--ocr-engine",
                 "rapidocr")
    assert r.code == 2
    assert "Motor de OCR desconhecido: rapidocr. Disponíveis: windows." in r.stderr
    assert HINT in r.stderr


def test_engine_from_config_left_out_of_the_executable(run_spdf, executable_edition, ocr_tree,
                                                       write_config):
    write_config('[ocr]\nengine = "rapidocr"\n')
    r = run_spdf("ocr")
    assert r.code == 1
    assert "  ✖ rapidocr   não está instalado   (padrão, da configuração)" in r.stdout
    assert r.stdout.count(HINT) == 1
    r = run_spdf("find", "-t", "MARIA", "-i", str(ocr_tree.root), "--ocr")
    assert r.code == 2
    assert "Motor de OCR desconhecido: rapidocr" in r.stderr and HINT in r.stderr


def test_old_command_names_are_unknown(run_spdf):
    for name in ("check-ocr", "clear-cache"):
        r = run_spdf(name)
        assert r.code == 2 and "No such command" in r.stderr


# -- spdf ocr clear (was clear-cache) ------------------------------------------------------
def test_ocr_clear_everything(run_spdf, isolated_ocr_cache, tmp_path):
    r = run_spdf("ocr", "clear")
    assert r.code == 0 and "Nenhum texto guardado." in r.stdout
    _fill_cache(isolated_ocr_cache, tmp_path)
    r = run_spdf("ocr", "clear")
    assert r.code == 0 and "✔ Texto guardado apagado:" in r.stdout and "liberados" in r.stdout
    assert "0 páginas" in run_spdf("ocr").stdout


def test_ocr_clear_one_engine(run_spdf, isolated_ocr_cache, tmp_path):
    _fill_cache(isolated_ocr_cache, tmp_path, ("windows", "windows", "rapidocr", "velho"))
    db = isolated_ocr_cache / "ocr-texto.sqlite3"
    r = run_spdf("ocr", "clear", "--ocr-engine", "rapidocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "✔ Texto do motor rapidocr apagado: 1 páginas," in r.stdout
    assert "O texto dos outros motores continua guardado." in r.stdout
    usage = [line.split()[0] for line in run_spdf("ocr").stdout.splitlines() if "páginas  ≈" in line]
    assert usage == ["velho", "windows"]
    r = run_spdf("ocr", "clear", "--ocr-engine", "rapidocr")
    assert r.code == 0 and "Nenhum texto guardado do motor rapidocr." in r.stdout
    r = run_spdf("ocr", "clear", "--ocr-engine", "velho")       # not installed, but kept
    assert r.code == 0 and "Texto do motor velho apagado" in r.stdout
    size = db.stat().st_size
    r = run_spdf("ocr", "clear", "--ocr-engine", "xyz")
    assert r.code == 2
    assert "Motor de OCR desconhecido: xyz. Motores com texto guardado ou instalados:" in r.stderr
    assert "windows" in r.stderr and db.stat().st_size == size


# -- ocr fill: refused options and usage errors ---------------------------------------------
@pytest.mark.parametrize("args", [("-t", "maria"), ("--target", "maria"), ("-o", "x"),
                                  ("--fuzzy",), ("--csv", "l.csv"), ("--from-csv", "l.csv"),
                                  ("--no-ocr",), ("--per-page",)])
def test_search_and_output_options_are_explained(run_spdf, tmp_path, args):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path), *args)
    assert r.code == 2
    assert f"{args[0]} não existe no spdf ocr fill" in r.stderr
    assert "não procura termos nem gera arquivos" in r.stderr
    assert "spdf find -t TERMO -i PASTA --ocr" in r.stderr


def test_ocr_option_is_not_needed(run_spdf, tmp_path):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path), "--ocr")
    assert r.code == 2 and "o OCR é sempre ligado nele" in r.stderr


def test_usage_errors(run_spdf, ocr_tree, tmp_path, write_config):
    r = run_spdf("ocr", "fill", "-i", str(tmp_path / "nao-existe"))
    assert r.code == 2 and "A pasta de entrada não existe" in r.stderr
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--log", str(ocr_tree.root / "x.log"))
    assert r.code == 2
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--ocr-engine", "windows,rapidocr")
    assert r.code == 2 and "um motor de OCR por execução" in r.stderr
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "-q", "-v")
    assert r.code == 2
    write_config('[ocr]\nengine = "naoexiste"\n')
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root))
    assert r.code == 2 and "desconhecido: naoexiste" in r.stderr
    assert "spdf config set ocr.engine" in r.stderr


@needs_windows_ocr
@needs_rapidocr
def test_engine_from_config_and_the_option_wins(run_spdf, ocr_tree, tmp_path, write_config):
    write_config('[ocr]\nengine = "rapidocr"\n')
    log = tmp_path / "fill.log"
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "--log", str(log))
    assert r.code == 0, r.stdout + r.stderr
    assert "engine=rapidocr" in log.read_text(encoding="utf-8")
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "--ocr-engine", "windows",
                 "--log", str(log))
    assert r.code == 0, r.stdout + r.stderr
    starts = [line for line in log.read_text(encoding="utf-8").splitlines() if "start fill" in line]
    assert "engine=rapidocr" in starts[0] and "engine=windows" in starts[1]


# -- ocr fill with the Windows engine ---------------------------------------------------------
@needs_windows_ocr
def test_fill_then_find_reads_nothing_again(run_spdf, ocr_tree, tmp_path):
    work = tmp_path / "trabalho"
    work.mkdir()
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--dry-run", "-w", "1", cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    assert "páginas para o OCR (windows)" in r.stdout and "Tempo estimado" in r.stdout
    assert "Simulação: só as" in r.stdout
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    r = run_spdf("find", "-t", "maria jose", "-i", str(ocr_tree.root), "--ocr", cwd=work)
    assert r.code == 0, r.stdout + r.stderr
    assert "✔ 2 páginas passaram pelo OCR (windows) · 2 reaproveitadas do cache" in r.stdout
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), cwd=work)
    assert r.code == 0 and "Nenhuma página precisava de OCR" in r.stdout
    assert list(work.iterdir()) == []


@needs_windows_ocr
def test_fill_with_force_reads_the_bad_layer_scan(run_spdf, ocr_tree):
    before = snapshot(ocr_tree.root)
    r = run_spdf("ocr", "fill", "-i", str(ocr_tree.root), "--ocr-force")
    assert r.code == 0, r.stdout + r.stderr
    assert "3 páginas passaram pelo OCR (windows)" in r.stdout
    assert snapshot(ocr_tree.root) == before


# -- moved from test_check_ocr.py (011) ---------------------------------------------------
def test_engine_selection_errors(ocr_tree, run_spdf, tmp_path):
    base = ("e", "-t", "x", "-i", str(ocr_tree.root), "-o", str(tmp_path / "o"))
    r = run_spdf(*base, "--ocr", "--ocr-engine", "xyz")
    assert r.code == 2 and "desconhecido: xyz" in r.stderr and "windows" in r.stderr
    r = run_spdf(*base, "--ocr-engine", "rapidocr")
    assert r.code == 2 and "só pode ser usado junto com --ocr" in r.stderr
    assert not run_dirs(tmp_path / "o")


def test_ocr_admin_commands_have_no_alias(run_spdf):
    for name in ("c", "cc"):
        assert run_spdf(name).code == 2
