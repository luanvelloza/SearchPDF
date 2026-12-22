"""Contract: root command (contracts/cli-extract.md § Comando raiz)."""

from spdf import __version__


def test_version_long_and_short(run_spdf):
    for flag in ("--version", "-V"):
        r = run_spdf(flag)
        assert r.code == 0
        assert r.stdout.strip() == f"spdf {__version__}"


def test_version_of_the_executable(run_spdf, executable_edition):
    """005 contract (cli-changes.md): the executable says so in --version."""
    for flag in ("--version", "-V"):
        r = run_spdf(flag)
        assert r.code == 0
        assert r.stdout.strip() == f"spdf {__version__} (executável)"


def test_version_of_the_app_of_the_store(run_spdf, tmp_path, monkeypatch):
    """014 contracts/cli.md §1: the app of the Store says so in --version."""
    from spdf.shared import current_edition

    path = tmp_path / "edition.json"
    path.write_text('{"name": "Microsoft Store", "engines": ["windows"]}', encoding="utf-8")
    monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
    current_edition.cache_clear()
    try:
        r = run_spdf("--version")
        assert r.code == 0 and r.stdout.strip() == f"spdf {__version__} (Microsoft Store)"
    finally:
        current_edition.cache_clear()


def test_help_without_arguments_exits_zero(run_spdf):
    for args in (("--help",), ("-h",), ()):
        r = run_spdf(*args)
        assert r.code == 0, r.stderr
        assert "Usage" in r.stdout
    # The list of subcommands ("extract") is asserted in test_extract_basic.py.


def test_help_lists_the_ocr_group(run_spdf):
    """011 contract: the main help lists extract, find, config and ocr."""
    r = run_spdf("--help")
    for name in ("extract", "find", "config", "ocr"):
        assert name in r.stdout, name


def test_unknown_subcommand_is_usage_error(run_spdf):
    assert run_spdf("nao-existe").code == 2
