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
