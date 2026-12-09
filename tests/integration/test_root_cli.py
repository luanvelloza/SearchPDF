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
