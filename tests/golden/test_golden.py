"""The CLI output stays identical to 0.9.0 (012 FR-006, SC-002; research R11).

The reference in ``expected/`` was recorded once, with the 0.9.0 code, before the 012 refactor
(``uv run python -m tests.golden.record``). It is never recorded again in 012: a case that
changes is a defect of the refactor, not a reference to update. Since then, only a change in
a CLI contract records it again, with the difference checked line by line (014: size of the
protected text, and the cases 32 and 33 of the choice to keep it).

Each run also passes its events through a recording listener before the terminal (012 T021):
the summary rebuilt from the events alone must match the final report (SC-003), and every
event must come back equal from JSON (SC-004).
"""

from __future__ import annotations

import os

import pytest

from spdf.shared.events import event_from_json, event_to_json
from tests.golden.cases import CASES, OUTPUTS, Case, expected, record, run_case
from tests.listeners import check_summary_from_events, install_tee

RECORD = os.environ.get("SPDF_GOLDEN_RECORD") == "1"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_golden(case: Case, monkeypatch):
    tees = install_tee(monkeypatch)
    outputs = run_case(case, monkeypatch)
    if RECORD:
        record(case, outputs)
        return
    reference = expected(case)
    assert reference is not None, f"sem referência gravada para {case.name}"
    for key in OUTPUTS:
        assert outputs[key] == reference[key], f"{case.name}: {key} mudou"
    if reference["code"] == "2\n":  # a usage error (014: 33-fill-not-kept): nothing ran
        assert not tees, f"{case.name}: um erro de uso não começa a execução"
        return
    assert tees, f"{case.name}: a CLI não criou o ouvinte do terminal"
    items = tees[-1].items
    check_summary_from_events(items)
    for item in items:
        assert event_from_json(event_to_json(item)) == item, f"{case.name}: {item.kind}"
