"""Fitness function: what SearchPDF says in public about the data (014 FR-019, FR-022, R11).

The window keeps no internet address of its own: the public addresses are in spdf.shared.links,
and the screen asks Python to open them by name. No text for people promises that "nothing is
sent": WebView2 sends the technical data Microsoft requires, and the policy says so.
"""

import ast
import re
from pathlib import Path

from spdf.shared import links

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "src" / "spdf" / "gui" / "web"
STORE_TEXTS = ROOT / "specs" / "014-microsoft-store" / "textos"

# "nada é enviado", "nenhum dado sai", "não envia nada", "sem enviar nada", "100% offline"...
_PROMISE = re.compile(
    r"nada\s+(?:é|e|será|sera)\s+enviad"
    r"|não\s+envia(?:mos)?\s+nada|nao\s+envia(?:mos)?\s+nada"
    r"|sem\s+enviar\s+nada"
    r"|nenhum\s+dado\s+(?:é\s+enviado|sai)"
    r"|nothing\s+is\s+sent|100\s*%\s*offline",
    re.IGNORECASE,
)


def _public_texts():
    """The texts people read: the window, the README, the guides, the CHANGELOG, the site and the
    texts of the Store."""
    paths = [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "docs" / "INSTALACAO.md",
             ROOT / "docs" / "CLI.md"]
    paths += sorted((ROOT / "docs").glob("*.md"))
    paths += sorted(STORE_TEXTS.glob("*.md"))
    paths += sorted(p for p in WEB.rglob("*") if p.suffix in {".html", ".js"})
    return sorted({p for p in paths if p.is_file()})


def test_the_public_texts_exist():
    names = {p.name for p in _public_texts()}
    assert {"README.md", "CHANGELOG.md", "INSTALACAO.md", "textos.js",
            "politica-de-privacidade.md", "pagina-da-loja.md"} <= names


def test_no_text_promises_that_nothing_is_sent():
    offenders = []
    for path in _public_texts():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _PROMISE.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not offenders, "\n".join(offenders)


def test_the_public_addresses():
    assert links.PRIVACY_POLICY == "https://luanvelloza.github.io/SearchPDF/privacidade"
    assert links.PROJECT_PAGE == "https://github.com/luanvelloza/SearchPDF"
    assert links.PUBLIC == {"privacy": links.PRIVACY_POLICY, "project": links.PROJECT_PAGE}


def test_no_address_inside_the_screen():
    """The screen names the links; only Python knows where they go (R11)."""
    for path in (p for p in WEB.rglob("*") if p.is_file() and p.suffix in {".html", ".js",
                                                                           ".css"}):
        text = path.read_text(encoding="utf-8")
        assert "github" not in text.lower(), path.name
        for address in links.PUBLIC.values():
            assert address not in text, path.name


# -- the site (014 R11, T049) ----------------------------------------------------------------
DOCS = ROOT / "docs"
SITE = {"_config.yml", "index.md", "privacidade.md"}


def _excluded():
    lines = (DOCS / "_config.yml").read_text(encoding="utf-8").splitlines()
    start = lines.index("exclude:")
    names = []
    for line in lines[start + 1:]:
        if not line.startswith("  - "):
            break
        names.append(line[4:].strip())
    return set(names)


def test_the_site_publishes_only_the_policy():
    """Everything else in docs/ is left out of GitHub Pages: the site is the policy."""
    others = {p.name for p in DOCS.iterdir()} - SITE
    assert others == _excluded()


def test_the_policy_of_the_site_is_the_approved_text():
    page = (DOCS / "privacidade.md").read_text(encoding="utf-8")
    front, body = page.removeprefix("---\n").split("\n---\n\n", 1)
    assert "permalink: /privacidade" in front.splitlines()
    assert body == (STORE_TEXTS / "politica-de-privacidade.md").read_text(encoding="utf-8")


def test_the_address_of_the_policy_is_the_page_of_the_site():
    assert links.PRIVACY_POLICY.endswith("/SearchPDF/privacidade")
    index = (DOCS / "index.md").read_text(encoding="utf-8")
    assert "(privacidade)" in index and links.PROJECT_PAGE in index


# -- no network in the program (014 FR-019, the policy) ------------------------------------------
SRC = ROOT / "src" / "spdf"
NETWORK = {"socket", "ssl", "http", "urllib", "urllib3", "requests", "httpx", "aiohttp",
           "ftplib", "smtplib", "imaplib", "poplib", "telnetlib", "xmlrpc", "webbrowser",
           "websocket", "websockets", "bottle"}


def test_the_program_has_no_network_code():
    """SearchPDF itself never talks to the network: no module of it imports a network library.
    The links of "Sobre" go to the browser through Windows (os.startfile)."""
    offenders = []
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            offenders += [f"{path.relative_to(SRC)}:{node.lineno}: {name}" for name in names
                          if name.split(".")[0] in NETWORK]
    assert not offenders, "\n".join(offenders)
