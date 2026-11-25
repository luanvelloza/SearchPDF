"""Producer filter: finds the PDFs inside the input folder (research R7)."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path, PurePath

from spdf.discovery.cloud import is_cloud_only
from spdf.shared import PdfFile, to_extended

OnError = Callable[[PurePath, OSError], None]


def discover(
    input_dir: Path,
    *,
    recursive: bool = True,
    on_error: OnError | None = None,
) -> Iterator[PdfFile]:
    """Yield every PDF under ``input_dir`` (any depth unless ``recursive`` is False).

    Links and junctions are never followed. Unreadable folders are reported through
    ``on_error`` and skipped.
    """
    root = Path(input_dir)
    stack: list[PurePath] = [PurePath()]
    while stack:
        rel_dir = stack.pop()
        try:
            with os.scandir(to_extended(root / rel_dir)) as it:
                entries = sorted(it, key=lambda e: e.name.casefold())
        except OSError as exc:
            if on_error is not None:
                on_error(rel_dir, exc)
            continue

        subdirs: list[PurePath] = []
        for entry in entries:
            if entry.is_symlink() or entry.is_junction():
                continue
            rel = rel_dir / entry.name
            if entry.is_dir(follow_symlinks=False):
                if recursive:
                    subdirs.append(rel)
            elif entry.is_file(follow_symlinks=False) and entry.name.casefold().endswith(".pdf"):
                st = entry.stat(follow_symlinks=False)
                yield PdfFile(
                    path=root / rel,
                    relative_path=rel,
                    size=st.st_size,
                    cloud_only=is_cloud_only(getattr(st, "st_file_attributes", 0)),
                )
        stack.extend(reversed(subdirs))
