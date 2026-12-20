"""What the protection of the OCR text costs (014, SC-005). Not run by default:
pytest -m benchmark -s tests/benchmark/test_cache_protection.py"""

import sqlite3
import time
from pathlib import Path, PurePath

import pytest

from spdf.extraction import OcrCache
from spdf.shared import PdfFile

PAGES = 10_000
PER_FILE = 10
TEXT = ("RECIBO DE PAGAMENTO Funcionário: MARIA JOSÉ DA SILVA Salário base 3.100,00 " * 45)[:3000]


def _readable_before_014(folder: Path, keys: list[tuple[str, int]]) -> float:
    """Seconds to read the pages from the layout of 0.11.0 (readable, by path)."""
    con = sqlite3.connect(folder / "antes.sqlite3", isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE ocr_text (path TEXT, page INTEGER, engine TEXT, text TEXT, "
                "PRIMARY KEY (path, page, engine))")
    con.execute("BEGIN")
    con.executemany("INSERT INTO ocr_text VALUES (?,?,'windows',?)",
                    [(path, page, TEXT) for path, page in keys])
    con.execute("COMMIT")
    started = time.perf_counter()
    for key in keys:
        assert con.execute("SELECT text FROM ocr_text WHERE path=? AND page=? AND "
                           "engine='windows'", key).fetchone()[0] == TEXT
    con.close()
    return time.perf_counter() - started


@pytest.mark.benchmark
def test_reading_ten_thousand_pages_costs_at_most_two_seconds_more(tmp_path: Path):
    files = []
    for n in range(PAGES // PER_FILE):
        path = tmp_path / f"ponto_{n:04d}.pdf"
        path.write_bytes(b"%PDF-" + str(n).encode())
        files.append(PdfFile(path, PurePath(path.name), path.stat().st_size))
    pages = [(f, p) for f in files for p in range(1, PER_FILE + 1)]
    before = _readable_before_014(tmp_path, [(str(f.path), p) for f, p in pages])

    cache = OcrCache(tmp_path / "cache")
    started = time.perf_counter()
    for pdf, page in pages:
        cache.put(pdf, page, "windows", 300, TEXT)
    writing = time.perf_counter() - started
    cache.close()

    cache = OcrCache(tmp_path / "cache")
    started = time.perf_counter()
    for pdf, page in pages:
        assert cache.get(pdf, page, "windows", 300) == TEXT
    reading = time.perf_counter() - started
    print(f"\n{PAGES} paginas: ler {before:.2f} s -> {reading:.2f} s; gravar {writing:.2f} s")
    assert reading - before <= 2.0
