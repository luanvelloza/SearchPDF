"""Declared configuration keys (specs/009-config data-model "Chaves iniciais").

Adding a key = adding one ConfigKey to KEYS (FR-023). Code that needs the keys calls
all_keys() / find_key() at run time, so a key added later (or by a test) is seen everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

from spdf.config.values import GB, MB, Value, ValueKind
from spdf.shared import CACHE_LIMIT_BYTES, DEFAULT_ENGINE, KEEP_TEXT_CHOICES, ROTATE_CHOICES


@dataclass(frozen=True, slots=True)
class ConfigKey:
    """One configurable preference."""

    name: str                       # "section.key", lowercase and "_" (FR-024)
    kind: ValueKind
    default: Value
    description: str                # one line, shown by `spdf config`
    cli_option: str | None = None   # extract option that overrides the key for one run
    choices: tuple[str, ...] = ()   # CHOICE only
    minimum: int | None = None      # INT_RANGE (value) and SIZE (bytes)
    maximum: int | None = None

    @property
    def section(self) -> str:
        return self.name.split(".", 1)[0]

    @property
    def short_name(self) -> str:
        return self.name.split(".", 1)[1]


KEYS: tuple[ConfigKey, ...] = (
    ConfigKey("ocr.enabled", ValueKind.BOOL, False,
              "Ligar o OCR em toda busca (desligue numa busca com --no-ocr)", "--ocr"),
    ConfigKey("ocr.engine", ValueKind.ENGINE_NAME, DEFAULT_ENGINE,
              "Motor de OCR usado quando o OCR está ligado", "--ocr-engine"),
    ConfigKey("ocr.dpi", ValueKind.INT_RANGE, 300,
              "Resolução usada no OCR (72 a 600)", "--ocr-dpi", minimum=72, maximum=600),
    ConfigKey("ocr.rotate", ValueKind.CHOICE, "auto",
              "Orientação do conteúdo: auto, cw, ccw, 180 ou none", "--ocr-rotate",
              choices=ROTATE_CHOICES),
    ConfigKey("ocr.min_chars", ValueKind.INT_RANGE, 50,
              "Abaixo desse nº de caracteres, a página passa pelo OCR", "--ocr-min-chars",
              minimum=0),
    ConfigKey("ocr.cache_max", ValueKind.SIZE, CACHE_LIMIT_BYTES,
              "Teto do texto guardado pelo OCR (100 MB a 100 GB)",
              minimum=100 * MB, maximum=100 * GB),
    # Feature 014: the person decides whether the text read stays on the computer (FR-014)
    ConfigKey("ocr.keep_text", ValueKind.CHOICE, "ask",
              "Guardar o texto lido pelo OCR: ask (perguntar), yes ou no",
              choices=KEEP_TEXT_CHOICES),
    # Feature 003 (fuzzy search)
    ConfigKey("fuzzy.enabled", ValueKind.BOOL, False,
              "Ligar a busca aproximada em toda busca (desligue numa busca com --no-fuzzy)",
              "--fuzzy"),
    ConfigKey("fuzzy.threshold", ValueKind.INT_RANGE, 85,
              "Similaridade mínima da busca aproximada (0 a 100)", "--fuzzy-threshold",
              minimum=0, maximum=100),
    # Feature 013 (window app): shared by the CLI and the window (research R10)
    ConfigKey("run.workers", ValueKind.WORKERS, "auto",
              "Processos usados nas buscas: auto (um por núcleo) ou um número", "--workers",
              minimum=1),
)


def all_keys() -> tuple[ConfigKey, ...]:
    """The declared keys, read at call time (see the module docstring)."""
    return KEYS


def find_key(name: str) -> ConfigKey | None:
    return next((k for k in all_keys() if k.name == name), None)


def sections() -> set[str]:
    return {k.section for k in all_keys()}
