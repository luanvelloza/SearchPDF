"""AES-256-GCM of Windows (CNG) for many small pieces of data (014, ADR 0021).

The account protection (spdf.shared.protection) costs about 0.3 ms per call, too much for ten
thousand pages. So it protects only a key, and the pieces are encrypted with that key here.

A sealed piece is nonce (12 bytes) + tag (16) + data. ``context`` is not kept in it, but the
same one is needed to open: a piece moved to another place is refused, as a changed one is.
"""

from __future__ import annotations

import ctypes
import secrets
from typing import Any

from spdf.shared.protection import ProtectError

KEY_BYTES = 32
_NONCE, _TAG = 12, 16
OVERHEAD = _NONCE + _TAG


class _AuthInfo(ctypes.Structure):
    """BCRYPT_AUTHENTICATED_CIPHER_MODE_INFO."""

    _fields_ = [
        ("cbSize", ctypes.c_uint32), ("dwInfoVersion", ctypes.c_uint32),
        ("pbNonce", ctypes.c_char_p), ("cbNonce", ctypes.c_uint32),
        ("pbAuthData", ctypes.c_char_p), ("cbAuthData", ctypes.c_uint32),
        ("pbTag", ctypes.c_void_p), ("cbTag", ctypes.c_uint32),
        ("pbMacContext", ctypes.c_void_p), ("cbMacContext", ctypes.c_uint32),
        ("cbAAD", ctypes.c_uint32), ("cbData", ctypes.c_uint64), ("dwFlags", ctypes.c_uint32),
    ]


def _bcrypt() -> Any:
    return ctypes.WinDLL("bcrypt")


class Cipher:
    """One key. Raises ProtectError when Windows cannot encrypt, or the data does not open."""

    def __init__(self, key: bytes) -> None:
        self._algorithm, self._handle = ctypes.c_void_p(), ctypes.c_void_p()
        if len(key) != KEY_BYTES:
            raise ProtectError(f"a chave deve ter {KEY_BYTES} bytes")
        try:
            self._dll = _bcrypt()
        except (AttributeError, OSError) as exc:
            raise ProtectError(str(exc)) from exc
        mode = "ChainingModeGCM"
        self._check("BCryptOpenAlgorithmProvider", ctypes.byref(self._algorithm),
                    ctypes.c_wchar_p("AES"), None, 0)
        self._check("BCryptSetProperty", self._algorithm, ctypes.c_wchar_p("ChainingMode"),
                    ctypes.c_wchar_p(mode), 2 * (len(mode) + 1), 0)
        self._check("BCryptGenerateSymmetricKey", self._algorithm, ctypes.byref(self._handle),
                    None, 0, key, len(key), 0)

    def _check(self, function_name: str, *args: Any) -> None:
        status = getattr(self._dll, function_name)(*args)
        if status != 0:
            raise ProtectError(f"{function_name}: erro {status & 0xFFFFFFFF:#010x} do Windows")

    def _run(self, function_name: str, data: bytes, nonce: bytes, tag: Any,
             context: bytes) -> bytes:
        info = _AuthInfo(cbSize=ctypes.sizeof(_AuthInfo), dwInfoVersion=1, pbNonce=nonce,
                         cbNonce=_NONCE, pbAuthData=context, cbAuthData=len(context),
                         pbTag=ctypes.addressof(tag), cbTag=_TAG)
        out, done = ctypes.create_string_buffer(max(len(data), 1)), ctypes.c_uint32()
        self._check(function_name, self._handle, data, len(data), ctypes.byref(info), None, 0,
                    out, len(data), ctypes.byref(done), 0)
        return out.raw[:done.value]

    def seal(self, data: bytes, context: bytes = b"") -> bytes:
        nonce, tag = secrets.token_bytes(_NONCE), ctypes.create_string_buffer(_TAG)
        sealed = self._run("BCryptEncrypt", data, nonce, tag, context)
        return nonce + tag.raw + sealed

    def open(self, sealed: bytes, context: bytes = b"") -> bytes:
        if len(sealed) < OVERHEAD:
            raise ProtectError("dado protegido incompleto")
        tag = ctypes.create_string_buffer(sealed[_NONCE:OVERHEAD], _TAG)
        return self._run("BCryptDecrypt", sealed[OVERHEAD:], sealed[:_NONCE], tag, context)

    def __del__(self) -> None:
        dll = getattr(self, "_dll", None)
        if dll is not None and self._handle:
            dll.BCryptDestroyKey(self._handle)
        if dll is not None and self._algorithm:
            dll.BCryptCloseAlgorithmProvider(self._algorithm, 0)


__all__ = ["KEY_BYTES", "OVERHEAD", "Cipher"]
