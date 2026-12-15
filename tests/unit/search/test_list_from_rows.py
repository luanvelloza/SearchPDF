"""The marked pages of the window as a find list, in memory and on disk (013 research R7)."""

import dataclasses
from pathlib import Path, PurePath

import pytest

from spdf.discovery import read_list
from spdf.report import write_find_csv
from spdf.search import build_list_plan, plan_from_rows, save_find_list
from spdf.shared import (
    FailureReason,
    FileFailure,
    GuardViolation,
    InputGuard,
    Match,
    MatchKind,
    MatchMode,
    PdfFile,
    RunReport,
)

TERM = "maria jose"


@pytest.fixture
def report(tmp_path) -> RunReport:
    """Four pages found in two PDFs, and a PDF that could not be verified."""
    root = tmp_path / "RH"
    files = []
    for name in ("2024/vt.pdf", "2025/folha.pdf"):
        path = root / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b"%PDF-1.4")
        files.append(PdfFile(path, PurePath(name), 8))
    vt, folha = files
    return RunReport(
        matches=(
            (vt, Match(8, "MARIA JOSÉ")),
            (folha, Match(1, "Maria Jose")),
            (folha, Match(2, "MARlA JOSE", via_ocr=False, kind=MatchKind.APPROXIMATE,
                          similarity=89)),
            (folha, Match(5, "maria josé")),
        ),
        failures=(FileFailure(PurePath("senha.pdf"), FailureReason.PASSWORD),),
    )


def _picked(report, ids):
    return dataclasses.replace(report, matches=tuple(report.matches[i] for i in ids),
                               failures=())


@pytest.mark.parametrize("mode", [MatchMode.NORMALIZED, MatchMode.EXACT])
@pytest.mark.parametrize("ids", [[0, 1, 2, 3], [2], [3, 0], []])
def test_same_plan_as_the_csv(tmp_path, report, ids, mode):
    lista = write_find_csv(_picked(report, ids), tmp_path / "l.csv", TERM, False,
                           tmp_path / "RH", mode)
    expected = build_list_plan(read_list(lista))
    plan = plan_from_rows(report, ids, TERM, mode, tmp_path)
    assert dataclasses.replace(plan, path=None) == dataclasses.replace(expected, path=None)
    assert plan.path.parent == lista.parent and not plan.path.exists()


def test_unknown_ids_are_refused(tmp_path, report):
    for ids in ([4], [-1]):
        with pytest.raises(ValueError):
            plan_from_rows(report, ids, TERM, MatchMode.NORMALIZED, tmp_path)


def _save(report, ids, path: Path, guard=None):
    return save_find_list(report, ids, path, TERM, MatchMode.NORMALIZED,
                          guard or InputGuard(from_list=True))


def test_saves_only_the_marked_pages_as_find_does(tmp_path, report):
    expected = write_find_csv(_picked(report, [0, 2]), tmp_path / "find.csv", TERM, False,
                              tmp_path / "RH")
    saved = _save(report, [2, 0], tmp_path / "janela.csv")
    assert saved.read_bytes() == expected.read_bytes()
    assert "senha.pdf" not in saved.read_text(encoding="utf-8-sig")


def test_an_existing_file_is_never_overwritten(tmp_path, report):
    path = tmp_path / "minha.csv"
    path.write_text("revisada", encoding="utf-8")
    with pytest.raises(FileExistsError):
        _save(report, [0], path)
    assert path.read_text(encoding="utf-8") == "revisada"


def test_the_list_is_never_written_among_the_pdfs(tmp_path, report):
    root = tmp_path / "RH"
    with pytest.raises(GuardViolation):
        _save(report, [0], root / "nova.csv", InputGuard(root))
    assert not (root / "nova.csv").exists()
