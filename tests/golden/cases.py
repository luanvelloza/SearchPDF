"""The golden cases (specs/012-pipeline-events/contracts/cli-unchanged.md §3) and how to run one.

Each case runs the CLI in this process (typer's CliRunner), without a terminal and with a fixed
width, always with ``-w 1``: the order of the lines does not depend on the workers, and the
test doubles (fake OCR engine, files only in the cloud, Ctrl+C) reach the code that runs.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.conftest import (
    FUZZY_TERM,
    _clean_spec,
    _fuzzy_spec,
    LONG_DIR,
    _sample_spec,
    snapshot,
)
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.golden.normalize import normalize
from tests.pdf_factory import (
    BAD_LAYER,
    CORRUPT,
    ENCRYPTED,
    filler,
    make_scanned_pdf,
    make_text_pdf,
    make_tree,
    maria,
    scanned_receipt,
)

BASE = Path(tempfile.gettempdir()) / "spdf-golden"
EXPECTED = Path(__file__).parent / "expected"
OUTPUTS = ("stdout", "stderr", "code", "files", "csv", "log")


# -- input trees ----------------------------------------------------------------------------
def _ocr_tree(root: Path) -> None:
    make_text_pdf(root / "2025/03-Marco/Folha/folha.pdf", [maria(1), filler(2)])
    make_scanned_pdf(root / "2025/03-Marco/Ponto/ponto_marco.pdf",
                     [scanned_receipt("JOÃO CARLOS SOUZA"), scanned_receipt()])
    make_scanned_pdf(root / "2025/04-Abril/Ponto/ponto_ruim.pdf", [scanned_receipt()],
                     layer_text=BAD_LAYER)


def _scanned_tree(root: Path) -> None:
    make_scanned_pdf(root / "a.pdf", [scanned_receipt()] * 3)
    make_scanned_pdf(root / "sub" / "b.pdf", [scanned_receipt("JOÃO PEREIRA")] * 2)
    make_scanned_pdf(root / "sub" / "c.pdf", [scanned_receipt()] * 2)
    make_text_pdf(root / "t.pdf", [filler(1), filler(2)])


TREES: dict[str, Callable[[Path], object]] = {
    "sample": lambda root: make_tree(root, _sample_spec()),
    # find shows full paths in a table: without the long path, no line breaks that depend on
    # the length of the temporary folder
    "find": lambda root: make_tree(root, {k: v for k, v in _sample_spec().items()
                                          if not k.startswith(LONG_DIR)}),
    "clean": lambda root: make_tree(root, _clean_spec()),
    "fuzzy": lambda root: make_tree(root, _fuzzy_spec()),
    "failures": lambda root: make_tree(root, {
        "ok.pdf": ([maria(1), filler(2)], [1]),
        "senha.pdf": ENCRYPTED,
        "corrompido.pdf": CORRUPT,
    }),
    "ocr": _ocr_tree,
    "scanned": _scanned_tree,
    "text": lambda root: make_tree(root, {"t.pdf": ([filler(1), filler(2)], [])}),
}


# -- lists for extract --from-csv -----------------------------------------------------------
def _list_rows(kind: str, root: Path) -> list[str]:
    marco, abril = root / "2025/03-Marco/folha.pdf", root / "2025/04-Abril/folha.pdf"
    ponto = root / "2025/04-Abril/ponto.pdf"
    rows = [f"maria jose;{marco};1", f"maria jose;{marco};3", f"maria jose;{abril};2"]
    if kind == "invalid":
        rows += [f"maria jose;{marco};abc", f"maria jose;{root / 'nao-existe.pdf'};1",
                 f"maria jose;{abril};99", ";;"]
    elif kind == "unconfirmed":
        rows += [f"maria jose;{ponto};1", f"maria jose;{marco};2"]
    elif kind == "interrupt":
        rows += [f"maria jose;{ponto};1"]
    return ["termo;arquivo;pagina", *rows, ""]


@dataclass(frozen=True)
class Case:
    name: str
    args: tuple[str, ...]  # placeholders: {IN}, {OUT}, {TMP}
    tree: str
    fake_ocr: bool = False
    cloud: bool = False
    interrupt: str | None = None  # function that raises KeyboardInterrupt on its 2nd call
    warmup: bool = False  # run the same command once before (OCR already stored)
    list_kind: str | None = None  # writes {TMP}/lista.csv for extract --from-csv
    log: bool = False
    extra_env: dict[str, str] = field(default_factory=dict)
    keep_text: str | None = "yes"  # ocr.keep_text of the OCR cases (014); None = not chosen


T = ("-t", "maria jose", "-i", "{IN}")
EXTRACT = ("extract", *T, "-o", "{OUT}")
FIND = ("find", *T)
LIST = ("extract", "--from-csv", "{TMP}/lista.csv", "-o", "{OUT}")
FILL = ("ocr", "fill", "-i", "{IN}", "--ocr-engine", "fake")
OCR = ("--ocr", "--ocr-engine", "fake")

CASES: list[Case] = [
    Case("01-extract", EXTRACT, "sample"),
    Case("02-extract-quiet", (*EXTRACT, "-q"), "sample"),
    Case("03-extract-verbose", (*EXTRACT, "-v"), "sample"),
    Case("04-extract-dry-run", (*EXTRACT, "--dry-run"), "sample"),
    Case("05-extract-log", (*EXTRACT, "--log", "{TMP}/run.log"), "sample", log=True),
    Case("06-extract-no-result", ("extract", "-t", "fulano de tal", "-i", "{IN}", "-o", "{OUT}"),
         "clean"),
    Case("07-extract-failures", EXTRACT, "failures"),
    Case("08-extract-fuzzy", ("extract", "-t", FUZZY_TERM, "-i", "{IN}", "-o", "{OUT}",
                              "--fuzzy"), "fuzzy"),
    Case("09-extract-regex", ("extract", "-t", r"maria\s+jos[eé]", "-i", "{IN}", "-o", "{OUT}",
                              "--regex"), "clean"),
    Case("10-extract-ocr", (*EXTRACT, *OCR, "-v"), "ocr", fake_ocr=True),
    Case("11-extract-ocr-stored", (*EXTRACT, *OCR, "-v"), "ocr", fake_ocr=True, warmup=True),
    Case("12-extract-cloud", EXTRACT, "clean", cloud=True),
    Case("13-extract-skip-cloud", (*EXTRACT, "--skip-cloud"), "clean", cloud=True),
    Case("14-extract-interrupted", (*EXTRACT, "-v"), "clean", interrupt="process_file"),
    Case("15-find", FIND, "find"),
    Case("16-find-quiet", (*FIND, "-q"), "find"),
    Case("17-find-files-only", (*FIND, "--files-only"), "find"),
    Case("18-find-csv", (*FIND, "--csv", "{TMP}/achados.csv", "--log", "{TMP}/run.log"),
         "find", log=True),
    Case("19-find-fuzzy", ("find", "-t", FUZZY_TERM, "-i", "{IN}", "--fuzzy"), "fuzzy"),
    Case("20-find-ocr", (*FIND, *OCR), "ocr", fake_ocr=True),
    Case("21-find-interrupted", FIND, "clean", interrupt="process_file"),
    Case("22-list", LIST, "clean", list_kind="ok"),
    Case("23-list-dry-run", (*LIST, "--dry-run"), "clean", list_kind="ok"),
    Case("24-list-invalid-rows", (*LIST, "-v"), "clean", list_kind="invalid"),
    Case("25-list-unconfirmed", LIST, "clean", list_kind="unconfirmed"),
    Case("26-list-interrupted", LIST, "clean", list_kind="interrupt",
         interrupt="process_listed"),
    Case("27-fill", (*FILL, "--log", "{TMP}/run.log"), "scanned", fake_ocr=True, log=True),
    Case("28-fill-dry-run", (*FILL, "--dry-run"), "scanned", fake_ocr=True),
    Case("29-fill-nothing-to-read", FILL, "text", fake_ocr=True),
    Case("30-fill-interrupted", (*FILL, "-v"), "scanned", fake_ocr=True, interrupt="fill_file"),
    Case("31-fill-cloud", FILL, "scanned", fake_ocr=True, cloud=True),
    # 014: nobody chose whether the text is kept (no terminal: not kept, a notice), and "no"
    Case("32-find-ocr-not-chosen", (*FIND, *OCR), "ocr", fake_ocr=True, keep_text=None),
    Case("33-fill-not-kept", FILL, "scanned", fake_ocr=True, keep_text="no"),
]


# -- running a case -------------------------------------------------------------------------
def _interrupt_on_second(module, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    real = getattr(module, name)
    calls = {"n": 0}

    def wrapper(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, wrapper)


def _prepare(case: Case, monkeypatch: pytest.MonkeyPatch) -> None:
    import spdf.discovery.listing as listing
    import spdf.discovery.scanner as scanner
    import spdf.extraction.ocr.registry as registry
    import spdf.search.fill_pipeline as fill_pipeline
    import spdf.search.pipeline_common as pipeline_common
    import spdf.search.worker as worker

    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    for key in ("NO_COLOR", "FORCE_COLOR", "TERM"):
        monkeypatch.delenv(key, raising=False)
    if case.fake_ocr:
        monkeypatch.setattr(registry, "discover_engines",
                            lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})
    if case.cloud:
        monkeypatch.setattr(scanner, "is_cloud_only", lambda attributes: True)
        monkeypatch.setattr(listing, "is_cloud_only", lambda attributes: True)
    if case.interrupt == "process_file":
        _interrupt_on_second(pipeline_common, "process_file", monkeypatch)
    elif case.interrupt == "process_listed":
        _interrupt_on_second(worker, "process_listed", monkeypatch)
    elif case.interrupt == "fill_file":
        _interrupt_on_second(fill_pipeline, "fill_file", monkeypatch)


def _args(case: Case, base: Path) -> list[str]:
    places = {"{IN}": str(base / "RH"), "{OUT}": str(base / "saida"), "{TMP}": str(base)}
    out = []
    for arg in (*case.args, "-w", "1"):
        for key, value in places.items():
            arg = arg.replace(key, value)
        out.append(arg.replace("/", os.sep) if str(base) in arg else arg)
    return out


def _collect(case: Case, base: Path, code: int, stdout: str, stderr: str) -> dict[str, str]:
    out_dir = base / "saida"
    files = sorted(p.relative_to(base).as_posix() for p in base.rglob("*")
                   if p.is_file() and "RH" not in p.relative_to(base).parts)
    csv_parts = []
    for rel in files:
        if rel.endswith(".csv") and rel != "lista.csv":
            text = (base / rel).read_text(encoding="utf-8-sig")
            csv_parts.append(f"== {rel}\n{text}")
    log = (base / "run.log").read_text(encoding="utf-8") if case.log else ""
    del out_dir
    return {"stdout": stdout, "stderr": stderr, "code": f"{code}\n",
            "files": "\n".join(files) + "\n", "csv": "\n".join(csv_parts), "log": log}


def run_case(case: Case, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Build the input, run the case and return its normalized outputs."""
    from spdf.cli import app

    base = BASE / case.name
    shutil.rmtree(base, ignore_errors=True)
    root = base / "RH"
    root.mkdir(parents=True)
    TREES[case.tree](root)
    if case.list_kind:
        rows = _list_rows(case.list_kind, root)
        (base / "lista.csv").write_text("\r\n".join(rows), encoding="utf-8-sig")
    if case.fake_ocr and case.keep_text:
        config = Path(os.environ["SPDF_CONFIG_DIR"]) / "config.toml"
        config.write_text(f'[ocr]\nkeep_text = "{case.keep_text}"\n', encoding="utf-8")
    before = snapshot(root)
    args = _args(case, base)
    runner = CliRunner()
    if case.warmup:
        with monkeypatch.context() as m:
            _prepare(case, m)
            runner.invoke(app, args)
        shutil.rmtree(base / "saida", ignore_errors=True)
        (base / "run.log").unlink(missing_ok=True)
    with monkeypatch.context() as m:
        _prepare(case, m)
        result = runner.invoke(app, args)
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        raise result.exception
    assert snapshot(root) == before, "a pasta de entrada foi alterada (Princípio I)"
    outputs = _collect(case, base, result.exit_code, result.stdout, result.stderr)
    replacements = {str(base): "<TMP>",
                    os.environ.get("SPDF_CACHE_DIR", ""): "<CACHE>",
                    os.environ.get("SPDF_CONFIG_DIR", ""): "<CONFIG>"}
    return {key: normalize(value, replacements) for key, value in outputs.items()}


def expected(case: Case) -> dict[str, str] | None:
    folder = EXPECTED / case.name
    if not folder.is_dir():
        return None
    return {key: (folder / f"{key}.txt").read_text(encoding="utf-8") for key in OUTPUTS}


def record(case: Case, outputs: dict[str, str]) -> None:
    folder = EXPECTED / case.name
    folder.mkdir(parents=True, exist_ok=True)
    for key in OUTPUTS:
        (folder / f"{key}.txt").write_text(outputs[key], encoding="utf-8", newline="\n")
