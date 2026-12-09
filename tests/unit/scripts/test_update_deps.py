"""scripts/update_deps.py (005, research R5, contracts/maintenance.md).

data-model.md: Quarentena.exclude-newer, Quarentena.exclude-newer-package.
"""

import tomllib
from datetime import datetime, timedelta, timezone

import pytest

PYPROJECT = '''[project]
name = "spdf"
dependencies = [
    "rich>=15.0.0,<16",
    "typer>=0.29.2,<0.30",  # comment kept
]

[project.optional-dependencies]
rapidocr = ["onnxruntime>=1.32.0,<2"]
windows-ocr = ["winrt-Windows.Foundation>=4!10.0.28000.2957,<5!0; sys_platform == 'win32'"]

[dependency-groups]
dev = ["reportlab>=5.1", {include-group = "audit"}]
audit = ["pip-audit>=2.9"]

[tool.uv]
# Quarantine: never versions newer than this date (research R5).
exclude-newer = "2026-11-01T00:00:00Z"
required-version = ">=0.13.13"
'''


def lock(*packages):
    lines = ["version = 1", ""]
    for name, version in packages:
        lines += ["[[package]]", f'name = "{name}"', f'version = "{version}"',
                  'source = { registry = "https://pypi.org/simple" }', ""]
    lines += ["[[package]]", 'name = "spdf"', 'version = "0.9.0"', 'source = { editable = "." }']
    return "\n".join(lines)


# -- quarantine (Quarentena.exclude-newer) -----------------------------------------------------
def test_quarantine_is_seven_days_before_today_in_utc(update_deps):
    assert update_deps.quarantine_date(datetime(2026, 12, 8, 12, tzinfo=timezone.utc)) == \
        "2026-12-01T00:00:00Z"
    late_evening_in_brazil = datetime(2026, 12, 8, 23, 30, tzinfo=timezone(timedelta(hours=-3)))
    assert update_deps.quarantine_date(late_evening_in_brazil) == "2026-12-02T00:00:00Z"


def test_set_exclude_newer_keeps_the_rest_of_the_file(update_deps):
    text = update_deps.set_exclude_newer(PYPROJECT, "2026-12-01T00:00:00Z")
    assert 'exclude-newer = "2026-12-01T00:00:00Z"' in text
    assert "# Quarantine: never versions newer" in text and "# comment kept" in text
    assert text.replace("2026-12-01", "2026-11-01") == PYPROJECT


def test_set_exclude_newer_without_the_line_is_an_error(update_deps):
    with pytest.raises(update_deps.UpdateError, match="exclude-newer"):
        update_deps.set_exclude_newer("[tool.uv]\n", "2026-12-01T00:00:00Z")


# -- security fix inside the quarantine (Quarentena.exclude-newer-package) -------------------------
def test_security_adds_a_per_package_date(update_deps):
    text = update_deps.add_security_exception(PYPROJECT, "Rich", "2026-12-07")
    uv = tomllib.loads(text)["tool"]["uv"]
    assert uv["exclude-newer-package"] == {"rich": "2026-12-07T23:59:59Z"}
    assert uv["exclude-newer"] == "2026-11-01T00:00:00Z"
    text = update_deps.add_security_exception(text, "typer", "2026-12-06")
    assert tomllib.loads(text)["tool"]["uv"]["exclude-newer-package"] == {
        "rich": "2026-12-07T23:59:59Z", "typer": "2026-12-06T23:59:59Z"}


@pytest.mark.parametrize("value", ["rich", "rich=ontem", "=2026-12-07"])
def test_security_argument_is_validated(update_deps, value):
    with pytest.raises(update_deps.UpdateError, match="--security"):
        update_deps.parse_security(value)


# -- summary of what changed ------------------------------------------------------------------
def test_summary_between_two_locks(update_deps):
    old = lock(("rich", "15.0.0"), ("typer", "0.29.2"), ("markdown-it-py", "4.0.0"), ("gone", "1"),
               ("reportlab", "5.1.2"))
    new = lock(("rich", "15.1.0"), ("typer", "0.29.2"), ("markdown-it-py", "4.0.1"), ("new", "2"),
               ("reportlab", "5.1.3"))
    lines = update_deps.summarize(update_deps.parse_lock(old), update_deps.parse_lock(new),
                                  update_deps.direct_names(PYPROJECT))
    assert lines[0] == "Atualizadas: 3"
    assert any(line.split() == ["reportlab", "5.1.2", "→", "5.1.3"] for line in lines)  # a tool
    assert any(line.split() == ["rich", "15.0.0", "→", "15.1.0"] for line in lines)
    assert any(line.split() == ["markdown-it-py", "4.0.0", "→", "4.0.1", "(indireta)"]
               for line in lines)
    assert "Novas: new 2" in lines and "Removidas: gone 1" in lines
    assert not any("typer" in line for line in lines)


def test_summary_without_changes(update_deps):
    same = update_deps.parse_lock(lock(("rich", "15.0.0")))
    assert update_deps.summarize(same, same, set()) == ["Nenhuma atualização."]


# -- versions outside the tested range ---------------------------------------------------------
def test_out_of_range(update_deps):
    latest = {"rich": "15.2.0", "typer": "0.30.1", "onnxruntime": "2.0.0",
              "winrt-windows-foundation": "4!10.0.29000.1", "markdown-it-py": "9.0"}
    assert update_deps.out_of_range(latest, PYPROJECT) == [
        ("onnxruntime", "2.0.0"), ("typer", "0.30.1")]
