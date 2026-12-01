"""extract and check-ocr with config.toml (specs/009-config contracts/cli-ocr-config.md)."""

from tests.conftest import needs_rapidocr, needs_windows_ocr, run_dirs


def _base(ocr_tree, out):
    return ("e", "-t", "maria jose", "-i", str(ocr_tree.root), "-o", str(out))


# -- US1 (T018) -------------------------------------------------------------------------
@needs_rapidocr
@needs_windows_ocr
def test_engine_from_config_and_cli_override(ocr_tree, run_spdf, write_config, tmp_path):
    write_config('[ocr]\nengine = "rapidocr"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "a"), "--include", "*ponto_marco*", "--ocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "passaram pelo OCR (rapidocr)" in r.stdout
    r = run_spdf(*_base(ocr_tree, tmp_path / "b"), "--include", "*ponto_marco*", "--ocr",
                 "--ocr-engine", "windows")
    assert r.code == 0, r.stdout + r.stderr
    assert "passaram pelo OCR (windows)" in r.stdout
    assert run_spdf("config", "get", "ocr.engine").stdout.strip() == "rapidocr"


def test_stored_engine_without_ocr_is_not_an_error(ocr_tree, run_spdf, write_config, tmp_path):
    write_config('[ocr]\nengine = "rapidocr"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "o"))
    assert r.code == 0, r.stdout + r.stderr  # maria is on the text PDF
    assert "passaram pelo OCR" not in r.stdout
    assert "Use --ocr para incluí-las" in r.stdout


def test_engine_from_config_not_installed_is_refused(ocr_tree, run_spdf, write_config, tmp_path):
    write_config('[ocr]\nengine = "naoexiste"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "o"), "--ocr")
    assert r.code == 2
    assert "desconhecido: naoexiste" in r.stderr
    assert "ocr.engine" in r.stderr and "spdf config set ocr.engine" in r.stderr
    assert not run_dirs(tmp_path / "o")


@needs_rapidocr
def test_check_ocr_marks_the_engine_from_config(run_spdf, write_config):
    write_config('[ocr]\nengine = "rapidocr"\n')
    r = run_spdf("check-ocr")
    assert r.code == 0, r.stdout + r.stderr
    line = next(x for x in r.stdout.splitlines() if " rapidocr " in x)
    assert "(padrão, da configuração)" in line
    windows = next(x for x in r.stdout.splitlines() if " windows " in x)
    assert "padrão" not in windows


def test_check_ocr_with_missing_engine_from_config(run_spdf, write_config):
    write_config('[ocr]\nengine = "naoexiste"\n')
    r = run_spdf("check-ocr")
    assert r.code == 1
    line = next(x for x in r.stdout.splitlines() if " naoexiste " in x)
    assert "✖" in line and "(padrão, da configuração)" in line


# -- US3 (T031) -------------------------------------------------------------------------
@needs_windows_ocr
def test_cache_limit_from_config_is_enforced(ocr_tree, run_spdf, write_config, isolated_ocr_cache,
                                             tmp_path):
    from tests.unit.search.test_config_admin import _fill_cache

    _fill_cache(isolated_ocr_cache, tmp_path, 120)
    write_config('[ocr]\ncache_max = "100MB"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "o"), "--ocr")
    assert r.code == 0, r.stdout + r.stderr
    cache_files = [p for p in isolated_ocr_cache.iterdir() if p.name.startswith("ocr-cache")]
    assert sum(p.stat().st_size for p in cache_files if not p.name.endswith("-shm")) <= 100 * 1024 ** 2
    r = run_spdf("check-ocr")
    assert "de 100,0 MB" in r.stdout
