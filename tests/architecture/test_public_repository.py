"""Fitness function: the public repository holds no real documents or data (014 FR-028, T063).

The history was swept before the repository was opened (specs/014-microsoft-store/checklists/
varredura.md). From then on, a PDF, a spreadsheet, a database or a secrets file never enters it: the
tests make the PDFs they use in temporary folders.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = (".pdf", ".csv", ".xls", ".xlsx", ".ods", ".sqlite3", ".db", ".docx", ".doc")
SECRETS = (".env",)


def _tracked():
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run([git, "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [Path(name) for name in out.decode("utf-8").split("\0") if name]


def test_no_document_or_database_is_in_the_repository():
    found = [p.as_posix() for p in _tracked() if p.suffix.lower() in DOCUMENTS]
    assert found == []


def test_no_secrets_file_is_in_the_repository():
    found = [p.as_posix() for p in _tracked()
             if p.name.lower() in SECRETS or p.name.lower().startswith(".env.")]
    assert found == []


@pytest.mark.parametrize("name", ["folha.pdf", "Pasta/RECIBO.PDF", "lista.csv", "nomes.xlsx",
                                  "ocr-texto.sqlite3", ".env", ".env.local"])
def test_git_ignores_documents_and_secrets(name):
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    proc = subprocess.run([git, "check-ignore", "-q", "--no-index", name], cwd=ROOT)
    assert proc.returncode == 0, f"{name} is not ignored by .gitignore"
