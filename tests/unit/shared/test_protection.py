"""Protection of the personal data kept on disk (014, ADR 0021, research R5)."""

import ctypes

import pytest

from spdf.shared import ProtectError, protect, unprotect
from spdf.shared import protection


@pytest.mark.parametrize("data", [
    b"", b"a", "MARIA JOSÉ DA CONCEIÇÃO — folha de março".encode(), bytes(range(256)),
    ("página longa " * 50_000).encode(),
])
def test_round_trip(data):
    blob = protect(data)
    assert blob != data and unprotect(blob) == data


def test_the_result_does_not_show_the_original():
    text = "MARIA JOSÉ DA CONCEIÇÃO"
    blob = protect(text.encode())
    for encoding in ("utf-8", "utf-16-le", "cp1252"):
        assert text.encode(encoding) not in blob
        assert "MARIA".encode(encoding) not in blob


def test_the_same_data_never_gives_the_same_result():
    assert protect(b"MARIA") != protect(b"MARIA")


def test_changed_data_is_refused():
    blob = bytearray(protect(b"MARIA"))
    blob[-1] ^= 1
    with pytest.raises(ProtectError) as caught:
        unprotect(bytes(blob))
    assert "MARIA" not in str(caught.value)


@pytest.mark.parametrize("blob", [b"", b"MARIA", b"\x00" * 300])
def test_what_was_never_protected_is_refused(blob):
    with pytest.raises(ProtectError):
        unprotect(blob)


def test_never_shows_a_windows_box(monkeypatch):
    """CRYPTPROTECT_UI_FORBIDDEN in both directions, and never for the whole machine."""
    seen = []
    real = protection._crypt32()

    class Spy:
        def __getattr__(self, name):
            function = getattr(real, name)

            def call(*args):
                seen.append((name, args[5]))
                return function(*args)

            return call

    monkeypatch.setattr(protection, "_crypt32", lambda: Spy())
    assert unprotect(protect(b"x")) == b"x"
    assert seen == [("CryptProtectData", 0x1), ("CryptUnprotectData", 0x1)]


def test_failure_of_windows_is_the_error_of_the_module(monkeypatch):
    class Failing:
        @staticmethod
        def CryptProtectData(*args):  # noqa: N802 - the name of Windows
            ctypes.set_last_error(5)
            return 0

    monkeypatch.setattr(protection, "_crypt32", lambda: Failing())
    with pytest.raises(ProtectError):
        protect(b"MARIA")


def test_without_the_windows_library(monkeypatch):
    def missing():
        raise OSError("crypt32 não encontrada")

    monkeypatch.setattr(protection, "_crypt32", missing)
    with pytest.raises(ProtectError):
        protect(b"MARIA")
