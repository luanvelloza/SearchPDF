"""Events and questions are plain data that go to JSON and back unchanged (012 FR-004, SC-004;
research R2; contracts/events.md §3)."""

from __future__ import annotations

import dataclasses
import enum
import json
import types
import typing
from datetime import datetime, timedelta
from pathlib import Path, PurePath

import pytest

from spdf.shared import (
    CacheStats,
    EngineUsage,
    ExportResult,
    FailureReason,
    FileFailure,
    FileResult,
    FillEstimate,
    FillFileResult,
    FillReport,
    ListedPage,
    ListIssue,
    ListIssueKind,
    Match,
    MatchKind,
    MatchMode,
    OcrPageFailure,
    PdfFile,
    RunReport,
    SurveyResult,
    UnconfirmedPage,
    UnconfirmedReason,
)
from spdf.shared.events import (
    EVENT_TYPES,
    QUESTION_TYPES,
    CloudFilesFound,
    ConfirmCloudDownload,
    ConfirmOcr,
    FileFinished,
    FillEstimated,
    FillFileFinished,
    FillFinished,
    PageProgress,
    Phase,
    ProcessingFinished,
    ProcessingStarted,
    RunFinished,
    RunStarted,
    Stopping,
    StopReason,
    SurveyFinished,
    TimeEstimated,
    event_from_json,
    event_to_json,
)

LONG = "\\\\?\\C:\\RH\\" + "\\".join(["pasta com nome comprido e acentuação"] * 8)
ROOT = Path("D:/RH/Holerites de São Paulo")
REL = PurePath("2024/03/folha de março.pdf")
PDF = PdfFile(ROOT / REL, REL, 1_048_576)
LONG_PDF = PdfFile(Path(LONG) / "longo.pdf", PurePath(LONG[20:]) / "longo.pdf", 10, cloud_only=True)
MATCH = Match(12, "...MARIA JOSÉ DA SILVA...", via_ocr=True, kind=MatchKind.APPROXIMATE,
              similarity=91, ocr_engine="windows")
FAILURE = FileFailure(REL, FailureReason.INTERRUPTED)
RESULT = FileResult(
    PDF, pages_total=100, pages_without_text=3, matches=(MATCH, Match(13, "x")),
    pages_ocr=41, pages_ocr_cached=7,
    ocr_failures=(OcrPageFailure(REL, 4, "motor falhou"),),
    unconfirmed=(UnconfirmedPage(5, (2, 3), UnconfirmedReason.ENGINE_CHANGED, "lida com x"),),
    out_of_range=((ListedPage(200, (7,), approximate=True, min_similarity=88,
                              ocr_engine="rapidocr"), 100),),
)
ESTIMATE = FillEstimate(
    files=30, pages_total=3000, pages_to_read=1200, pages_stored=0, pages_redo=0,
    pages_not_needed=1800, bytes_estimated=3_500_000, limit_bytes=1 << 31, usage_bytes=100_000,
    fits=True, bytes_to_evict=0, sample_pages=28, seconds_per_page=0.7031250001,
    seconds_estimated=820.5, files_to_read=12,
)
RUN_REPORT = RunReport(
    files_found=2140, files_verified=2139, pages_verified=48210, pages_without_text=12,
    cloud_files=3, cloud_bytes=4096, matches=((PDF, MATCH), (LONG_PDF, Match(2, "y"))),
    failures=(FAILURE, FileFailure(REL, FailureReason.CORRUPT, "PDFium: Data format error")),
    exports=(ExportResult(REL, (12, 13), Path(LONG) / "saida.pdf", approximate=True),),
    output_run_dir=Path("C:/Processos/spdf_maria_2026-12-09_2130"), interrupted=True,
    elapsed=timedelta(seconds=83, microseconds=500_001), pages_ocr=41, ocr_engine="windows",
    fuzzy=True, fuzzy_skipped="regex", list_path=Path("C:/lista.csv"), list_rows=6,
    list_mode=MatchMode.EXACT, list_mode_source="list", pages_requested=5,
    list_issues=(ListIssue(ListIssueKind.INVALID, (9,), "x.pdf", "abc", "não é número"),),
)
CACHE = CacheStats(Path("C:/Users/u/AppData/Local/spdf/ocr-texto.sqlite3"), 70_000, 7, 1 << 30,
                   (EngineUsage("windows", 7, 60_000, 70_000),))
FILL_REPORT = FillReport(
    estimate=ESTIMATE, files_found=30, elapsed=timedelta(minutes=7, microseconds=1),
    cache_after=CACHE, engine="windows", cloud_files=1, cloud_bytes=10, pages_done=28,
    pages_stored=3, ocr_failures=(OcrPageFailure(REL, 9),), failures=(FAILURE,),
    interrupted=False, dry_run=True, declined=True, evicted_from_run=2,
)

EXAMPLES = [
    RunStarted("find", ROOT),
    RunStarted("fill", Path(LONG)),
    CloudFilesFound(12, 48_230_400, False),
    ProcessingStarted(Phase.FILES, 2140),
    ProcessingStarted(Phase.SAMPLE, 0),
    PageProgress(REL, 59, 59, 100),
    FileFinished(RESULT),
    FileFinished(FileResult(LONG_PDF, failure=FAILURE)),
    SurveyFinished(SurveyResult(PDF, 100, (1, 2, 3), stored=4, not_needed=93)),
    FillFileFinished(FillFileResult(PDF, 59, 0, 41.3, 90_112, failure=FAILURE), 100),
    ProcessingFinished(),
    FillEstimated(ESTIMATE, "windows", False),
    TimeEstimated(dataclasses.replace(ESTIMATE, seconds_per_page=None, seconds_estimated=None)),
    Stopping(StopReason.CANCEL),
    Stopping(StopReason.LISTENER_ERROR),
    RunFinished(RUN_REPORT, 3, True, False),
    RunFinished(RunReport(), 1, False, True),
    FillFinished(FILL_REPORT, 0, False),
    FillFinished(FillReport(None, 0, timedelta(), CACHE), 1, True),
    ConfirmCloudDownload(12, 48_230_400),
    ConfirmOcr(1170, 3_400_000, 820.5),
    ConfirmOcr(1170, 3_400_000, None),
]


def test_every_event_and_question_type_has_an_example():
    assert {type(e) for e in EXAMPLES} == set(EVENT_TYPES) | set(QUESTION_TYPES)
    assert len(EVENT_TYPES) == 13 and len(QUESTION_TYPES) == 2


@pytest.mark.parametrize("item", EXAMPLES, ids=lambda e: f"{e.kind}")
def test_round_trip(item):
    text = event_to_json(item)
    assert json.loads(text)["kind"] == item.kind
    assert event_from_json(text) == item


def test_json_shape_of_the_values():
    data = json.loads(event_to_json(RunFinished(RUN_REPORT, 3, True, False)))
    assert data["exit_code"] == 3
    report = data["report"]
    assert report["elapsed"] == 83_500_001  # microseconds, no rounding
    assert report["failures"][0] == {"relative_path": str(REL), "reason": "INTERRUPTED",
                                      "detail": ""}
    assert report["list_mode"] == "EXACT"
    assert report["matches"][0][1]["kind"] == "APPROXIMATE"
    assert report["output_run_dir"] == str(RUN_REPORT.output_run_dir)
    assert "São Paulo" in event_to_json(RunStarted("x", ROOT))  # not escaped


def test_float_keeps_its_decimals():
    back = event_from_json(event_to_json(TimeEstimated(ESTIMATE)))
    assert back.estimate.seconds_per_page == 0.7031250001


def test_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        event_from_json('{"kind": "unknown"}')
    with pytest.raises(ValueError):
        event_from_json('{"count": 1}')


# -- every field type is one the JSON conversion knows (R2) --------------------------------
_SIMPLE = (str, int, float, bool, type(None), Path, PurePath, timedelta, datetime)


def _check(hint, where: str, seen: set) -> None:
    origin = typing.get_origin(hint)
    if origin in (typing.Union, types.UnionType):
        for arg in typing.get_args(hint):
            _check(arg, where, seen)
    elif origin is tuple:
        for arg in typing.get_args(hint):
            if arg is not Ellipsis:
                _check(arg, where, seen)
    elif isinstance(hint, type) and issubclass(hint, enum.Enum):
        return
    elif isinstance(hint, type) and dataclasses.is_dataclass(hint):
        if hint in seen:
            return
        seen.add(hint)
        for name, sub in typing.get_type_hints(hint).items():
            if not typing.get_origin(sub) is typing.ClassVar:
                _check(sub, f"{hint.__name__}.{name}", seen)
    else:
        assert hint in _SIMPLE, f"{where}: tipo {hint!r} fora da tabela da R2"


@pytest.mark.parametrize("cls", [*EVENT_TYPES, *QUESTION_TYPES], ids=lambda c: c.kind)
def test_field_types_are_known(cls):
    _check(cls, cls.__name__, set())
