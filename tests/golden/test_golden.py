"""The CLI output stays identical to 0.9.0 (012 FR-006, SC-002; research R11).

The reference in ``expected/`` was recorded once, with the 0.9.0 code, before the 012 refactor
(``uv run python -m tests.golden.record``). It is never recorded again in 012: a case that
changes is a defect of the refactor, not a reference to update.
"""

from __future__ import annotations

import os

import pytest

from tests.golden.cases import CASES, OUTPUTS, Case, expected, record, run_case

RECORD = os.environ.get("SPDF_GOLDEN_RECORD") == "1"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_golden(case: Case, monkeypatch):
    outputs = run_case(case, monkeypatch)
    if RECORD:
        record(case, outputs)
        return
    reference = expected(case)
    assert reference is not None, f"sem referência gravada para {case.name}"
    for key in OUTPUTS:
        assert outputs[key] == reference[key], f"{case.name}: {key} mudou"
