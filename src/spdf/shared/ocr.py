"""Public OCR plugin API, version 1 (specs/002-ocr-cache/contracts/ocr-plugin-api.md).

Third-party engines depend only on this module. Incompatible changes require bumping
OCR_API_VERSION.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

OCR_API_VERSION = 1
DEFAULT_ENGINE = "windows"
ENTRY_POINT_GROUP = "spdf.ocr_engines"
MAX_IMAGE_SIDE = 10_000  # global cap on the longest side of any image sent to an engine
CACHE_LIMIT_BYTES = 1 << 30  # default cap of the OCR text cache (1 GB; ocr.cache_max in 009)
ROTATE_CHOICES = ("auto", "cw", "ccw", "180", "none")  # --ocr-rotate / ocr.rotate


@dataclass(frozen=True, slots=True)
class PageImage:
    """A rendered page: tightly packed RGBA bytes (width * height * 4)."""

    width: int
    height: int
    dpi: int
    rgba: bytes


@dataclass(frozen=True, slots=True)
class EngineStatus:
    """What `spdf check-ocr` shows for one engine."""

    name: str
    ready: bool
    reason: str = ""
    is_default: bool = False
    api_version: int | None = None


@dataclass(frozen=True, slots=True)
class CacheStats:
    """Usage of the OCR text cache."""

    path: Path
    size_bytes: int
    pages: int
    limit_bytes: int


@runtime_checkable
class OcrEngine(Protocol):
    """An OCR engine plugin. Instantiated without arguments, once per process."""

    name: str
    api_version: int
    max_dimension: int | None
    max_workers: int | None

    def check(self) -> tuple[bool, str]:
        """(True, "") when ready; otherwise (False, "what is missing and how to fix it")."""
        ...

    def recognize(self, image: PageImage) -> str:
        """Recognized text. Raise an exception on failure."""
        ...
