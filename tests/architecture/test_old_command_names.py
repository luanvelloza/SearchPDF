"""SC-006 of 011: no command or message cites the removed names check-ocr and clear-cache."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "spdf"


def test_no_source_file_cites_the_old_ocr_commands():
    found = [f"{path.relative_to(SRC)}: {name}"
             for path in SRC.rglob("*.py")
             for name in ("check-ocr", "clear-cache")
             if name in path.read_text(encoding="utf-8")]
    assert found == []
