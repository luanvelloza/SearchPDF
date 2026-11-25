"""InputGuard: the input folder is read-only (constitution, principle I)."""

from __future__ import annotations

import os
from pathlib import Path

from spdf.shared.paths import is_within, resolve


class GuardViolation(Exception):
    """Raised when an operation would write inside the input folder."""


class InputGuard:
    """Refuses any output, log or write target inside the input folder."""

    def __init__(self, input_dir: str | os.PathLike[str]) -> None:
        self.input_dir: Path = resolve(input_dir)

    def validate_output_dir(self, output_dir: str | os.PathLike[str]) -> Path:
        """Return the resolved output folder, or raise if it is inside the input."""
        out = resolve(output_dir)
        if is_within(out, self.input_dir):
            raise GuardViolation(
                f"A pasta de saída ({out}) está dentro da pasta de entrada ({self.input_dir}).\n"
                "  A pasta de entrada é somente leitura. "
                "Use --output para escolher outro destino."
            )
        return out

    def validate_log_file(self, log_file: str | os.PathLike[str]) -> Path:
        """Return the resolved log path, or raise if it is inside the input."""
        log = resolve(log_file)
        if is_within(log, self.input_dir):
            raise GuardViolation(
                f"O arquivo de log ({log}) não pode ficar dentro da pasta de entrada "
                f"({self.input_dir})."
            )
        return log

    def check_write_target(self, path: str | os.PathLike[str]) -> None:
        """Final check before every write (FR-007)."""
        target = resolve(path)
        if is_within(target, self.input_dir):
            raise GuardViolation(
                f"Gravação recusada: {target} está dentro da pasta de entrada ({self.input_dir})."
            )
