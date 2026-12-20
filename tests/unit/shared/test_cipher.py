"""AES-256-GCM of Windows, used for the OCR text (014, ADR 0021, research R5)."""

import pytest

from spdf.shared import Cipher, ProtectError, cipher

KEY = bytes(range(32))


def test_the_published_vectors(monkeypatch):
    """NIST GCM, test cases 13 and 14: it is really AES-256-GCM."""
    monkeypatch.setattr(cipher.secrets, "token_bytes", lambda n: bytes(n))
    sealed = Cipher(bytes(32)).seal(b"")
    assert sealed == bytes(12) + bytes.fromhex("530f8afbc74536b9a963b4f1c4cb738b")
    sealed = Cipher(bytes(32)).seal(bytes(16))
    assert sealed == bytes(12) + bytes.fromhex("d0d1c8a799996bf0265b98b5d48ab919"
                                               "cea7403d4d606b6e074ec5d3baf39d18")


@pytest.mark.parametrize("data", [b"", b"a", "José da Conceição".encode() * 10_000])
@pytest.mark.parametrize("context", [b"", b"pagina 1"])
def test_round_trip(data, context):
    sealed = Cipher(KEY).seal(data, context)
    assert len(sealed) == len(data) + cipher.OVERHEAD
    assert Cipher(KEY).open(sealed, context) == data


def test_the_result_changes_every_time_and_does_not_show_the_text():
    box = Cipher(KEY)
    assert box.seal(b"MARIA") != box.seal(b"MARIA")
    assert b"MARIA" not in box.seal(b"MARIA" * 50)


def test_refused_when_anything_is_different():
    sealed = Cipher(KEY).seal(b"MARIA", b"pagina 1")
    for position in (0, 12, len(sealed) - 1):                  # nonce, tag and text
        changed = bytearray(sealed)
        changed[position] ^= 1
        with pytest.raises(ProtectError):
            Cipher(KEY).open(bytes(changed), b"pagina 1")
    with pytest.raises(ProtectError):
        Cipher(KEY).open(sealed, b"pagina 2")                  # moved to another page
    with pytest.raises(ProtectError):
        Cipher(bytes(32)).open(sealed, b"pagina 1")            # another key
    for short in (b"", sealed[:27]):
        with pytest.raises(ProtectError):
            Cipher(KEY).open(short)


def test_wrong_key_size_and_missing_library(monkeypatch):
    with pytest.raises(ProtectError):
        Cipher(b"curta")

    def missing():
        raise OSError("bcrypt não encontrada")

    monkeypatch.setattr(cipher, "_bcrypt", missing)
    with pytest.raises(ProtectError):
        Cipher(KEY)
