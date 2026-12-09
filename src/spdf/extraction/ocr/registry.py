"""OCR engine discovery: the microkernel's plug-in registry (research R4).

Engines are found through entry points in the `spdf.ocr_engines` group, including
third-party ones. A broken or incompatible engine is reported, never fatal.
"""

from __future__ import annotations

from importlib.metadata import EntryPoint, entry_points

from spdf.shared import (
    DEFAULT_ENGINE,
    ENTRY_POINT_GROUP,
    OCR_API_VERSION,
    OTHER_ENGINES_HINT,
    EngineStatus,
    OcrEngine,
    current_edition,
)


def discover_engines() -> dict[str, EntryPoint]:
    """Installed engine entry points by name. In the executable, only its edition's engines
    (005, research R9): the others are not shipped and do not appear."""
    engines = {ep.name: ep for ep in entry_points(group=ENTRY_POINT_GROUP)}
    edition = current_edition()
    if edition is not None:
        engines = {name: ep for name, ep in engines.items() if name in edition.engines}
    return engines


def _ordered(names, default: str = DEFAULT_ENGINE) -> list[str]:
    """Default engine first, then alphabetical."""
    return sorted(names, key=lambda n: (n != default, n))


def installed_engine_names() -> list[str]:
    """Names of the installed engines, default first (ready or not)."""
    return _ordered(discover_engines())


def load_engine(name: str) -> OcrEngine:
    """Instantiate an engine by name. Raises ValueError with a user-facing message."""
    engines = discover_engines()
    if name not in engines:
        available = ", ".join(_ordered(engines)) or "nenhum"
        message = f"Motor de OCR desconhecido: {name}. Disponíveis: {available}."
        if current_edition() is not None:
            message += f" {OTHER_ENGINES_HINT}"
        raise ValueError(message)
    try:
        engine = engines[name].load()()
    except Exception as exc:  # noqa: BLE001 - a broken plugin must not crash spdf
        raise ValueError(f"O motor de OCR '{name}' não pôde ser carregado: {exc}") from exc
    version = getattr(engine, "api_version", None)
    if version != OCR_API_VERSION:
        raise ValueError(
            f"O motor de OCR '{name}' foi feito para outra versão do spdf "
            f"(API {version}; esperado {OCR_API_VERSION})."
        )
    return engine


def engine_statuses(default: str = DEFAULT_ENGINE) -> list[EngineStatus]:
    """Status of every installed engine, the engine in effect first (`spdf ocr`)."""
    statuses: list[EngineStatus] = []
    for name in _ordered(discover_engines(), default):
        is_default = name == default
        try:
            engine = load_engine(name)
        except ValueError as exc:
            statuses.append(EngineStatus(name, False, str(exc), is_default, None))
            continue
        try:
            ready, reason = engine.check()
        except Exception as exc:  # noqa: BLE001
            ready, reason = False, f"erro ao verificar o motor: {exc}"
        statuses.append(EngineStatus(name, ready, reason, is_default, engine.api_version))
    return statuses
