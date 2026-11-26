"""OCR engine discovery: the microkernel's plug-in registry (research R4).

Engines are found through entry points in the `spdf.ocr_engines` group, including
third-party ones. A broken or incompatible engine is reported, never fatal.
"""

from __future__ import annotations

from importlib.metadata import EntryPoint, entry_points

from spdf.shared import DEFAULT_ENGINE, ENTRY_POINT_GROUP, OCR_API_VERSION, EngineStatus, OcrEngine


def discover_engines() -> dict[str, EntryPoint]:
    """Installed engine entry points by name."""
    return {ep.name: ep for ep in entry_points(group=ENTRY_POINT_GROUP)}


def _ordered(names) -> list[str]:
    """Default engine first, then alphabetical."""
    return sorted(names, key=lambda n: (n != DEFAULT_ENGINE, n))


def load_engine(name: str) -> OcrEngine:
    """Instantiate an engine by name. Raises ValueError with a user-facing message."""
    engines = discover_engines()
    if name not in engines:
        available = ", ".join(_ordered(engines)) or "nenhum"
        raise ValueError(f"Motor de OCR desconhecido: {name}. Disponíveis: {available}.")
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


def engine_statuses() -> list[EngineStatus]:
    """Status of every installed engine, default first (`spdf check-ocr`)."""
    statuses: list[EngineStatus] = []
    for name in _ordered(discover_engines()):
        is_default = name == DEFAULT_ENGINE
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
