"""Where this installation keeps its data: configuration, OCR text and window (014, ADR 0020).

In order, for each folder:
1. the variable of the tests (SPDF_CONFIG_DIR, SPDF_CACHE_DIR, SPDF_GUI_DIR);
2. the Microsoft Store app: LocalState of its package, deleted by Windows on uninstall;
3. the profile folders shared by the other forms of installation (ADR 0016).

The Store app is recognized by two things together: its edition file and the package identity
given by Windows. The identity alone is not enough: spdf run by the Python of the Store would
have the identity of that Python.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Any

from spdf.shared.edition import current_edition

STORE_EDITION = "Microsoft Store"
HISTORY_NAME = "historico.dat"  # of the window; protected (014, ADR 0021)
OLD_HISTORY_NAME = "historico.json"  # readable, up to 0.11.0
_ERROR_INSUFFICIENT_BUFFER = 122


def _kernel32() -> Any:
    return ctypes.WinDLL("kernel32")


def package_family() -> str | None:
    """Family name of the package this process runs in; None outside a package."""
    try:
        ask = _kernel32().GetCurrentPackageFamilyName
        length = ctypes.c_uint32(0)
        if ask(ctypes.byref(length), None) != _ERROR_INSUFFICIENT_BUFFER:
            return None
        buffer = ctypes.create_unicode_buffer(length.value)
        if ask(ctypes.byref(length), buffer) != 0:
            return None
    except (AttributeError, OSError):  # a Windows without packages
        return None
    return buffer.value or None


def _local() -> Path:
    return Path(os.environ.get("LOCALAPPDATA")
                or os.path.join(os.path.expanduser("~"), "AppData", "Local"))


def _store_dir() -> Path | None:
    """The own folder of the Store app; None in the other forms of installation."""
    try:
        edition = current_edition()
    except RuntimeError:  # invalid edition file: reported by who shows the edition
        return None
    if edition is None or edition.name != STORE_EDITION:
        return None
    family = package_family()
    return None if family is None else _local() / "Packages" / family / "LocalState" / "spdf"


def is_store_app() -> bool:
    return _store_dir() is not None


def config_dir() -> Path | None:
    """Folder of config.toml; None if the profile has no known folder."""
    override = os.environ.get("SPDF_CONFIG_DIR")
    if override:
        return Path(override)
    store = _store_dir()
    if store is not None:
        return store
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "spdf"
    try:
        return Path.home() / "AppData" / "Roaming" / "spdf"
    except RuntimeError:
        return None


def cache_dir() -> Path:
    """Folder of the OCR text (local profile, not synced)."""
    override = os.environ.get("SPDF_CACHE_DIR")
    if override:
        return Path(override)
    return _store_dir() or _local() / "spdf"


def window_dir() -> Path:
    """Folder of what only the window keeps."""
    override = os.environ.get("SPDF_GUI_DIR")
    if override:
        return Path(override)
    return (_store_dir() or _local() / "spdf") / "janela"


__all__ = [
    "HISTORY_NAME",
    "OLD_HISTORY_NAME",
    "STORE_EDITION",
    "cache_dir",
    "config_dir",
    "is_store_app",
    "package_family",
    "window_dir",
]
