"""Every code the window can receive has a text in textos.js, and no text talks about the
terminal (013 contracts/ui.md §4, contracts/bridge.md §9, FR-024, FR-028, SC-010)."""

import re
from pathlib import Path

import pytest

from spdf.shared.contracts import FailureReason, UnconfirmedReason

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "src" / "spdf" / "gui" / "web" / "js"
TEXTOS = WEB / "textos.js"


def _without_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def _object(name: str) -> dict[str, str]:
    """The keys and texts of ``const <name> = { ... };`` in textos.js."""
    source = TEXTOS.read_text(encoding="utf-8")
    match = re.search(rf"const {name} = \{{(.*?)\n  \}};", source, flags=re.S)
    assert match, name
    body = match.group(1)
    return {k: v for k, v in re.findall(r'^\s+(\w+):\s*"((?:[^"\\]|\\.)*)",?\s*$', body,
                                        flags=re.M)}


def _search_codes() -> set[str]:
    requests = (ROOT / "src/spdf/search/requests.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'SearchUsageError\(\s*(?:"\w+"|None|exc\.field),\s*"(\w+)"',
                           requests))
    for pair in re.findall(r'code = "(\w+)" if .* else "(\w+)"', requests):
        codes |= set(pair)
    config = (ROOT / "src/spdf/search/config_admin.py").read_text(encoding="utf-8")
    codes |= set(re.findall(r'code="(\w+)"', config))
    return codes


def _bridge_codes() -> set[str]:
    codes: set[str] = set()
    for path in (ROOT / "src/spdf/gui").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        codes |= set(re.findall(r'(?:BridgeError|RunRefused)\(\s*"(\w+)"',
                                text))
        codes |= set(re.findall(r'SearchUsageError\("\w+", "(\w+)"', text))
        codes |= set(re.findall(r'"code": "(\w+)"', text))
    contract = (ROOT / "specs/013-gui/contracts/bridge.md").read_text(encoding="utf-8")
    codes |= set(re.findall(r'code: "(\w+)"', contract))
    codes |= set(re.findall(r'"code": "(\w+)"', contract))
    table = re.search(r"\| `code` \| `field` \| Quando \|\n(.*?)\n\n", contract, flags=re.S)
    assert table, "the validate table of contracts/bridge.md"
    for row in re.findall(r"(?m)^\| (`\w+`(?:, `\w+`)*) \|", table.group(1)):
        codes |= set(re.findall(r"`(\w+)`", row))
    return codes


def test_the_dictionaries_are_read():
    assert "term_empty" in _object("erros") and "WRITE_ERROR" in _object("motivos")
    assert {"term_empty", "regex_invalid", "output_inside_input"} <= _search_codes()
    assert {"busy", "unexpected", "list_unusable", "exists"} <= _bridge_codes()


def test_every_failure_reason_has_a_text():
    motivos = _object("motivos")
    assert {r.name for r in FailureReason} <= set(motivos)


def test_every_reason_of_a_list_has_a_text():
    assert {r.name for r in UnconfirmedReason} <= set(_object("naoConfere"))


def test_every_search_usage_code_has_a_text():
    missing = _search_codes() - set(_object("erros"))
    assert not missing


def test_every_bridge_code_has_a_text():
    missing = _bridge_codes() - set(_object("erros"))
    assert not missing


_ACTION = re.compile(r"\b(Confira|Escolha|Tente|Procure|Abra|Inclua|Apague|Desligue|Use)\b")


@pytest.mark.parametrize("name, key", [("motivos", "WRITE_ERROR"), ("resumo", "semPdfsDica")])
def test_these_texts_say_what_to_do(name, key):
    assert _ACTION.search(_object(name)[key])  # SC-010


# --previa and --previa-menor are the CSS variables of the width of the page beside the list.
_FORBIDDEN = re.compile(r"terminal|linha de comando|spdf config|--(?!previa(?:-menor)?\b)[a-z]",
                        re.IGNORECASE)


@pytest.mark.parametrize("path", sorted(WEB.glob("*.js")), ids=lambda p: p.name)
def test_no_text_mentions_the_command_line(path):
    text = _without_comments(path.read_text(encoding="utf-8"))
    found = [m.group(0) for m in _FORBIDDEN.finditer(text)]
    assert not found, found
