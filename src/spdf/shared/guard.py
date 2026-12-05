"""InputGuard: the input folder is read-only (constitution, principle I).

With ``spdf extract --from-csv`` (010) there is no input folder: the protected folders are the
folders of every PDF of the list (research R10).
"""

from __future__ import annotations

import os
from pathlib import Path

from spdf.shared.paths import is_within, resolve


class GuardViolation(Exception):
    """Raised when an operation would write inside the input folder."""


def _reduced(folders: list[Path]) -> tuple[Path, ...]:
    """Without repetitions and without folders inside another protected folder."""
    kept: list[Path] = []
    for folder in sorted(folders, key=lambda p: len(str(p))):
        if not any(is_within(folder, k) for k in kept):
            kept.append(folder)
    return tuple(sorted(kept, key=lambda p: str(p)))


class InputGuard:
    """Refuses any output, log or write target inside the input folder(s)."""

    def __init__(self, *folders: str | os.PathLike[str], from_list: bool = False) -> None:
        """One input folder, or the folders of the listed PDFs (``from_list``). A list without
        any valid row reads no PDF, so it protects no folder."""
        if not folders and not from_list:
            raise TypeError("InputGuard needs the input folder")
        resolved = [resolve(f) for f in folders]
        self.input_dir: Path | None = resolved[0] if resolved else None
        self.folders: tuple[Path, ...] = _reduced(resolved)
        self._from_list = from_list

    def _reached(self, target: Path) -> Path | None:
        for folder in self.folders:
            if is_within(target, folder):
                return folder
        return None

    def _where(self, folder: Path) -> str:
        if self._from_list:
            return f"da pasta de um PDF da lista ({folder})"
        return f"da pasta de entrada ({folder})"

    def validate_output_dir(self, output_dir: str | os.PathLike[str]) -> Path:
        """Return the resolved output folder, or raise if it is inside the input."""
        out = resolve(output_dir)
        folder = self._reached(out)
        if folder is not None:
            if self._from_list:
                raise GuardViolation(
                    f"A pasta de saída ({out}) está dentro {self._where(folder)}.\n"
                    "  As pastas dos PDFs de origem são somente leitura. "
                    "Use --output para escolher outro destino."
                )
            raise GuardViolation(
                f"A pasta de saída ({out}) está dentro da pasta de entrada ({folder}).\n"
                "  A pasta de entrada é somente leitura. "
                "Use --output para escolher outro destino."
            )
        return out

    def validate_file_target(self, path: str | os.PathLike[str], what: str) -> Path:
        """Return the resolved path of a file the program will write (log, --csv list), or
        raise if it is inside the input. ``what`` names the file in the message."""
        target = resolve(path)
        folder = self._reached(target)
        if folder is not None:
            raise GuardViolation(f"{what} ({target}) não pode ficar dentro {self._where(folder)}.")
        return target

    def validate_log_file(self, log_file: str | os.PathLike[str]) -> Path:
        """Return the resolved log path, or raise if it is inside the input."""
        return self.validate_file_target(log_file, "O arquivo de log")

    def check_write_target(self, path: str | os.PathLike[str]) -> None:
        """Final check before every write (FR-007)."""
        target = resolve(path)
        folder = self._reached(target)
        if folder is not None:
            raise GuardViolation(
                f"Gravação recusada: {target} está dentro {self._where(folder)}."
            )
