"""InputGuard with several protected folders: the folders of the PDFs of a find list (010 R10)."""

from pathlib import Path

import pytest

from spdf.shared.guard import GuardViolation, InputGuard


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path]:
    a = tmp_path / "RH" / "2024"
    b = tmp_path / "RH" / "2025" / "Folha"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    return a, b


def test_every_folder_is_protected(folders, tmp_path):
    a, b = folders
    guard = InputGuard(a, b, from_list=True)
    for inside in (a / "saida", b, b / "x" / "y"):
        with pytest.raises(GuardViolation, match="dentro da pasta de um PDF da lista"):
            guard.validate_output_dir(inside)
        with pytest.raises(GuardViolation, match="O arquivo de log"):
            guard.validate_log_file(inside / "log.txt")
        with pytest.raises(GuardViolation, match="Gravação recusada"):
            guard.check_write_target(inside / "a.pdf")
    # Outside of both (also the common parent and a sibling): accepted.
    for outside in (tmp_path / "saida", tmp_path / "RH", tmp_path / "RH" / "2025" / "Ponto"):
        assert guard.validate_output_dir(outside) == outside.resolve()
        guard.check_write_target(outside / "a.pdf")


def test_the_message_names_the_folder_reached(folders):
    a, b = folders
    guard = InputGuard(a, b, from_list=True)
    with pytest.raises(GuardViolation) as exc:
        guard.validate_output_dir(b / "saida")
    assert str(b.resolve()) in str(exc.value) and str(a.resolve()) not in str(exc.value)
    assert "As pastas dos PDFs de origem são somente leitura" in str(exc.value)


def test_repeated_and_nested_folders_are_reduced(folders):
    a, b = folders
    guard = InputGuard(b, a, a, b / "sub", from_list=True)
    assert guard.folders == tuple(sorted({a.resolve(), b.resolve()}, key=lambda p: str(p)))
    assert guard.input_dir == b.resolve()  # the first one given, for the current uses


def test_a_single_folder_keeps_the_input_messages(folders):
    a, _ = folders
    with pytest.raises(GuardViolation, match="pasta de entrada"):
        InputGuard(a).validate_output_dir(a / "saida")


def test_a_list_without_valid_rows_protects_no_folder(tmp_path):
    guard = InputGuard(from_list=True)
    assert guard.folders == () and guard.input_dir is None
    assert guard.validate_output_dir(tmp_path / "saida") == (tmp_path / "saida").resolve()
    guard.check_write_target(tmp_path / "saida" / "a.pdf")
    with pytest.raises(TypeError):
        InputGuard()
