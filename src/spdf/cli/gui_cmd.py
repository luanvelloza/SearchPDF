"""`spdf gui`: opens the SearchPDF window and gives the terminal back at once.

specs/013-gui contracts/cli.md §1 and research R13. The command never imports spdf.gui nor
webview: it only checks that the window is installed and starts the window program detached
from the terminal (closing the terminal does not close the window).
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import sysconfig
from pathlib import Path

from spdf import __version__
from spdf.cli.common import usage_error

PROGRAM = "spdf-gui"
REPOSITORY = "git+https://github.com/luanvelloza/SearchPDF.git"


def _scripts_dir() -> Path:
    return Path(sysconfig.get_path("scripts"))


def _window_installed() -> bool:
    """The executable always has the window; a Python install needs the gui extra."""
    if getattr(sys, "frozen", False):
        return True
    return importlib.util.find_spec("webview") is not None


def find_program() -> list[str] | None:
    """spdf-gui.exe beside the running executable; spdf-gui of the scripts folder;
    pythonw.exe -m spdf.gui of the same Python (R13)."""
    here = Path(sys.executable).parent
    for candidate in (here / f"{PROGRAM}.exe", _scripts_dir() / f"{PROGRAM}.exe"):
        if candidate.is_file():
            return [str(candidate)]
    pythonw = here / "pythonw.exe"
    if pythonw.is_file():
        return [str(pythonw), "-m", "spdf.gui"]
    return None


def _detached() -> dict:
    options: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                     "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        options["creationflags"] = (subprocess.DETACHED_PROCESS
                                    | subprocess.CREATE_NEW_PROCESS_GROUP)
    else:
        options["start_new_session"] = True
    return options


def gui() -> None:
    """Abre a janela do SearchPDF."""
    if not _window_installed():
        usage_error(
            "A janela do SearchPDF não está instalada.\n"
            "  Para instalar, rode de novo a instalação com o componente gui:\n"
            f'  uv tool install --force --python 3.14 "spdf[gui,windows-ocr] @ '
            f'{REPOSITORY}@v{__version__}"\n'
            "  Veja \"A janela do SearchPDF\" no guia de instalação (INSTALACAO.md).")
    program = find_program()
    if program is None:
        usage_error(f"Não encontrei o programa da janela ({PROGRAM}).\n"
                    "  A instalação parece incompleta: reinstale o spdf "
                    "(veja o guia de instalação, INSTALACAO.md).")
    subprocess.Popen(program, **_detached())


__all__ = ["find_program", "gui"]
