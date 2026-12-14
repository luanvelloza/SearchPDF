"""Fitness function: the window's screen needs nothing from the internet (013 FR-031, R3).

Every file of src/spdf/gui/web is local: no http(s) or protocol-relative address in src, href,
url(), @import or import, and no ES modules (they do not load from file://).
"""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "src" / "spdf" / "gui" / "web"

_EXTERNAL = re.compile(
    r"""(?:src|href|action)\s*=\s*["']\s*(?:https?:)?//"""   # attributes
    r"""|url\(\s*["']?\s*(?:https?:)?//"""                    # CSS url()
    r"""|@import\s+(?:url\()?\s*["']?\s*(?:https?:)?//"""     # CSS @import
    r"""|\bimport\b[^;\n]*["'](?:https?:)?//"""               # JS import
    r"""|\bfetch\(\s*["'`]\s*(?:https?:)?//""",               # JS fetch
    re.IGNORECASE,
)


def _files():
    return sorted(p for p in WEB.rglob("*") if p.suffix in {".html", ".css", ".js", ".svg"})


def test_the_screen_files_exist():
    assert (WEB / "index.html").is_file()
    assert _files()


def test_no_file_points_outside_the_package():
    offenders = []
    for path in _files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _EXTERNAL.search(line):
                offenders.append(f"{path.relative_to(WEB)}:{number}: {line.strip()}")
    assert not offenders, "\n".join(offenders)


def test_no_es_modules():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'type="module"' not in html
    for path in WEB.rglob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|export)\s", text, re.MULTILINE), path.name


def test_the_pattern_catches_external_addresses():
    for line in ('<script src="https://cdn.example/x.js">', "a{background:url(//x.y/z.png)}",
                 '@import url("http://fonts.example/a.css");', 'fetch("https://x.y/stats")'):
        assert _EXTERNAL.search(line), line
    for line in ('<script src="js/app.js">', "a{background:url(data:image/svg+xml;base64,AA)}"):
        assert not _EXTERNAL.search(line), line
