"""Rules of the find list for extract --from-csv (specs/010-extract-from-csv, R5, R6, R9).

The discovery filter reads the file; here each row is validated, the mode and the term of the
list are decided, repeated rows are merged and the rows are grouped by PDF. The rules live in
the orchestrator (like config_admin) so a future window app uses the same functions, and
because comparing terms needs the matching filter.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePath

from spdf.discovery import ListRow, ListTable, stat_listed, table_from_rows
from spdf.extraction import installed_engine_names
from spdf.matching import build_matcher
from spdf.matching.normalize import normalize
from spdf.report import find_rows, write_find_csv
from spdf.shared import (
    InputGuard,
    ListedFile,
    ListedPage,
    ListIssue,
    ListIssueKind,
    MatchMode,
    PdfFile,
    RunReport,
    clean_user_path,
    fold,
    resolve,
    source_sort_key,
)

log = logging.getLogger("spdf")

DEFAULT_TERM = "lista"  # names the run folder when no row is valid (nothing is extracted)
_PAGE = re.compile(r"^\d+(?:[.,]0+)?$")
_SIMILARITY = re.compile(r"^(\d{1,3})\s*%?$")
_NO = "nao"  # via_ocr: the name of the engine that read the page, or "não" (2026-12-07)
_KINDS = {"exato": False, "aproximado": True}


class ListUsageError(Exception):
    """The list cannot be used as a whole (exit code 2): several terms or modes, a mode
    option that contradicts the list, an invalid regular expression."""


@dataclass(frozen=True)
class ListPlan:
    """What will be extracted from a list (010 data-model)."""

    path: Path
    term: str
    mode: MatchMode
    mode_source: str  # list | cli | default
    files: tuple[ListedFile, ...]
    issues: tuple[ListIssue, ...]
    rows: int
    folders: tuple[Path, ...]
    needs_ocr: bool
    encoding: str = "utf-8-sig"
    delimiter: str = ";"
    engines: tuple[str, ...] = ()  # OCR engines named by the valid rows (via_ocr)


@dataclass
class _Row:
    """A row that passed the value checks."""

    line: int
    term: str
    path: Path
    page: int | None  # None: the whole PDF (--files-only list)
    approximate: bool
    similarity: int | None
    ocr_engine: str | None
    mode: MatchMode | None
    raw_file: str
    raw_page: str


@dataclass
class _FileRows:
    pdf: PdfFile
    whole: list[_Row] = field(default_factory=list)
    pages: dict[int, list[_Row]] = field(default_factory=dict)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " e " + items[-1]


def lines_text(lines: Iterable[int]) -> str:
    """``linha 7`` / ``linhas 7 e 9`` / ``linhas 7, 8 e 9``."""
    numbers = [str(n) for n in lines]
    return ("linha " if len(numbers) == 1 else "linhas ") + _join(numbers)


def _invalid(row: ListRow, detail: str) -> ListIssue:
    return ListIssue(ListIssueKind.INVALID, (row.line,), row.arquivo, row.pagina, detail)


def _page(raw: str) -> int | None | str:
    """The page number, None for an empty cell, or the reason it is invalid."""
    if not raw:
        return None
    if not _PAGE.match(raw):
        return f'página "{raw}" não é um número'
    number = int(re.split(r"[.,]", raw)[0])
    if number < 1:
        return f"página {raw} não existe (as páginas começam em 1)"
    return number


def _similarity(row: ListRow) -> int | None:
    raw = row.similaridade or ""
    match = _SIMILARITY.match(raw)
    if match and int(match.group(1)) <= 100:
        return int(match.group(1))
    if raw:
        log.warning("list-row %d similaridade ignorada: %r", row.line, raw)
    return None


def _check(row: ListRow, list_dir: Path, engines: list[str]) -> _Row | ListIssue:
    """Value checks of one row (research R5)."""
    if not row.termo.strip():
        return _invalid(row, "termo vazio")
    if not row.arquivo:
        return _invalid(row, "arquivo vazio")
    page = _page(row.pagina)
    if isinstance(page, str):
        return _invalid(row, page)
    kind = fold(row.tipo or "")
    if kind and kind not in _KINDS:
        return _invalid(row, f'tipo "{row.tipo}" desconhecido (use exato ou aproximado)')
    via = fold(row.via_ocr or "")
    if via and via != _NO and via not in engines:
        return _invalid(row, f'via_ocr "{row.via_ocr}" desconhecido (use o nome do motor: '
                             f'{", ".join(engines)}; ou não)')
    mode = None
    if row.modo:
        mode = MatchMode.from_list_name(row.modo)
        if mode is None:
            return _invalid(row, f'modo "{row.modo}" desconhecido (use tolerante, exato ou regex)')
    path = Path(clean_user_path(row.arquivo))
    if not path.is_absolute():
        path = list_dir / path
    path = resolve(path)
    return _Row(row.line, row.termo, path, page, _KINDS.get(kind, False), _similarity(row),
                via if via and via != _NO else None, mode, row.arquivo, row.pagina)


def _counted(groups: dict[str, list]) -> str:
    return _join([f"{name} ({_plural(len(rows), 'linha', 'linhas')})"
                  for name, rows in groups.items()])


def _list_mode(rows: list[_Row], exact: bool, regex: bool) -> tuple[MatchMode, str]:
    """Mode of the list (research R6): the ``modo`` column, else the option, else tolerant."""
    typed = MatchMode.REGEX if regex else MatchMode.EXACT if exact else None
    by_mode: dict[str, list[_Row]] = {}
    for row in rows:
        if row.mode is not None:
            by_mode.setdefault(row.mode.list_name, []).append(row)
    if len(by_mode) > 1:
        raise ListUsageError(f"A lista tem mais de um modo: {_counted(by_mode)}.")
    if by_mode:
        mode = MatchMode.from_list_name(next(iter(by_mode)))
        assert mode is not None
        if typed is not None and typed is not mode:
            option = "--regex" if regex else "--exact"
            raise ListUsageError(f"A lista foi gerada no modo {mode.list_name} (coluna modo); "
                                 f"{option} contradiz. Tire a opção.")
        return mode, "list"
    if typed is not None:
        return typed, "cli"
    return MatchMode.NORMALIZED, "default"


def _list_term(rows: list[_Row], mode: MatchMode) -> str:
    """The one term of the list: compared as the tolerant search does, or literally."""
    by_term: dict[str, list[_Row]] = {}
    first: dict[str, str] = {}
    for row in rows:
        key = normalize(row.term) if mode is MatchMode.NORMALIZED else row.term
        by_term.setdefault(key, []).append(row)
        first.setdefault(key, row.term)
    if len(by_term) > 1:
        named = {f'"{first[key].strip()}"': group for key, group in by_term.items()}
        raise ListUsageError(f"A lista tem mais de um termo: {_counted(named)}.\n"
                             "  Cada lista deve ter um termo só. "
                             "Separe as linhas em listas diferentes.")
    term = rows[0].term
    try:
        build_matcher(mode, term)
    except ValueError as exc:
        raise ListUsageError(f"Termo da lista inválido: {exc}") from exc
    return term


def _first_engine(rows: list[_Row]) -> str | None:
    """Repeated rows keep the engine of the first row that names one."""
    return next((r.ocr_engine for r in sorted(rows, key=lambda r: r.line) if r.ocr_engine), None)


def _listed_page(page: int, rows: list[_Row]) -> ListedPage:
    sims = [r.similarity for r in rows if r.approximate and r.similarity is not None]
    return ListedPage(page, tuple(r.line for r in rows),
                      approximate=any(r.approximate for r in rows),
                      min_similarity=min(sims) if sims else None,
                      ocr_engine=_first_engine(rows))


def _duplicates(first: _Row, rows: list[_Row]) -> list[ListIssue]:
    return [ListIssue(ListIssueKind.DUPLICATE, (r.line,), str(r.path),
                      "" if r.page is None else str(r.page), f"repete a linha {first.line}")
            for r in rows]


def build_list_plan(table: ListTable, *, exact: bool = False, regex: bool = False) -> ListPlan:
    """Validate the rows and decide what to extract. Raises ListUsageError (exit code 2)."""
    issues: list[ListIssue] = []
    valid: list[_Row] = []
    engines = installed_engine_names()
    for row in table.rows:
        situacao = fold(row.situacao or "")
        if situacao not in ("", "ok"):
            issues.append(ListIssue(ListIssueKind.IGNORED, (row.line,), row.arquivo, row.pagina,
                                    row.situacao or ""))
            continue
        checked = _check(row, Path(table.path).parent, engines)
        if isinstance(checked, ListIssue):
            issues.append(checked)
        else:
            valid.append(checked)

    mode, mode_source = _list_mode(valid, exact, regex)
    if mode is not MatchMode.NORMALIZED:
        for row in [r for r in valid if r.approximate]:
            issues.append(ListIssue(ListIssueKind.INVALID, (row.line,), row.raw_file, row.raw_page,
                                    "a busca aproximada só combina com o modo tolerante"))
            valid.remove(row)
    term = _list_term(valid, mode) if valid else DEFAULT_TERM

    files: dict[str, _FileRows] = {}
    for row in valid:
        key = os.path.normcase(str(row.path))
        if key not in files:
            pdf = stat_listed(row.path)
            if pdf is None:
                folder = os.path.isdir(row.path)
                issues.append(ListIssue(ListIssueKind.INVALID, (row.line,), row.raw_file,
                                        row.raw_page, "é uma pasta, não um PDF" if folder
                                        else "arquivo não encontrado"))
                continue
            files[key] = _FileRows(pdf)
        group = files[key]
        if row.page is None:
            group.whole.append(row)
        else:
            group.pages.setdefault(row.page, []).append(row)

    listed: list[ListedFile] = []
    for group in files.values():
        if group.whole:
            every = group.whole + [r for rows in group.pages.values() for r in rows]
            sims = [r.similarity for r in every if r.approximate and r.similarity is not None]
            first, rest = group.whole[0], every[1:]
            issues.extend(_duplicates(first, sorted(rest, key=lambda r: r.line)))
            listed.append(ListedFile(
                group.pdf, whole=True, whole_lines=(first.line,),
                whole_approximate=any(r.approximate for r in every),
                whole_ocr_engine=_first_engine(every),
                whole_min_similarity=min(sims) if sims else None))
            continue
        pages = []
        for page in sorted(group.pages):
            rows = group.pages[page]
            pages.append(_listed_page(page, rows))
            issues.extend(_duplicates(rows[0], rows[1:]))
        listed.append(ListedFile(group.pdf, tuple(pages)))

    listed.sort(key=lambda lf: source_sort_key(PurePath(lf.file.path)))
    folders = tuple(dict.fromkeys(lf.file.path.parent for lf in listed))
    used = {lf.whole_ocr_engine for lf in listed} | {p.ocr_engine for lf in listed
                                                      for p in lf.pages}
    used.discard(None)
    return ListPlan(Path(table.path), term, mode, mode_source, tuple(listed), tuple(issues),
                    len(table.rows), folders, bool(used), encoding=table.encoding,
                    delimiter=table.delimiter, engines=tuple(sorted(used)))


# -- the marked pages of the window (013 research R7) --------------------------------------
def _marked(report: RunReport, ids: Iterable[int]) -> RunReport:
    """The report with only the pages ``ids`` (positions in ``report.matches``)."""
    wanted = sorted(set(ids))
    if wanted and not 0 <= wanted[0] <= wanted[-1] < len(report.matches):
        raise ValueError(f"página fora da lista: {wanted[0]} a {wanted[-1]}")
    return dataclasses.replace(report, matches=tuple(report.matches[i] for i in wanted),
                               failures=(), ocr_failures=())


def plan_from_rows(report: RunReport, ids: Iterable[int], term: str, mode: MatchMode,
                   list_dir: Path) -> ListPlan:
    """The plan of ``extract --from-csv`` with a list of only the pages ``ids`` of a search,
    without writing the list."""
    rows = find_rows(_marked(report, ids), term, mode)
    return build_list_plan(table_from_rows(rows, list_dir))


def save_find_list(report: RunReport, ids: Iterable[int], path: Path, term: str, mode: MatchMode,
                   guard: InputGuard) -> Path:
    """Write the pages ``ids`` as ``find --csv`` does. Raises FileExistsError (nothing is ever
    overwritten) and GuardViolation (``guard``: the folders of the PDFs, read-only)."""
    target = guard.validate_file_target(path, "A lista")
    return write_find_csv(_marked(report, ids), target, term, False, target.parent, mode)
