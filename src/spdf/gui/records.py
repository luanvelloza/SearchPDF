"""Technical records of the window: erros\\ and logs\\ (013 research R12, FR-028, FR-032-034).

The person never sees a traceback: the screen shows a plain message and a "Ver detalhes" link
to the file written here. At most RECORDS_MAX files per folder; files older than
RECORDS_MAX_DAYS are deleted when the window opens (SC-015). Nothing here raises: if a record
cannot be written, the caller gets None and shows the message without the link (FR-034).
Two windows may share the folders, so a file deleted by the other one is simply skipped.
"""

from __future__ import annotations

import hashlib
import os
import platform
import time
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from spdf import __version__
from spdf.gui.store import WindowStore
from spdf.shared.edition import current_edition

RECORDS_MAX = 10
RECORDS_MAX_DAYS = 30
_STAMP = "%Y%m%d-%H%M%S"
_WHEN = "%d/%m/%Y %H:%M:%S"
_SIGNATURE = "Assinatura: "
_AGAIN = "Aconteceu de novo em "


def _signature(exc: BaseException) -> str:
    """Same type, message and place in the code = the same error."""
    frames = traceback.extract_tb(exc.__traceback__)
    where = f"{frames[-1].filename}:{frames[-1].lineno}" if frames else ""
    raw = f"{type(exc).__qualname__}|{exc}|{where}"
    return hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:16]


def _edition_name() -> str:
    try:
        edition = current_edition()
    except RuntimeError:
        return "desconhecida"
    return edition.name if edition is not None else "instalação Python"


def _files(folder: Path, prefix: str) -> list[Path]:
    """The records of one folder, oldest first (missing folder = none)."""
    found = []
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return []
    for entry in entries:
        if entry.name.startswith(prefix) and entry.name.endswith(".txt"):
            try:
                found.append((entry.stat().st_mtime, entry.name, Path(entry.path)))
            except OSError:  # deleted by the other window meanwhile
                continue
    return [path for _, _, path in sorted(found)]


def _remove(path: Path) -> int:
    try:
        size = path.stat().st_size
        os.remove(path)
    except OSError:
        return 0
    return size


class Records:
    """erros\\erro-AAAAMMDD-HHMMSS.txt and logs\\log-AAAAMMDD-HHMMSS.txt."""

    def __init__(self, store: WindowStore, *, clock: Callable[[], datetime] = datetime.now):
        self.store = store
        self._clock = clock

    # -- errors -------------------------------------------------------------------------
    def error(self, operation: str, exc: BaseException) -> Path | None:
        """Record an unexpected error. Returns the file for "Ver detalhes", or None."""
        try:
            return self._error(operation, exc)
        except Exception:  # FR-034: the message still shows, without the link
            return None

    def _error(self, operation: str, exc: BaseException) -> Path:
        now = self._clock()
        signature = _signature(exc)
        folder = self.store.errors_dir
        existing = _files(folder, "erro-")
        if existing and self._again(existing[-1], signature, now):
            return existing[-1]
        folder.mkdir(parents=True, exist_ok=True)
        text = "\n".join([
            "SearchPDF: detalhes de um erro inesperado",
            f"Versão: {__version__}",
            f"Edição: {_edition_name()}",
            f"Windows: {platform.platform()}",
            f"Operação: {operation}",
            f"Quando: {now.strftime(_WHEN)}",
            f"{_SIGNATURE}{signature}",
            "",
            "".join(traceback.format_exception(exc)).rstrip(),
            "",
        ])
        path = self._create(folder, "erro", now, text)
        self._keep_last(folder, "erro-", RECORDS_MAX)
        return path

    def _again(self, path: Path, signature: str, now: datetime) -> bool:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return False
        if f"{_SIGNATURE}{signature}\n" not in text:
            return False
        count = text.count(_AGAIN) + 2
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"{_AGAIN}{now.strftime(_WHEN)} ({count} vezes no total).\n")
        return True

    # -- logs ---------------------------------------------------------------------------
    def new_log(self) -> Path:
        """A new log file name for one run (the pipeline writes it, like --log).

        Raises OSError if the folder cannot be created.
        """
        folder = self.store.logs_dir
        folder.mkdir(parents=True, exist_ok=True)
        self._keep_last(folder, "log-", RECORDS_MAX - 1)
        stamp = self._clock().strftime(_STAMP)
        path, n = folder / f"log-{stamp}.txt", 1
        while path.exists():
            n += 1
            path = folder / f"log-{stamp}-{n}.txt"
        return path

    # -- housekeeping -------------------------------------------------------------------
    def prune(self) -> None:
        """Delete records older than RECORDS_MAX_DAYS (called when the window opens)."""
        limit = time.time() - RECORDS_MAX_DAYS * 24 * 3600
        for folder, prefix in self._folders():
            for path in _files(folder, prefix):
                try:
                    old = path.stat().st_mtime < limit
                except OSError:
                    continue
                if old:
                    _remove(path)

    def usage(self) -> dict:
        """Space used by erros\\ and logs\\."""
        total = files = 0
        for folder, prefix in self._folders():
            for path in _files(folder, prefix):
                try:
                    total += path.stat().st_size
                except OSError:
                    continue
                files += 1
        return {"bytes": total, "files": files}

    def clear(self) -> None:
        """"Apagar registros": erros\\, logs\\ and, at the next opening, webview\\."""
        for folder, prefix in self._folders():
            for path in _files(folder, prefix):
                _remove(path)
        self.store.update_prefs(apagar_webview=True)

    # -- helpers ------------------------------------------------------------------------
    def _folders(self) -> tuple[tuple[Path, str], ...]:
        return ((self.store.errors_dir, "erro-"), (self.store.logs_dir, "log-"))

    @staticmethod
    def _create(folder: Path, prefix: str, now: datetime, text: str) -> Path:
        stamp = now.strftime(_STAMP)
        n = 1
        while True:
            name = f"{prefix}-{stamp}.txt" if n == 1 else f"{prefix}-{stamp}-{n}.txt"
            try:
                with open(folder / name, "x", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
                return folder / name
            except FileExistsError:
                n += 1

    @staticmethod
    def _keep_last(folder: Path, prefix: str, keep: int) -> None:
        files = _files(folder, prefix)
        for path in files[:max(0, len(files) - keep)]:
            _remove(path)
