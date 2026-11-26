"""Feature 008 — command aliases (specs/008-command-aliases/contracts/cli-aliases.md)."""

from spdf.cli.aliases import ALIASES
from spdf.cli.app import app
from tests.conftest import page_texts, run_dirs

PLANNED = {"e": "extract", "f": "find", "i": "index"}


def test_alias_map_is_the_planned_one():
    assert ALIASES == PLANNED
    registered = {cmd.name for cmd in app.registered_commands} | {
        cmd.callback.__name__ for cmd in app.registered_commands if cmd.name is None
    }
    assert not registered & set(ALIASES), "a subcommand cannot use a reserved letter as its name"


def test_e_is_identical_to_extract(clean_tree, run_spdf, tmp_path):
    base = ("-t", "maria jose", "-i", str(clean_tree.root), "-w", "2")
    short = run_spdf("e", *base, "-o", str(tmp_path / "a"))
    full = run_spdf("extract", *base, "-o", str(tmp_path / "b"))
    assert short.code == full.code == 0
    [a], [b] = run_dirs(tmp_path / "a"), run_dirs(tmp_path / "b")
    names = sorted(p.name for p in a.iterdir())
    assert names == sorted(p.name for p in b.iterdir())
    for name in names:
        if name.endswith(".pdf"):
            assert page_texts(a / name) == page_texts(b / name)
    strip = lambda s: s.replace(str(a), "").replace(str(b), "")  # noqa: E731
    assert strip(short.stdout) == strip(full.stdout)


def test_usage_errors_are_identical(clean_tree, run_spdf):
    short = run_spdf("e", "-i", str(clean_tree.root))
    full = run_spdf("extract", "-i", str(clean_tree.root))
    assert short.code == full.code == 2
    assert short.stderr == full.stderr


def test_help_shows_the_shortcut(run_spdf):
    r = run_spdf("--help")
    assert r.code == 0 and "Atalho: spdf e" in r.stdout
    sub = run_spdf("e", "--help")
    assert sub.code == 0 and "spdf extract" in sub.stdout and "--target" in sub.stdout


def test_reserved_letters_prefixes_and_case_are_errors(run_spdf):
    for name in ("f", "i", "ex", "ext", "E"):
        assert run_spdf(name).code == 2, name
