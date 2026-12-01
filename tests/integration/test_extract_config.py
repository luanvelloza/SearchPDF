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


# -- US4 (T037) -------------------------------------------------------------------------
@needs_windows_ocr
def test_ocr_always_on_from_config(ocr_tree, run_spdf, write_config, tmp_path):
    write_config('[ocr]\nenabled = true\nrotate = "none"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "a"), "-q")
    assert r.code == 0, r.stdout + r.stderr
    assert "ℹ OCR ligado pela configuração (ocr.enabled)" in r.stdout
    assert "via OCR" in r.stdout
    r = run_spdf(*_base(ocr_tree, tmp_path / "b"), "--ocr-dpi", "200")  # allowed: OCR is on
    assert r.code == 0, r.stdout + r.stderr


def test_no_ocr_gives_the_result_without_ocr(ocr_tree, run_spdf, write_config, tmp_path):
    plain = run_spdf(*_base(ocr_tree, tmp_path / "a"))
    write_config("[ocr]\nenabled = true\n")
    r = run_spdf(*_base(ocr_tree, tmp_path / "b"), "--no-ocr")
    assert r.code == plain.code == 0, r.stdout + r.stderr
    assert "passaram pelo OCR" not in r.stdout and "OCR ligado pela configuração" not in r.stdout
    pick = lambda out: [x for x in out.splitlines() if "páginas encontradas" in x]  # noqa: E731
    assert pick(r.stdout) == pick(plain.stdout)


def test_on_off_usage_errors(ocr_tree, run_spdf, write_config, tmp_path):
    out = tmp_path / "o"
    r = run_spdf(*_base(ocr_tree, out), "--ocr", "--no-ocr")
    assert r.code == 2 and "--ocr e --no-ocr não podem ser usados juntos." in r.stderr
    r = run_spdf(*_base(ocr_tree, out), "--no-ocr", "--ocr-dpi", "400")
    assert r.code == 2 and "--ocr-dpi não pode ser usado com --no-ocr." in r.stderr
    write_config('[ocr]\nrotate = "cw"\ndpi = 400\n')  # stored keys, OCR off: no error
    r = run_spdf(*_base(ocr_tree, out))
    assert r.code == 0 and "passaram pelo OCR" not in r.stdout


def test_ocr_from_config_with_missing_engine(ocr_tree, run_spdf, write_config, tmp_path):
    write_config('[ocr]\nenabled = true\nengine = "naoexiste"\n')
    r = run_spdf(*_base(ocr_tree, tmp_path / "o"))
    assert r.code == 2
    assert "--no-ocr" in r.stderr and "spdf config reset ocr.enabled" in r.stderr


# -- US5 (T044) -------------------------------------------------------------------------
def test_invalid_entries_warn_and_the_search_goes_on(ocr_tree, run_spdf, write_config, tmp_path):
    plain = run_spdf(*_base(ocr_tree, tmp_path / "a"), "-q")
    write_config('[ocr]\ndpi = 5000\ncor = "azul"\n')
    log = tmp_path / "logs" / "run.log"
    r = run_spdf(*_base(ocr_tree, tmp_path / "b"), "-q", "--log", str(log))
    assert r.code == plain.code == 0, r.stdout + r.stderr
    warnings = [x for x in r.stderr.splitlines() if x.startswith("⚠")]
    assert warnings == [
        "⚠ Configuração: valor inválido para ocr.dpi (5000): aceito inteiro de 72 a 600. Usando 300.",
        "⚠ Configuração: chave desconhecida 'ocr.cor' ignorada.",
    ]
    assert log.read_text(encoding="utf-8").count("config-warning") == 2


def test_unreadable_file_warns_in_extract_and_check_ocr(ocr_tree, run_spdf, write_config, tmp_path):
    write_config("[ocr")
    r = run_spdf(*_base(ocr_tree, tmp_path / "o"))
    assert r.code == 0 and "⚠ Configuração ignorada:" in r.stderr
    r = run_spdf("check-ocr")
    assert "⚠ Configuração ignorada:" in r.stderr and "de 1,0 GB" in r.stdout
    r = run_spdf("clear-cache")
    assert r.code == 0 and "Configuração" not in r.stdout + r.stderr
