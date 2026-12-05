from pathlib import Path

from spdf.shared.paths import (
    clean_user_path,
    is_within,
    resolve,
    strip_extended,
    to_extended,
    typed_as_folder,
)


def test_trailing_quote_from_windows_is_removed():
    # "D:\RH\" typed in cmd/PowerShell arrives as D:\RH"
    assert clean_user_path('D:\\RH"') == "D:\\RH"
    assert clean_user_path('  "C:\\Caso 1"  ') == "C:\\Caso 1"


def test_drive_only_becomes_drive_root():
    assert clean_user_path('C:"') == "C:\\"


def test_to_extended_adds_prefix_once(tmp_path: Path):
    ext = to_extended(tmp_path)
    assert ext.startswith("\\\\?\\")
    assert to_extended(ext) == ext
    assert strip_extended(ext) == str(tmp_path)


def test_to_extended_unc():
    assert to_extended("\\\\server\\share\\x") == "\\\\?\\UNC\\server\\share\\x"
    assert strip_extended("\\\\?\\UNC\\server\\share\\x") == "\\\\server\\share\\x"


def test_is_within_basic_and_case_insensitive(tmp_path: Path):
    parent = tmp_path / "RH"
    assert is_within(parent, parent)
    assert is_within(parent / "2025" / "x.pdf", parent)
    assert is_within(Path(str(parent / "sub").upper()), parent)


def test_sibling_with_common_prefix_is_not_within(tmp_path: Path):
    assert not is_within(tmp_path / "RH2", tmp_path / "RH")


def test_resolve_handles_dotdot(tmp_path: Path):
    parent = tmp_path / "RH"
    parent.mkdir()
    assert is_within(resolve(tmp_path / "outra" / ".." / "RH" / "saida"), resolve(parent))


def test_long_paths_round_trip(tmp_path: Path):
    deep = tmp_path.joinpath(*(["nome_de_pasta_comprido_" * 3] * 4))
    assert len(str(deep)) > 260
    import os

    os.makedirs(to_extended(deep))
    assert os.path.isdir(to_extended(deep))
    assert is_within(deep, tmp_path)


def test_candidates_lives_in_shared_and_is_reexported(tmp_path: Path):
    """007: candidates() moved to spdf.shared so the report filter can use it (research R6)."""
    from itertools import islice

    from spdf import shared
    from spdf.export import naming

    assert naming.candidates is shared.candidates
    names = [p.name for p in islice(shared.candidates(tmp_path / "lista.csv"), 3)]
    assert names == ["lista.csv", "lista (2).csv", "lista (3).csv"]


def test_typed_as_folder():
    assert typed_as_folder("D:\\Listas\\") and typed_as_folder("D:/Listas/")
    assert typed_as_folder('D:\\Listas"')  # "D:\Listas\" typed with quotes on Windows
    assert not typed_as_folder("D:\\Listas") and not typed_as_folder("lista.csv")
    assert not typed_as_folder('"D:\\Caso 1\\lista.csv"')
