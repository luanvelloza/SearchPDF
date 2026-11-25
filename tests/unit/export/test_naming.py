from datetime import datetime
from pathlib import Path, PurePath

from spdf.export.naming import candidates, output_file_name, run_dir_name, sanitize_term
from spdf.shared import MatchMode


def test_sanitize_term():
    assert sanitize_term("maria jose", MatchMode.NORMALIZED) == "maria-jose"
    assert sanitize_term("Maria  José", MatchMode.EXACT) == "Maria-José"
    assert sanitize_term('a<b>c:"d"/e\\f|g?h*', MatchMode.NORMALIZED) == "a_b_c__d__e_f_g_h_"
    assert len(sanitize_term("x" * 100, MatchMode.NORMALIZED)) == 40
    assert sanitize_term(r"\d{3}\.\d{3}", MatchMode.REGEX) == "regex"


def test_run_dir_name_uses_minutes():
    assert run_dir_name("maria-jose", datetime(2026, 11, 25, 9, 30, 59)) == (
        "spdf_maria-jose_2026-11-25_0930"
    )


def test_output_file_name():
    rel = PurePath("2025/03-Marco/folha_lote2.pdf")
    assert output_file_name(rel, "maria-jose") == "folha_lote2-maria-jose.pdf"
    assert output_file_name(rel, "maria-jose", page=47) == "folha_lote2-maria-jose-p047.pdf"
    assert output_file_name(rel, "maria-jose", page=1234) == "folha_lote2-maria-jose-p1234.pdf"


def test_long_names_shorten_only_the_original_part():
    name = output_file_name(PurePath("x" * 300 + ".pdf"), "maria-jose", page=3)
    assert len(name) <= 200
    assert name.endswith("-maria-jose-p003.pdf")


def test_candidates_follow_windows_style():
    gen = candidates(Path("C:/saida/folha-maria-jose.pdf"))
    assert [p.name for p in (next(gen), next(gen), next(gen))] == [
        "folha-maria-jose.pdf",
        "folha-maria-jose (2).pdf",
        "folha-maria-jose (3).pdf",
    ]
    gen = candidates(Path("C:/saida/spdf_maria_2026-11-25_0930"))
    assert [p.name for p in (next(gen), next(gen))] == [
        "spdf_maria_2026-11-25_0930",
        "spdf_maria_2026-11-25_0930 (2)",
    ]
