"""`spdf config` end to end (specs/009-config contracts/cli-config.md)."""


# -- US1 (T017) -------------------------------------------------------------------------
def test_set_and_get_engine(run_spdf, isolated_config):
    r = run_spdf("config", "set", "ocr.engine", "rapidocr")
    assert r.code == 0, r.stdout + r.stderr
    assert "✔ ocr.engine = rapidocr" in r.stdout
    assert f"Gravado em {isolated_config / 'config.toml'}" in r.stdout
    r = run_spdf("config", "get", "ocr.engine")
    assert r.code == 0 and r.stdout.strip() == "rapidocr"


def test_set_refusals_exit_2(run_spdf, isolated_config):
    r = run_spdf("config", "set", "ocr.engine", "xyz")
    assert r.code == 2 and "Motor de OCR desconhecido: xyz" in r.stderr
    r = run_spdf("config", "set", "ocr.engin", "x")
    assert r.code == 2 and "Você quis dizer ocr.engine?" in r.stderr
    assert not (isolated_config / "config.toml").exists()


def test_config_has_no_one_letter_alias(run_spdf):
    r = run_spdf("c")
    assert r.code == 2 and "No such command" in r.stderr


# -- US2 (T026) -------------------------------------------------------------------------
def test_listing_without_file(run_spdf, isolated_config):
    r = run_spdf("config")
    assert r.code == 0, r.stdout + r.stderr
    lines = r.stdout.splitlines()
    assert lines[0].split() == ["Chave", "Valor", "Origem", "Descrição"]
    engine = next(x for x in lines if x.startswith("ocr.engine"))
    assert engine.split()[:3] == ["ocr.engine", "windows", "padrão"]
    assert "ainda não existe" in r.stdout and str(isolated_config / "config.toml") in r.stdout
    assert "A linha de comando sempre vence a configuração" in r.stdout


def test_listing_after_set_and_resets(run_spdf, isolated_config):
    assert run_spdf("config", "set", "ocr.cache_max", "2GB").code == 0
    r = run_spdf("config")
    line = next(x for x in r.stdout.splitlines() if x.startswith("ocr.cache_max"))
    assert line.split()[:4] == ["ocr.cache_max", "2,0", "GB", "alterado"]
    assert f"Arquivo: {isolated_config / 'config.toml'}" in r.stdout
    assert "ainda não existe" not in r.stdout
    r = run_spdf("config", "reset", "ocr.cache_max")
    assert r.code == 0 and "✔ ocr.cache_max voltou ao padrão (1,0 GB)." in r.stdout
    assert run_spdf("config", "set", "ocr.dpi", "400").code == 0
    r = run_spdf("config", "reset", "--all")
    assert r.code == 0 and "✔ Configuração apagada; tudo voltou ao padrão." in r.stdout
    assert not (isolated_config / "config.toml").exists()


def test_backups_are_listed_and_removed(run_spdf, isolated_config):
    (isolated_config / "config.toml.bak").write_text("[ocr", encoding="utf-8")
    r = run_spdf("config")
    assert "Cópias de segurança: config.toml.bak (apague com: spdf config reset --all)" in r.stdout
    r = run_spdf("config", "reset", "--all")
    assert r.code == 0 and "1 cópia de segurança removida." in r.stdout
    assert list(isolated_config.iterdir()) == []


def test_reset_usage_errors(run_spdf):
    for args in (("reset",), ("reset", "ocr.engine", "--all")):
        r = run_spdf("config", *args)
        assert r.code == 2 and "Informe uma chave ou --all." in r.stderr


# -- US4 (T038) -------------------------------------------------------------------------
def test_enabled_and_ocr_keys(run_spdf):
    assert run_spdf("config", "set", "ocr.enabled", "sim").code == 0
    assert run_spdf("config", "get", "ocr.enabled").stdout.strip() == "sim"
    r = run_spdf("config", "set", "ocr.dpi", "1000")
    assert r.code == 2 and "inteiro de 72 a 600" in r.stderr
    r = run_spdf("config", "set", "ocr.rotate", "diagonal")
    assert r.code == 2 and "auto, cw, ccw, 180 ou none" in r.stderr


# -- US5 (T045) -------------------------------------------------------------------------
def test_unreadable_file_cycle(run_spdf, write_config, isolated_config):
    path = write_config("[ocr")
    r = run_spdf("config")
    assert r.code == 0 and "padrão" in r.stdout
    assert r.stderr.strip().startswith("⚠ Configuração ignorada:")
    r = run_spdf("config", "set", "ocr.dpi", "400")
    assert r.code == 1 and "não pôde ser lida" in r.stderr
    assert path.read_text(encoding="utf-8") == "[ocr"
    r = run_spdf("config", "reset", "--all")
    assert r.code == 0 and "config.toml.bak" in r.stdout and "O próximo" in r.stdout
    write_config("[ocr")
    r = run_spdf("config", "reset", "--all")
    assert "config.toml.2.bak" in r.stdout
    r = run_spdf("config", "reset", "--all")
    assert r.code == 0 and "2 cópias de segurança removidas." in r.stdout
    assert list(isolated_config.iterdir()) == []


def test_write_failure_exits_1(run_spdf, monkeypatch, tmp_path):
    blocker = tmp_path / "arquivo"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("SPDF_CONFIG_DIR", str(blocker / "spdf"))  # a folder below a file
    r = run_spdf("config", "set", "ocr.dpi", "400")
    assert r.code == 1 and "Não foi possível gravar" in r.stderr


# -- 003 US4 (T027) ---------------------------------------------------------------------
def test_fuzzy_keys(run_spdf):
    assert run_spdf("config", "set", "fuzzy.enabled", "sim").code == 0
    assert run_spdf("config", "get", "fuzzy.threshold").stdout.strip() == "85"
    r = run_spdf("config", "set", "fuzzy.threshold", "150")
    assert r.code == 2 and "inteiro de 0 a 100" in r.stderr


# -- 013: run.workers (research R10, contracts/cli.md §3) --------------------------------
def test_run_workers_key(run_spdf, isolated_config):
    r = run_spdf("config")
    line = next(x for x in r.stdout.splitlines() if x.startswith("run.workers"))
    assert line.split()[:3] == ["run.workers", "auto", "padrão"]
    assert run_spdf("config", "set", "run.workers", "2").code == 0
    assert run_spdf("config", "get", "run.workers").stdout.strip() == "2"
    line = next(x for x in run_spdf("config").stdout.splitlines() if x.startswith("run.workers"))
    assert line.split()[:3] == ["run.workers", "2", "alterado"]
    r = run_spdf("config", "set", "run.workers", "dois")
    assert r.code == 2
    assert ("✖ Valor inválido para run.workers: dois. Aceito: auto ou inteiro, 1 ou mais."
            in r.stderr)
    r = run_spdf("config", "reset", "run.workers")
    assert r.code == 0 and "✔ run.workers voltou ao padrão (auto)." in r.stdout
