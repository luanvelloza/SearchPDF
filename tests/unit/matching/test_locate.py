"""Where the target is in the page text, for the highlight of the window (013 research R9)."""

import pytest

from spdf.matching import build_fuzzy_matcher, build_matcher, locate
from spdf.shared import MatchMode, PageText

N, E, R = MatchMode.NORMALIZED, MatchMode.EXACT, MatchMode.REGEX


def _found(mode, target, threshold, text) -> list[str]:
    spans = locate(mode, target, threshold, text)
    assert spans == sorted(spans) and all(0 <= a < b <= len(text) for a, b in spans)
    return [text[a:b] for a, b in spans]


@pytest.mark.parametrize("mode, target, text, expected", [
    (N, "maria jose", "Recibo de MARIA JOSÉ, ref. março. maria  jose.", ["MARIA JOSÉ", "maria  jose"]),
    (N, "maria jose", "funcionário Maria\r\nJosé, março", ["Maria\r\nJosé"]),
    (N, "maria jose", "outra pessoa", []),
    (E, "MARIA JOSÉ", "MARIA JOSÉ e maria josé e MARIA JOSÉ", ["MARIA JOSÉ", "MARIA JOSÉ"]),
    (R, r"\d{3}\.\d{3}", "CPF 123.456 e 789.000", ["123.456", "789.000"]),
    (R, "x*", "abc", []),  # an empty match is not a match
], ids=["accents", "line-break", "absent", "exact", "regex", "regex-empty"])
def test_every_occurrence_in_the_original_text(mode, target, text, expected):
    assert _found(mode, target, None, text) == expected


def test_approximate_only_when_there_is_no_exact_one():
    misread = "Funcionário: MARlA JOSE DA SlLVA\nfim"
    assert _found(N, "maria jose da silva", None, misread) == []
    assert _found(N, "maria jose da silva", 85, misread) == ["MARlA JOSE DA SlLVA"]
    both = misread + "\nMARIA JOSÉ DA SILVA"
    assert _found(N, "maria jose da silva", 85, both) == ["MARIA JOSÉ DA SILVA"]


def test_several_approximate_ones():
    text = "Mraia Jose da Silva\noutra linha\nMARlA JOSE DA SlLVA"
    assert _found(N, "maria jose da silva", 80, text) == ["Mraia Jose da Silva",
                                                          "MARlA JOSE DA SlLVA"]


def test_the_first_one_is_what_the_search_reports():
    text = "nada\nMaria José Silva\nmaria jose da silva"
    page = PageText(1, text)
    match = build_matcher(N, "maria jose da silva").match_page(page)
    assert match is not None and _found(N, "maria jose da silva", 85, text)[0] == match.snippet
    from spdf.matching.normalize import NormalizedText

    text = "Recibo de Maria José Silva"
    fuzzy = build_fuzzy_matcher("maria jose da silva", 85).match(1, NormalizedText.of(text))
    assert _found(N, "maria jose da silva", 85, text) == [fuzzy.snippet]


def test_targets_the_fuzzy_search_never_takes():
    assert _found(N, "jo", 50, "ja esteve aqui") == []  # fewer than 3 letters (003 FR-007)
    assert _found(E, "Maria", 50, "Marla") == []        # only with the tolerant comparison
