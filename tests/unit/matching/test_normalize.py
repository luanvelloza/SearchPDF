from spdf.matching.normalize import normalize, normalize_with_map


def test_accents_case_and_spaces():
    assert normalize("  MARIA   JOSÉ ") == "maria jose"
    assert normalize("Conceição") == "conceicao"


def test_line_breaks_and_nbsp_collapse_to_one_space():
    assert normalize("Maria\r\nJosé") == "maria jose"
    assert normalize("Maria  José") == "maria jose"


def test_index_map_points_back_to_original():
    original = "Nome: MARIA  JOSÉ DA SILVA"
    norm, idx = normalize_with_map(original)
    start = norm.index("maria jose")
    end = start + len("maria jose") - 1
    assert original[idx[start]: idx[end] + 1] == "MARIA  JOSÉ"


def test_normalized_text_and_words():
    """003: a page normalized once, with word positions (research R3)."""
    from spdf.matching.normalize import NormalizedText, normalized_words

    page = NormalizedText.of("Funcionário:  MARIA\nJOSÉ")
    assert page.norm == "funcionario: maria jose"
    assert page.text[page.index[page.norm.index("jose")]] == "J"
    assert normalized_words(page.norm) == [(0, 12, "funcionario:"), (13, 18, "maria"),
                                           (19, 23, "jose")]
