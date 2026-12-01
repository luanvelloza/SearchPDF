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
