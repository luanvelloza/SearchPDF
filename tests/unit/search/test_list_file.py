"""Where find --csv writes (folder -> automatic name) and the early folder check."""

from spdf.search import blocking_file, list_file
from spdf.shared import MatchMode


def test_a_file_path_is_kept(tmp_path):
    target = tmp_path / "listas" / "lista.csv"
    assert list_file(target, "maria jose", MatchMode.NORMALIZED) == target


def test_an_existing_folder_gets_an_automatic_name(tmp_path):
    assert (list_file(tmp_path, "Maria José", MatchMode.NORMALIZED)
            == tmp_path / "lista-Maria-José.csv")
    assert list_file(tmp_path, r"\d{3}", MatchMode.REGEX) == tmp_path / "lista-regex.csv"


def test_a_path_typed_as_folder_gets_an_automatic_name(tmp_path):
    folder = tmp_path / "nova"
    assert (list_file(folder, "maria jose", MatchMode.NORMALIZED, as_folder=True)
            == folder / "lista-maria-jose.csv")


def test_blocking_file(tmp_path):
    a_file = tmp_path / "x.txt"
    a_file.write_text("x")
    assert blocking_file(a_file / "sub" / "lista.csv") == a_file
    assert blocking_file(tmp_path / "nova" / "lista.csv") is None
