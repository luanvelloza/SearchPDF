"""Fuzzy matcher (specs/003-fuzzy-search research R2/R4, data-model FuzzyMatcher)."""

import random

import pytest

from spdf.matching import build_fuzzy_matcher
from spdf.matching.normalize import NormalizedText
from spdf.shared import MatchKind

TERM = "maria jose da silva"


def fz(term: str, text: str, threshold: int = 85):
    return build_fuzzy_matcher(term, threshold).match(7, NormalizedText.of(text))


# -- US1: letters (T006) ----------------------------------------------------------------
@pytest.mark.parametrize("term,text,snippet,minimum", [
    (TERM, "Funcionário: MARlA JOSE DA SlLVA mat 1", "MARlA JOSE DA SlLVA", 85),
    (TERM, "Funcionário: Mraia Jose da Silva", "Mraia Jose da Silva", 90),
    ("luiz carlos", "Nome: Luis Carlos", "Luis Carlos", 85),
])
def test_misread_names_are_approximate(term, text, snippet, minimum):
    m = fz(term, text)
    assert m is not None and m.page_number == 7
    assert m.kind is MatchKind.APPROXIMATE
    assert m.snippet == snippet  # original text, with its case and accents
    assert minimum <= m.similarity <= 100


@pytest.mark.parametrize("term,text", [
    (TERM, "Funcionário: MARIA JOSE DA SOUZA"),   # another surname
    ("jose", "Nome: Josefa Lima"),                 # longer, different name
    (TERM, "FOLHA DE PAGAMENTO - Funcionário número 3"),
])
def test_other_people_are_not_found(term, text):
    assert fz(term, text) is None


def test_a_decoy_on_the_same_page_is_skipped():
    page = "Dependente: MARIA JOSEFA DA SILVA. Funcionário: MARlA JOSE DA SlLVA"
    m = fz(TERM, page)
    assert m is not None and m.snippet == "MARlA JOSE DA SlLVA"


def test_threshold_border():
    m = fz(TERM, "MARlA JOSE DA SlLVA")
    assert m is not None
    assert fz(TERM, "MARlA JOSE DA SlLVA", threshold=m.similarity) is not None
    assert fz(TERM, "MARlA JOSE DA SlLVA", threshold=m.similarity + 1) is None


def test_digit_words_must_be_equal():
    """FR-004 from the first delivery (analysis I1)."""
    assert fz("maria jose 4471", "MARlA JOSE 4471 recibo") is not None
    assert fz("maria jose 4471", "MARIA JOSE 4472 recibo") is None


# -- SC-001: generated OCR-like variants ------------------------------------------------
NAMES = [
    "maria jose da silva", "joao carlos pereira", "ana paula dos santos", "francisco de oliveira",
    "antonio marcos ferreira", "luciana aparecida rocha", "jose roberto almeida",
    "fernanda cristina gomes", "paulo henrique barbosa", "juliana ribeiro de souza",
    "carlos eduardo martins", "patricia helena cardoso", "ricardo augusto teixeira",
    "adriana beatriz moreira", "marcelo vinicius araujo", "simone regina correia",
    "rodrigo fernandes lima", "camila andrade nunes", "eduardo henrique castro",
    "beatriz carolina mendes",
]
OTHER_SURNAMES = {"silva": "souza", "pereira": "barbosa", "santos": "lima", "oliveira": "mendes",
                  "ferreira": "gomes", "rocha": "nunes", "almeida": "castro", "gomes": "rocha",
                  "barbosa": "pereira", "souza": "silva", "martins": "araujo", "cardoso": "moreira",
                  "teixeira": "martins", "moreira": "cardoso", "araujo": "teixeira",
                  "correia": "almeida", "lima": "santos", "nunes": "rocha", "castro": "andrade",
                  "mendes": "correia"}
CONNECTORS = {"de", "da", "do", "das", "dos", "e"}


def _variants(name: str, rnd: random.Random) -> list[str]:
    words = name.split()
    core = [i for i, w in enumerate(words) if w not in CONNECTORS and len(w) >= 4]
    out = []
    i = rnd.choice(core)
    w = words[i]
    k = rnd.randrange(1, len(w) - 1)
    out.append(" ".join(words[:i] + [w[:k] + "l" + w[k + 1:]] + words[i + 1:]))      # 1 letter
    out.append(" ".join(words[:i] + [w[:k] + w[k + 1] + w[k] + w[k + 2:]] + words[i + 1:]))  # swap
    out.append(" ".join(words[:i] + [w[:k] + w[k + 1:]] + words[i + 1:]))             # dropped
    out.append(" ".join(words[:i] + [w[:k] + " " + w[k:]] + words[i + 1:]))           # split
    out.append("".join(words[:2]) + " " + " ".join(words[2:]))                        # joined
    j = rnd.choice([c for c in core if c != i] or core)
    two = list(words)
    two[i] = w[:k] + "l" + w[k + 1:]
    v = two[j]
    two[j] = v[:1] + "x" + v[2:] if j != i else v
    out.append(" ".join(two))                                                          # 2 letters
    return out  # the "no connector" variant is checked with US3 (connectors are optional)


def test_sc001_at_least_90_percent_of_ocr_like_variants_are_found():
    rnd = random.Random(3)
    total = found = 0
    for name in NAMES:
        for variant in _variants(name, rnd):
            total += 1
            found += fz(name, f"Funcionário: {variant.upper()} - recibo") is not None
    assert found / total >= 0.90, f"{found}/{total}"


def test_sc001_a_different_surname_is_never_found():
    for name in NAMES:
        last = name.split()[-1]
        other = name.rsplit(" ", 1)[0] + " " + OTHER_SURNAMES[last]
        assert fz(name, f"Funcionário: {other.upper()}") is None, other


# -- US2: numbers and short terms (T018) ------------------------------------------------
def test_ids_with_letters_and_cpfs_must_be_equal():
    assert fz("matricula a1234", "Matrícula A1234") is not None
    assert fz("matricula a1234", "Matrícula A1235") is None
    assert fz("maria jose 123.456.789-09", "MARlA JOSE 123.456.789-08") is None


def test_fuzzy_applicable_and_skip_reason():
    from spdf.matching import fuzzy_applicable, fuzzy_skip_reason

    assert fuzzy_applicable(TERM)
    for term, reason in (("jo", "short_term"), ("a1", "short_term"),
                         ("123.456.789-09", None), ("4471", None)):
        assert not fuzzy_applicable(term)
        assert fuzzy_skip_reason(term) == reason


# -- US3: spaces and connectors (T022) --------------------------------------------------
@pytest.mark.parametrize("text", [
    "Funcionário: MariaJose da Silva", "Funcionário: Ma ria Jose da Silva",
    "Funcionário: Maria José Silva", "Funcionário: Maria José de Silva",
    "Funcionário: MARIA JOSE DO SILVA",
])
def test_spacing_or_connector_only_differences_are_approximate_at_100(text):
    m = fz(TERM, text)
    assert m is not None and m.kind is MatchKind.APPROXIMATE and m.similarity == 100


def test_connectors_do_not_count_in_the_word_tolerance():
    assert fz("ana paula dos santos", "ANA PAULA SANTOS LIMA") is not None
    assert fz("francisco de oliveira", "Francisco Olivera") is not None  # 1 letter + no "de"


def test_connector_only_term_has_no_fuzzy():
    from spdf.matching import fuzzy_applicable, fuzzy_skip_reason

    assert not fuzzy_applicable("de da")
    assert fuzzy_skip_reason("de da") is None
    assert fz("de da", "de da do") is None


def test_sc001_variants_without_connector():
    found = 0
    for name in NAMES:
        variant = " ".join(w for w in name.split() if w not in CONNECTORS)
        found += fz(name, f"Funcionário: {variant.upper()}") is not None
    assert found == len(NAMES)
