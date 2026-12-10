"""Summary line when OCR was turned on by config.toml (009 FR-022d, cli-ocr-config.md)."""

import io

import pytest
from rich.console import Console

from spdf.report.console import ConsoleUI
from spdf.shared import RunReport, Verbosity

LINE = "ℹ OCR ligado pela configuração (ocr.enabled). Para desligar nesta busca: --no-ocr"


def _summary(report: RunReport, verbosity: Verbosity) -> str:
    ui = ConsoleUI(verbosity)
    buf = io.StringIO()
    ui.out = Console(file=buf, highlight=False, soft_wrap=True, width=200)
    ui.summary(report, skip_cloud=False, dry_run=False)
    return buf.getvalue()


@pytest.mark.parametrize("verbosity", [Verbosity.NORMAL, Verbosity.QUIET])
def test_line_when_ocr_came_from_config(verbosity):
    text = _summary(RunReport(ocr_engine="windows", ocr_from_config=True), verbosity)
    lines = text.splitlines()
    assert LINE in lines
    assert lines.index(LINE) == lines.index(next(x for x in lines if "passaram pelo OCR" in x)) - 1


def test_no_line_otherwise():
    assert "OCR ligado pela configuração" not in _summary(RunReport(ocr_engine="windows"),
                                                         Verbosity.NORMAL)
