"""Events, questions and the stop request of a run (specs/012-pipeline-events).

The long pipelines (extract, find, extract --from-csv, ocr fill) do not write to the terminal:
they tell a listener what happens (``notify``), ask it before long steps (``ask``) and accept a
stop request (``RunControl``). The terminal is one listener (spdf.report.console_listener); the
window of 013 will be another. Contract: specs/012-pipeline-events/contracts/events.md.

Events are plain data that go to JSON and back unchanged (FR-004, research R2). This module
imports only the standard library and spdf.shared.contracts (tests/architecture).
"""

from __future__ import annotations

import dataclasses
import enum
import functools
import json
import threading
import types
import typing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePath
from typing import Any, ClassVar, Protocol

from spdf.shared.contracts import (
    FileResult,
    FillEstimate,
    FillFileResult,
    FillReport,
    RunReport,
    SurveyResult,
)


class Phase(enum.Enum):
    """What a progress bar counts (ProcessingStarted.phase)."""

    FILES = "files"    # extract, find, extract --from-csv: PDFs
    SURVEY = "survey"  # ocr fill: PDFs surveyed without OCR
    SAMPLE = "sample"  # ocr fill: pages of the time sample
    FILL = "fill"      # ocr fill: the remaining pages


class StopReason(enum.Enum):
    """Why a run stops before the end (RunControl.reason)."""

    CANCEL = "cancel"                  # a button (013)
    INTERRUPT = "interrupt"            # Ctrl+C
    LISTENER_ERROR = "listener_error"  # the listener raised an exception (FR-017)


# -- events --------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class RunStarted:
    """The run passed its checks and starts (sent after the usage validations)."""

    kind: ClassVar[str] = "run_started"
    command: str  # extract, find, extract_list or fill
    input_dir: Path


@dataclass(frozen=True, slots=True)
class CloudFilesFound:
    """PDFs only in the OneDrive cloud (sent even with count 0, like the console line)."""

    kind: ClassVar[str] = "cloud_files_found"
    count: int
    bytes: int
    skip: bool  # --skip-cloud as typed


@dataclass(frozen=True, slots=True)
class ProcessingStarted:
    kind: ClassVar[str] = "processing_started"
    phase: Phase
    total: int  # PDFs (FILES, SURVEY) or pages (SAMPLE, FILL)


@dataclass(frozen=True, slots=True)
class PageProgress:
    """A page read by OCR (only PDFs read with OCR; throttled, research R7)."""

    kind: ClassVar[str] = "page_progress"
    relative_path: PurePath
    page: int  # page number in the PDF
    done: int  # pages of this PDF read in this step, 1 <= done <= total
    total: int


@dataclass(frozen=True, slots=True)
class FileFinished:
    kind: ClassVar[str] = "file_finished"
    result: FileResult


@dataclass(frozen=True, slots=True)
class SurveyFinished:
    kind: ClassVar[str] = "survey_finished"
    result: SurveyResult


@dataclass(frozen=True, slots=True)
class FillFileFinished:
    kind: ClassVar[str] = "fill_file_finished"
    result: FillFileResult
    pages: int  # pages of the task (what the progress bar advances)


@dataclass(frozen=True, slots=True)
class ProcessingFinished:
    kind: ClassVar[str] = "processing_finished"


@dataclass(frozen=True, slots=True)
class FillEstimated:
    kind: ClassVar[str] = "fill_estimated"
    estimate: FillEstimate
    engine: str
    no_cache: bool


@dataclass(frozen=True, slots=True)
class TimeEstimated:
    kind: ClassVar[str] = "time_estimated"
    estimate: FillEstimate


@dataclass(frozen=True, slots=True)
class Stopping:
    """The stop request was seen; the run is finishing the pages in progress (FR-010c)."""

    kind: ClassVar[str] = "stopping"
    reason: StopReason


@dataclass(frozen=True, slots=True)
class RunFinished:
    kind: ClassVar[str] = "run_finished"
    report: RunReport
    exit_code: int
    skip_cloud: bool  # in effect: also True when the cloud question was answered "no"
    dry_run: bool


@dataclass(frozen=True, slots=True)
class FillFinished:
    kind: ClassVar[str] = "fill_finished"
    report: FillReport
    exit_code: int
    skip_cloud: bool


# -- questions -----------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class ConfirmCloudDownload:
    """Download the PDFs only in the cloud? "No" works as --skip-cloud."""

    kind: ClassVar[str] = "confirm_cloud_download"
    count: int
    bytes: int


@dataclass(frozen=True, slots=True)
class ConfirmOcr:
    """Run the OCR on the remaining pages (ocr fill)? "No" works as --dry-run."""

    kind: ClassVar[str] = "confirm_ocr"
    pages: int
    bytes: int
    seconds: float | None  # None when the sample gave no time


Event = (RunStarted | CloudFilesFound | ProcessingStarted | PageProgress | FileFinished
         | SurveyFinished | FillFileFinished | ProcessingFinished | FillEstimated | TimeEstimated
         | Stopping | RunFinished | FillFinished)
Question = ConfirmCloudDownload | ConfirmOcr

EVENT_TYPES: tuple[type, ...] = typing.get_args(Event)
QUESTION_TYPES: tuple[type, ...] = typing.get_args(Question)
_BY_KIND: dict[str, type] = {cls.kind: cls for cls in (*EVENT_TYPES, *QUESTION_TYPES)}


# -- listener and stop request -------------------------------------------------------------
class RunListener(Protocol):
    """Who receives the events of a run, in order, in the thread of the run (FR-003)."""

    def notify(self, event: Event) -> None: ...

    def ask(self, question: Question) -> bool: ...


class NullListener:
    """Shows nothing and answers yes: a run without a presenter (FR-005)."""

    def notify(self, event: Event) -> None:
        return None

    def ask(self, question: Question) -> bool:
        return True


class RunControl:
    """The stop request of one run; safe to call from any thread. The first request wins."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._reason: StopReason | None = None

    def cancel(self, reason: StopReason = StopReason.CANCEL) -> bool:
        """Ask the run to stop; False when it was already asked (FR-012)."""
        with self._lock:
            if self._event.is_set():
                return False
            self._reason = reason
            self._event.set()
            return True

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    @property
    def reason(self) -> StopReason | None:
        return self._reason

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(timeout)


class ListenerError(Exception):
    """The listener raised an exception; the run stopped as an interruption (FR-017)."""

    def __init__(self, original: BaseException, report: RunReport | FillReport) -> None:
        super().__init__(f"{type(original).__name__}: {original}")
        self.original = original
        self.report = report


# -- JSON ----------------------------------------------------------------------------------
def _encode(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, timedelta):
        return value // timedelta(microseconds=1)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [_encode(v) for v in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _encode(getattr(value, f.name)) for f in dataclasses.fields(value)}
    raise TypeError(f"valor sem conversão para JSON: {value!r}")


@functools.cache
def _hints(cls: type) -> dict[str, Any]:
    return typing.get_type_hints(cls)


def _decode(data: Any, hint: Any) -> Any:
    origin = typing.get_origin(hint)
    if origin in (typing.Union, types.UnionType):
        args = typing.get_args(hint)
        if data is None and type(None) in args:
            return None
        options = [a for a in args if a is not type(None)]
        if len(options) != 1:
            raise TypeError(f"união sem conversão a partir do JSON: {hint!r}")
        return _decode(data, options[0])
    if origin is tuple:
        args = typing.get_args(hint)
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_decode(v, args[0]) for v in data)
        return tuple(_decode(v, a) for v, a in zip(data, args, strict=True))
    if isinstance(hint, type):
        if issubclass(hint, enum.Enum):
            return hint[data]
        if hint is timedelta:
            return timedelta(microseconds=data)
        if hint is datetime:
            return datetime.fromisoformat(data)
        if issubclass(hint, PurePath):
            return hint(data)
        if hint is float:
            return float(data)
        if dataclasses.is_dataclass(hint):
            hints = _hints(hint)
            return hint(**{f.name: _decode(data[f.name], hints[f.name])
                           for f in dataclasses.fields(hint) if f.init})
        if hint in (bool, int, str):
            return data
    raise TypeError(f"tipo sem conversão a partir do JSON: {hint!r}")


def event_to_json(item: Event | Question) -> str:
    """An event or question as JSON text, with its ``kind``."""
    return json.dumps({"kind": item.kind, **_encode(item)}, ensure_ascii=False)


def event_from_json(text: str) -> Event | Question:
    """The inverse of event_to_json; an unknown ``kind`` raises ValueError."""
    data = json.loads(text)
    cls = _BY_KIND.get(data.get("kind")) if isinstance(data, dict) else None
    if cls is None:
        raise ValueError(f"tipo de aviso desconhecido: {data.get('kind') if isinstance(data, dict) else data!r}")
    fields = {k: v for k, v in data.items() if k != "kind"}
    return _decode(fields, cls)


__all__ = [
    "EVENT_TYPES",
    "QUESTION_TYPES",
    "CloudFilesFound",
    "ConfirmCloudDownload",
    "ConfirmOcr",
    "Event",
    "FileFinished",
    "FillEstimated",
    "FillFileFinished",
    "FillFinished",
    "ListenerError",
    "NullListener",
    "PageProgress",
    "Phase",
    "ProcessingFinished",
    "ProcessingStarted",
    "Question",
    "RunControl",
    "RunFinished",
    "RunListener",
    "RunStarted",
    "Stopping",
    "StopReason",
    "SurveyFinished",
    "TimeEstimated",
    "event_from_json",
    "event_to_json",
]
