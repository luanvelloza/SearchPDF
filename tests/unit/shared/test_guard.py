import _winapi
from pathlib import Path

import pytest

from spdf.shared.guard import GuardViolation, InputGuard


@pytest.fixture
def rh(tmp_path: Path) -> Path:
    p = tmp_path / "RH"
    (p / "2025").mkdir(parents=True)
    return p


@pytest.mark.parametrize(
    "out",
    ["{rh}", "{rh}\\saida", "{rh}\\2025\\..\\saida", "{up}\\saida", "{rh}\\"],
)
def test_output_inside_input_is_refused(rh: Path, out: str):
    guard = InputGuard(rh)
    candidate = out.format(rh=rh, up=str(rh).upper())
    with pytest.raises(GuardViolation, match="somente leitura"):
        guard.validate_output_dir(candidate)


def test_output_outside_input_is_accepted(rh: Path, tmp_path: Path):
    guard = InputGuard(rh)
    assert guard.validate_output_dir(tmp_path / "saida") == (tmp_path / "saida").resolve()
    assert guard.validate_output_dir(tmp_path / "RH2")  # sibling with common prefix


def test_junction_pointing_into_input_is_refused(rh: Path, tmp_path: Path):
    link = tmp_path / "atalho"
    _winapi.CreateJunction(str(rh / "2025"), str(link))
    with pytest.raises(GuardViolation):
        InputGuard(rh).validate_output_dir(link)


def test_log_inside_input_is_refused(rh: Path, tmp_path: Path):
    guard = InputGuard(rh)
    with pytest.raises(GuardViolation, match="log"):
        guard.validate_log_file(rh / "spdf.log")
    assert guard.validate_log_file(tmp_path / "spdf.log")


def test_check_write_target(rh: Path, tmp_path: Path):
    guard = InputGuard(rh)
    with pytest.raises(GuardViolation):
        guard.check_write_target(rh / "2025" / "novo.pdf")
    guard.check_write_target(tmp_path / "saida" / "novo.pdf")
