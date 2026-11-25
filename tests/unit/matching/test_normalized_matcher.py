import pytest

from spdf.matching import build_matcher
from spdf.shared import MatchMode, PageText


def _match(target: str, text: str):
    return build_matcher(MatchMode.NORMALIZED, target).match_page(PageText(7, text))


def test_finds_with_accents_case_and_line_break():
    m = _match("maria jose", "Recibo do funcionário Maria\r\nJosé, março")
    assert m is not None
    assert m.page_number == 7
    assert m.snippet == "Maria José"


def test_no_match():
    assert _match("maria jose", "FUNCIONÁRIO NÚMERO 3") is None


def test_repeated_term_gives_single_match():
    m = _match("maria", "MARIA ... maria ... Maria")
    assert m is not None and m.snippet == "MARIA"


def test_snippet_is_collapsed_and_capped():
    long_target = "palavra " * 40
    m = _match(long_target, ("PALAVRA\n" * 40))
    assert m is not None
    assert "\n" not in m.snippet
    assert len(m.snippet) <= 120


def test_target_that_normalizes_to_empty_is_rejected():
    with pytest.raises(ValueError):
        build_matcher(MatchMode.NORMALIZED, "́ ")
