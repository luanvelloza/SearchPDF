import pytest

from spdf.matching import build_matcher
from spdf.shared import MatchMode, PageText


def _m(mode: MatchMode, target: str, text: str):
    return build_matcher(mode, target).match_page(PageText(2, text))


def test_exact_is_literal():
    assert _m(MatchMode.EXACT, "Maria Jose", "Nome: MARIA JOSÉ") is None
    m = _m(MatchMode.EXACT, "MARIA JOSÉ", "Nome: MARIA JOSÉ DA SILVA")
    assert m is not None and m.snippet == "MARIA JOSÉ" and m.page_number == 2


def test_exact_does_not_cross_line_breaks():
    assert _m(MatchMode.EXACT, "Maria José", "Maria\r\nJosé") is None


def test_regex_on_original_text():
    m = _m(MatchMode.REGEX, r"\d{3}\.\d{3}\.\d{3}-\d{2}", "CPF: 123.456.789-00   Cargo")
    assert m is not None and m.snippet == "123.456.789-00"
    assert _m(MatchMode.REGEX, r"(?i)maria\s+jos", "MARIA\r\nJOSÉ") is not None


def test_regex_that_only_matches_empty_text_does_not_match():
    assert _m(MatchMode.REGEX, r"x*", "abc") is None


def test_invalid_regex_raises():
    with pytest.raises(ValueError):
        build_matcher(MatchMode.REGEX, "(sem fechar")
