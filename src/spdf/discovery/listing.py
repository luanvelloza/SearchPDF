"""Producer filter: the PDFs and pages of a find list (specs/010-extract-from-csv, R2-R4).

Reads the file only; values stay as text. The rules (valid pages, one term, one mode...) live
in ``spdf.search.list_plan``, which can compare terms with the matching filter.
"""

from __future__ import annotations

import csv
import io
import os
import stat
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath

from spdf.discovery.cloud import is_cloud_only
from spdf.shared import PdfFile, fold, to_extended

REQUIRED = ("termo", "arquivo", "pagina")
OPTIONAL = ("tipo", "similaridade", "via_ocr", "situacao", "modo")
MEMORY_NAME = "lista.csv"  # the name a list in memory would have; never written
ENCODINGS = ("utf-8-sig", "cp1252")  # UTF-8 first: UTF-8 bytes always decode as cp1252 (R3)


class ListFormatError(Exception):
    """The list cannot be used at all (usage error, exit code 2)."""


@dataclass(frozen=True, slots=True)
class ListRow:
    """One data row, values as they are in the file (stripped); ``None`` if the column is
    missing from the list. ``line`` is the row number as Excel shows it (header = 1)."""

    line: int
    termo: str
    arquivo: str
    pagina: str
    tipo: str | None = None
    similaridade: str | None = None
    via_ocr: str | None = None
    situacao: str | None = None
    modo: str | None = None


@dataclass(frozen=True, slots=True)
class ListTable:
    path: Path
    encoding: str
    delimiter: str
    columns: tuple[str, ...]  # recognized columns, in the order of REQUIRED + OPTIONAL
    rows: tuple[ListRow, ...]


def _decode(data: bytes) -> tuple[str, str]:
    try:
        return data.decode(ENCODINGS[0]), ENCODINGS[0]
    except UnicodeDecodeError:
        return data.decode(ENCODINGS[1], errors="replace"), ENCODINGS[1]


def _blank(record: Sequence[str]) -> bool:
    return not any(cell.strip() for cell in record)


def _value(name: str, value: str) -> str:
    """A cell without the surrounding spaces; the term stays as typed, because spaces may
    matter with --exact and --regex."""
    return value if name == "termo" and value.strip() else value.strip()


def table_from_rows(rows: Iterable[Sequence[object]], list_dir: Path) -> ListTable:
    """The table ``read_list`` gives for a CSV in ``list_dir`` with these rows, without a file
    (013 research R7). Each row has the columns of REQUIRED + OPTIONAL, in this order."""
    columns = (*REQUIRED, *OPTIONAL)
    found = []
    for number, row in enumerate(rows, start=2):
        cells = [str(cell) for cell in row]
        if not _blank(cells):
            found.append(ListRow(number, *map(_value, columns, cells)))
    return ListTable(Path(list_dir) / MEMORY_NAME, ENCODINGS[0], ";", columns, tuple(found))


def read_list(path: Path) -> ListTable:
    """Read the list (opened read-only). Raises ListFormatError when it cannot be used."""
    try:
        with open(to_extended(path), "rb") as fh:
            data = fh.read()
    except FileNotFoundError:
        raise ListFormatError(f"A lista não existe: {path}") from None
    except (IsADirectoryError, PermissionError) as exc:
        if os.path.isdir(to_extended(path)):
            raise ListFormatError(f"A lista precisa ser um arquivo: {path}") from None
        raise ListFormatError(f"A lista não pôde ser lida ({path}): {exc}") from None
    except OSError as exc:
        raise ListFormatError(f"A lista não pôde ser lida ({path}): {exc}") from None

    text, encoding = _decode(data)
    first = next((ln for ln in text.splitlines() if ln.strip(" ;,\t")), None)
    if first is None:
        raise ListFormatError(f"A lista está vazia: {path}")
    delimiter = ";" if ";" in first else ","
    records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))

    header_at = next(i for i, rec in enumerate(records) if not _blank(rec))
    names = [fold(name) for name in records[header_at]]
    index = {name: i for i, name in reversed(list(enumerate(names))) if name}
    missing = [name for name in REQUIRED if name not in index]
    if missing:
        found = ", ".join(name.strip() for name in records[header_at] if name.strip())
        raise ListFormatError(
            f"A lista não tem as colunas obrigatórias: {', '.join(missing)}.\n"
            f"  Colunas encontradas: {found or 'nenhuma'}. "
            "Gere a lista com: spdf find ... --csv ARQUIVO"
        )
    columns = tuple(name for name in (*REQUIRED, *OPTIONAL) if name in index)

    def cell(record: list[str], name: str) -> str | None:
        if name not in index:
            return None
        i = index[name]
        return _value(name, record[i] if i < len(record) else "")

    rows = []
    for number, record in enumerate(records[header_at + 1:], start=header_at + 2):
        if _blank(record):
            continue
        rows.append(ListRow(number, *(cell(record, name) or "" for name in REQUIRED),
                            *(cell(record, name) for name in OPTIONAL)))
    return ListTable(Path(path), encoding, delimiter, columns, tuple(rows))


def stat_listed(path: Path) -> PdfFile | None:
    """The PdfFile of a listed path (``relative_path`` is the full path, research R11), or
    None if it does not exist or is a folder. Reading the attributes downloads nothing."""
    try:
        st = os.stat(to_extended(path))
    except OSError:
        return None
    if stat.S_ISDIR(st.st_mode):
        return None
    return PdfFile(
        path=Path(path),
        relative_path=PurePath(path),
        size=st.st_size,
        cloud_only=is_cloud_only(getattr(st, "st_file_attributes", 0)),
    )
