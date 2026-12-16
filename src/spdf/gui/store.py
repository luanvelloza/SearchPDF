"""What only the window keeps: janela.json and historico.json (013 research R11).

Everything lives in %LOCALAPPDATA%\\spdf\\janela\\ (local profile, not synced), or in
SPDF_GUI_DIR for the tests. Reading never raises: an unreadable file, or one of another
version, counts as missing and is replaced at the next write (FR-027). Writing is atomic and
never raises either: two windows may write at the same time, and the last write wins.
Nothing here goes to config.toml, to the log or to the error records (FR-026).
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

from spdf.shared.paths import same_path

VERSION = 1
HISTORY_MAX = 10
THEMES = ("sistema", "claro", "escuro")
PREVIEW_MAX = 50  # % of the window: the widest the page beside the list can be (FR-020)
PREFS_NAME = "janela.json"
HISTORY_NAME = "historico.json"
_REPLACE_TRIES = 5


def gui_dir() -> Path:
    """SPDF_GUI_DIR, or %LOCALAPPDATA%\\spdf\\janela."""
    override = os.environ.get("SPDF_GUI_DIR")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), "AppData", "Local")
    return Path(local) / "spdf" / "janela"


@dataclass(frozen=True, slots=True)
class WindowPrefs:
    """janela.json (data-model WindowPrefs)."""

    tema: str = "sistema"
    lembrar_termos: bool = True
    log_completo: bool = False
    apagar_webview: bool = False
    previa_largura: float = 0  # % of the window; 0 is the usual width


@dataclass(frozen=True, slots=True)
class History:
    """historico.json (data-model History): most recent first, up to HISTORY_MAX each."""

    pastas_pdf: tuple[str, ...] = ()
    pastas_destino: tuple[str, ...] = ()
    termos: tuple[str, ...] = ()


def _valid_pref(name: str, value: object) -> bool:
    if name == "tema":
        return value in THEMES
    if name == "previa_largura":
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and 0 <= value <= PREVIEW_MAX)
    return isinstance(value, bool)


def _pushed(items: tuple[str, ...], new: str, same) -> tuple[str, ...]:
    kept = [x for x in items if not same(x, new)]
    return (new, *kept)[:HISTORY_MAX]


def _same_folder(a: str, b: str) -> bool:
    try:
        return same_path(a, b)
    except (OSError, ValueError):
        return a.casefold() == b.casefold()


def _can_be_created(path: str) -> bool:
    """A destination is created when the result is written: only its drive has to be there."""
    return os.path.isdir(path) or os.path.isdir(Path(path).anchor)


def _same_term(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


class WindowStore:
    """Read, write and delete janela.json and historico.json."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = Path(directory) if directory is not None else gui_dir()
        self._lock = threading.Lock()

    # -- folders ------------------------------------------------------------------------
    @property
    def errors_dir(self) -> Path:
        return self.directory / "erros"

    @property
    def logs_dir(self) -> Path:
        return self.directory / "logs"

    @property
    def webview_dir(self) -> Path:
        return self.directory / "webview"

    # -- janela.json --------------------------------------------------------------------
    def prefs(self) -> WindowPrefs:
        data = self._read(PREFS_NAME)
        values = {f.name: data[f.name] for f in fields(WindowPrefs)
                  if f.name in data and _valid_pref(f.name, data[f.name])}
        return WindowPrefs(**values)

    def update_prefs(self, **changes: object) -> WindowPrefs:
        """Change some preferences. Turning off lembrar_termos erases the saved terms (FR-027).

        Raises ValueError for an unknown name or an invalid value.
        """
        names = {f.name for f in fields(WindowPrefs)}
        for name, value in changes.items():
            if name not in names or not _valid_pref(name, value):
                raise ValueError(f"{name}={value!r}")
        with self._lock:
            prefs = replace(self.prefs(), **changes)
            self._write(PREFS_NAME, asdict(prefs))
            if changes.get("lembrar_termos") is False:
                history = self.history()
                if history.termos:
                    self._write_history(replace(history, termos=()))
        return prefs

    # -- historico.json -----------------------------------------------------------------
    def history(self) -> History:
        data = self._read(HISTORY_NAME)

        def strings(name: str) -> tuple[str, ...]:
            items = data.get(name)
            if not isinstance(items, list):
                return ()
            return tuple(x for x in items if isinstance(x, str) and x)[:HISTORY_MAX]

        return History(strings("pastas_pdf"), strings("pastas_destino"), strings("termos"))

    def history_view(self) -> dict:
        """The history as bootstrap() sends it: folders with ``available``."""
        history = self.history()

        def folders(items: tuple[str, ...], usable) -> list[dict]:
            return [{"path": p, "available": usable(p)} for p in items]

        return {"pastas_pdf": folders(history.pastas_pdf, os.path.isdir),
                "pastas_destino": folders(history.pastas_destino, _can_be_created),
                "termos": list(history.termos)}

    def remember_run(self, input_dir: str | None, output_dir: str | None,
                     term: str | None) -> History:
        """Record a run that really started (run_started), not what was typed."""
        with self._lock:
            history = self.history()
            if input_dir:
                history = replace(history, pastas_pdf=_pushed(
                    history.pastas_pdf, input_dir, _same_folder))
            if output_dir:
                history = replace(history, pastas_destino=_pushed(
                    history.pastas_destino, output_dir, _same_folder))
            if term and term.strip() and self.prefs().lembrar_termos:
                history = replace(history, termos=_pushed(history.termos, term.strip(),
                                                          _same_term))
            self._write_history(history)
        return history

    def clear_history(self) -> None:
        with self._lock:
            try:
                os.remove(self.directory / HISTORY_NAME)
            except OSError:
                pass

    # -- files --------------------------------------------------------------------------
    def _write_history(self, history: History) -> None:
        self._write(HISTORY_NAME, {k: list(v) for k, v in asdict(history).items()})

    def _read(self, name: str) -> dict:
        try:
            with open(self.directory / name, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict) or data.get("versao") != VERSION:
            return {}
        return data

    def _write(self, name: str, values: dict) -> bool:
        """Atomic write (temporary file in the same folder + replace). False if it failed."""
        path = self.directory / name
        tmp = path.with_name(f"{name}.{os.getpid()}.{threading.get_ident()}.tmp")
        text = json.dumps({"versao": VERSION, **values}, ensure_ascii=False, indent=2)
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text + "\n")
            for attempt in range(_REPLACE_TRIES):
                try:
                    os.replace(tmp, path)
                    return True
                except PermissionError:  # the other window is replacing it right now
                    if attempt == _REPLACE_TRIES - 1:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass
        return False
