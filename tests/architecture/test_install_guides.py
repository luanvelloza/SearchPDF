"""Fitness function: the guides of whoever arrives at the repository (014 US5, FR-025 to FR-027)."""

import re
from pathlib import Path

from spdf.shared import links

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
GUIDE = (ROOT / "docs" / "INSTALACAO.md").read_text(encoding="utf-8")
LEIAME = (ROOT / "packaging" / "windows" / "LEIA-ME.txt").read_text(encoding="utf-8")
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")


def _section(text: str, title: str) -> str:
    start = text.index(f"\n## {title}")
    end = text.find("\n## ", start + 1)
    return text[start:end if end > 0 else None]


def test_the_readme_presents_the_store_and_the_executable_first():
    assert README.startswith("# SearchPDF\n")
    install = _section(README, "Instalar")
    assert README.index("## Instalar") < README.index("## O problema")
    store, exe, python = (install.index(f"**{name}") for name in
                          ("Microsoft Store", "Executável", "Pelo Python"))
    assert store < exe < python
    assert "Download ZIP" in install and "código-fonte" in install
    assert ".sha256" in install and "Get-FileHash" in install
    assert links.PRIVACY_POLICY in README


def test_the_readme_makes_only_the_promise_of_the_policy():
    privacy = _section(README, "Privacidade")
    assert "não envia seus documentos, suas buscas nem os\nresultados a ninguém" in privacy


def test_each_form_says_how_to_install_update_and_remove():
    for title in ("2. Microsoft Store", "3. Executável", "4. Pelo Python"):
        section = _section(GUIDE, title)
        for step in ("### Instalar", "### Atualizar", "### Remover"):
            assert step in section, f"{title}: {step}"
    data = _section(GUIDE, "5. Onde ficam os seus dados")
    assert "Microsoft Store" in data and "LocalState" in data
    assert "%APPDATA%\\spdf" in data and "%LOCALAPPDATA%\\spdf" in data
    assert "ocr-texto.sqlite3" in data and "Criptografado" in data
    assert "Duas formas instaladas" in GUIDE and "Uma versão antiga e uma nova" in GUIDE


def test_the_guide_keeps_the_section_the_messages_point_to():
    """spdf ocr and the engine errors say: veja "Motores de OCR" no guia de instalação."""
    assert re.search(r"^## \d+\. Motores de OCR$", GUIDE, re.MULTILINE)


def test_one_version_in_every_install_line():
    tags = set(re.findall(r"SearchPDF\.git@(v\d+\.\d+\.\d+)", README + GUIDE + CONTRIBUTING))
    names = set(re.findall(r"spdf-(\d+\.\d+\.\d+)-windows-x64\.zip", README + GUIDE))
    assert len(tags) == 1 and {f"v{n}" for n in names} == tags


def test_no_private_repository_left():
    for text in (README, GUIDE, LEIAME, CONTRIBUTING):
        assert "repositório for privado" not in text and "canal\ninterno" not in text
        assert "searchPDF" not in text


def test_relative_links_exist():
    for path, text in ((ROOT / "README.md", README), (ROOT / "docs" / "INSTALACAO.md", GUIDE),
                       (ROOT / "CONTRIBUTING.md", CONTRIBUTING)):
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            assert (path.parent / target).exists(), f"{path.name}: {target}"
