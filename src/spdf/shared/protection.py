"""Protection of the personal data kept on disk, with the Windows account (014, ADR 0021).

DPAPI (CryptProtectData): the key belongs to the account, so there is no password and nothing to
keep. Another account or another computer cannot open the result, and a changed one is refused.
Who uses this module never writes the data readable when ``protect`` fails.
"""

from __future__ import annotations

import ctypes
from typing import Any

_UI_FORBIDDEN = 0x1  # CRYPTPROTECT_UI_FORBIDDEN: never a Windows box


class ProtectError(Exception):
    """Windows could not protect or open the data (other account, changed data, lost key)."""


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _crypt32() -> Any:
    return ctypes.WinDLL("crypt32", use_last_error=True)


def _run(function_name: str, data: bytes) -> bytes:
    buffer = ctypes.create_string_buffer(data, max(len(data), 1))
    source, result = _Blob(len(data), ctypes.addressof(buffer)), _Blob()
    try:
        done = getattr(_crypt32(), function_name)(
            ctypes.byref(source), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(result))
    except (AttributeError, OSError) as exc:
        raise ProtectError(f"{function_name}: {exc}") from exc
    if not done:
        raise ProtectError(f"{function_name}: erro {ctypes.get_last_error()} do Windows")
    try:
        return ctypes.string_at(result.data, result.size) if result.size else b""
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free(result.data)


def protect(data: bytes) -> bytes:
    """Encrypt for this Windows account. Raises ProtectError."""
    return _run("CryptProtectData", data)


def unprotect(blob: bytes) -> bytes:
    """Open what ``protect`` returned. Raises ProtectError if it is not possible."""
    return _run("CryptUnprotectData", blob)


__all__ = ["ProtectError", "protect", "unprotect"]
