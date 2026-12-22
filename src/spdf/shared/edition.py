"""The distribution edition: which form of spdf is running (specs/005-install-packaging, R9).

Only the executable has ``spdf/shared/edition.json``, written by scripts/build_exe.py:
``{"name": "executável", "engines": ["windows"]}``; the app of the Microsoft Store has
``{"name": "Microsoft Store", ...}``, written by scripts/build_msix.py (014). The Python install
and the development environment have no such file, so ``current_edition()`` is ``None`` there.

Tests point ``SPDF_EDITION_FILE`` to another file, like SPDF_CONFIG_DIR and SPDF_CACHE_DIR.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path

EDITION_FILE_ENV = "SPDF_EDITION_FILE"
OTHER_ENGINES_HINT = (
    'Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no '
    "guia de instalação (INSTALACAO.md)."
)


@dataclass(frozen=True)
class Edition:
    """data-model.md: Edição (name, engines)."""

    name: str
    engines: tuple[str, ...]


def _edition_file() -> Path:
    override = os.environ.get(EDITION_FILE_ENV)
    return Path(override) if override else Path(__file__).with_name("edition.json")


@cache
def current_edition() -> Edition | None:
    """The edition of this installation, read once per process; None outside the executable.

    An invalid file is a packaging error: RuntimeError with a clear message (the package test
    catches it before distribution).
    """
    path = _edition_file()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise RuntimeError(f"Arquivo de edição inválido ({path}): {path.name} não é JSON ({exc}).") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Arquivo de edição inválido ({path}): {path.name} deve ser um objeto JSON.")
    name, engines = data.get("name"), data.get("engines")
    if not isinstance(name, str) or not name.strip():
        raise RuntimeError(f"Arquivo de edição inválido ({path}): {path.name} sem name.")
    if (not isinstance(engines, list) or not engines
            or not all(isinstance(e, str) and e for e in engines)):
        raise RuntimeError(
            f"Arquivo de edição inválido ({path}): {path.name} precisa de engines, "
            "uma lista não vazia de nomes de motores.")
    return Edition(name=name, engines=tuple(engines))
