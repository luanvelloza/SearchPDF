"""The executable package, built from the registry and run for real (005, US3, research R16).

Marker `packaging`: excluded from the default run (it builds the package; takes minutes).
Run with:  uv run pytest -m packaging

data-model.md: Pacote do executável.conteúdo, Pacote do executável.impressão digital.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

from spdf import __version__
from tests.conftest import snapshot
from tests.pdf_factory import filler, make_scanned_pdf, make_tree, maria, scanned_receipt

pytestmark = pytest.mark.packaging

ROOT = Path(__file__).resolve().parents[2]
HINT = ('Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no '
        "guia de instalação (INSTALACAO.md).")
CONTENT = {"programa", "licencas", "instalar.cmd", "remover.cmd", "spdf-path.ps1", "LEIA-ME.txt",
           "LICENCAS.txt"}


@pytest.fixture(scope="module")
def package(tmp_path_factory):
    """Build the package once (scripts/build_exe.py) and unzip it."""
    out = tmp_path_factory.mktemp("dist")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_exe.py"), "--output",
                           str(out)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=1800)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]
    [zip_path] = out.glob("spdf-*-windows-x64.zip")
    unzipped = tmp_path_factory.mktemp("unzipped")
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(unzipped)
    [folder] = unzipped.iterdir()
    return zip_path, folder


@pytest.fixture
def run_exe(package, tmp_path):
    """Run spdf.exe with an empty TEMP of its own (FR-015: nothing may be written there)."""
    exe = package[1] / "programa" / "spdf.exe"
    temp = tmp_path / "temp-vazio"
    temp.mkdir()

    def _run(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
        env = dict(os.environ, TEMP=str(temp), TMP=str(temp), PYTHONIOENCODING="utf-8",
                   COLUMNS="200")
        return subprocess.run([str(exe), *args], env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)

    _run.exe = exe
    _run.temp = temp
    return _run


def program_files(folder: Path) -> dict[str, str]:
    return snapshot(folder / "programa")


def test_package_name_content_and_fingerprint(package):
    zip_path, folder = package
    version = __version__
    assert zip_path.name in (f"spdf-{version}-windows-x64.zip",
                             f"spdf-{version}-dev-windows-x64.zip")
    assert folder.name == zip_path.name.removesuffix(".zip")
    assert {p.name for p in folder.iterdir()} == CONTENT
    assert (folder / "programa" / "spdf.exe").is_file()
    assert (folder / "programa" / "spdf-gui.exe").is_file()
    assert any((folder / "licencas").iterdir())
    for script in ("instalar.cmd", "remover.cmd", "spdf-path.ps1"):
        data = (folder / script).read_bytes()
        assert data.count(b"\n") == data.count(b"\r\n"), f"{script} sem CRLF"
    listing = (folder / "LICENCAS.txt").read_text(encoding="utf-8")
    assert "pypdfium2" in listing and "Python" in listing and "rapidocr" not in listing
    line = zip_path.with_name(zip_path.name + ".sha256").read_text(encoding="utf-8")
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert line == f"{digest}  {zip_path.name}\n"


def test_the_window_files_and_licenses(package):
    """013 T081: the screen, the parts of pywebview for Windows only, and their licenses."""
    folder = package[1]
    web = folder / "programa" / "lib" / "spdf" / "gui" / "web"
    assert snapshot(web) == snapshot(ROOT / "src" / "spdf" / "gui" / "web")
    platforms = folder / "programa" / "lib" / "webview" / "platforms"
    names = {p.stem for p in platforms.iterdir()}
    assert "edgechromium" in names and not names & {"android", "cef", "cocoa", "gtk", "qt"}
    listing = (folder / "LICENCAS.txt").read_text(encoding="utf-8")
    for name in ("pywebview", "pythonnet", "clr_loader", "pillow", "Microsoft.Web.WebView2"):
        assert name.lower() in listing.lower(), name
    texts = {p.name for p in (folder / "licencas" / "Microsoft.Web.WebView2-1.0.3856.49").iterdir()}
    assert texts == {"LICENSE.txt", "NOTICE.txt"}


def test_both_programs_have_the_icon(package):
    import ctypes

    for name in ("spdf.exe", "spdf-gui.exe"):
        path = str(package[1] / "programa" / name)
        assert ctypes.windll.shell32.ExtractIconExW(path, -1, None, None, 0) >= 1, name


def test_the_window_opens(package, tmp_path):
    """spdf-gui.exe in the hidden check mode: no Python, no console, the times written (R15)."""
    program = package[1] / "programa"
    before = program_files(package[1])
    target = tmp_path / "tempos.json"
    env = dict(os.environ, SPDF_GUI_SMOKE=str(target), SPDF_GUI_DIR=str(tmp_path / "janela"))
    proc = subprocess.run([str(program / "spdf-gui.exe")], env=env, timeout=120)
    assert proc.returncode == 0
    times = json.loads(target.read_text(encoding="utf-8"))
    assert 0 < times["window_created"] <= times["screen_ready"] <= times["search_loaded"]
    assert times["screen_ready"] <= 5.0  # SC-002 is measured by hand; this only catches a hang
    assert not (tmp_path / "janela" / "erros").exists()
    assert program_files(package[1]) == before


def test_webview2_is_quiet_in_the_built_window(package, tmp_path):
    """014 R9, contracts/janela.md §6: in the open window SmartScreen, autofill and password
    saving are off, and the WebView2 processes start with crash reports turned off."""
    target = tmp_path / "tempos.json"
    env = dict(os.environ, SPDF_GUI_SMOKE=str(target), SPDF_GUI_DIR=str(tmp_path / "janela"))
    proc = subprocess.run([str(package[1] / "programa" / "spdf-gui.exe")], env=env, timeout=120)
    assert proc.returncode == 0
    webview2 = json.loads(target.read_text(encoding="utf-8"))["webview2"]
    assert webview2 == {"smartscreen": False, "autofill": False, "password_autosave": False,
                        "environment": "custom", "crash_reporting_off": True, "errors": []}


def test_search_and_preview_in_the_built_window(package, tmp_path):
    """The real spdf-gui.exe, driven through the WebView2 debugging port: the search and the
    page preview start their processes from this same executable, and nothing is left behind.
    Nor anything readable: the term, the pages, the PDFs and the folder are nowhere in what the
    window keeps, webview\\ included (014 SC-002, T050)."""
    import psutil

    from tests.integration.test_nothing_readable import readable

    sync_api = pytest.importorskip("playwright.sync_api")
    exe = package[1] / "programa" / "spdf-gui.exe"
    root = tmp_path / "Recursos Humanos"
    make_tree(root, {"a/folha.pdf": ([maria(1), filler(2), maria(3)], [1, 3]),
                     "b/ponto.pdf": ([filler(1), maria(2)], [2])})
    before = snapshot(root)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    env = dict(os.environ, SPDF_GUI_DIR=str(tmp_path / "janela"),
               WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-port={port}")
    proc = subprocess.Popen([str(exe)], env=env)
    try:
        with sync_api.sync_playwright() as playwright:
            deadline = time.monotonic() + 30
            while True:
                try:
                    browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
                    break
                except sync_api.Error:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.3)
            page = browser.contexts[0].pages[0]
            asked: list[str] = []  # everything the page asks for from here on: nothing online
            page.on("request", lambda request: asked.append(request.url))
            page.wait_for_function("window.App && App.estado.opcoesLidas")
            page.locator("#termo").fill("MARIA JOSÉ")
            page.locator("#pasta").fill(str(root))
            page.locator("#btn-revisar").click()
            page.locator("#lista-tabela").wait_for(timeout=60_000)
            assert page.evaluate("App.estado.lista.itens.length") == 3
            page.wait_for_function("document.querySelector('.vista-caixa img')?.naturalWidth > 0",
                                   timeout=30_000)
            page.evaluate("window.pywebview.api.confirm_close()")
        assert proc.wait(timeout=60) == 0
        assert [url for url in asked if not url.startswith(("file:", "data:", "blob:"))] == []
    finally:
        if proc.poll() is None:
            proc.kill()
    deadline = time.monotonic() + 15
    while left := [p.pid for p in psutil.process_iter(["exe"])
                   if (p.info["exe"] or "").lower() == str(exe).lower()]:
        assert time.monotonic() < deadline, f"spdf-gui.exe sobrando: {left}"
        time.sleep(0.5)
    assert not (tmp_path / "janela" / "erros").exists()
    assert snapshot(root) == before
    kept = [tmp_path / "janela", Path(os.environ["SPDF_CACHE_DIR"]),
            Path(os.environ["SPDF_CONFIG_DIR"])]
    assert (tmp_path / "janela" / "webview").is_dir()
    words = ("maria jos", "123.456.789", "analista", "folha.pdf", "ponto.pdf", "recursos humanos")
    assert readable(kept, words) == []


def test_version_status_and_speed(package, run_exe):
    before = program_files(package[1])
    r = run_exe("--version")
    assert r.returncode == 0 and r.stdout.strip() == f"spdf {__version__} (executável)"
    r = run_exe("ocr")
    assert "✔ windows " in r.stdout or "✖ windows " in r.stdout, r.stdout + r.stderr
    assert r.stdout.count(HINT) == 1 and "rapidocr " not in r.stdout
    start = time.perf_counter()
    run_exe("--version")
    assert time.perf_counter() - start <= 2.0  # SC-006, second run
    assert program_files(package[1]) == before
    assert not any(run_exe.temp.iterdir())


def test_find_with_workers_keeps_the_input_intact(package, run_exe, tmp_path):
    root = tmp_path / "RH"
    make_tree(root, {
        "2025/03/folha.pdf": ([maria(1), filler(2), maria(3)], [1, 3]),
        "2025/04/folha.pdf": ([filler(1), maria(2)], [2]),
        "2025/04/ponto.pdf": ([filler(1)], []),
    })
    before_input, before_program = snapshot(root), program_files(package[1])
    r = run_exe("find", "-t", "MARIA JOSÉ", "-i", str(root), "-w", "2",
                "--csv", str(tmp_path / "lista.csv"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "lista.csv").read_text(encoding="utf-8-sig").count("folha.pdf") == 3
    assert snapshot(root) == before_input
    assert program_files(package[1]) == before_program
    assert not any(run_exe.temp.iterdir())


@pytest.mark.usefixtures("keeps_text")  # 014: the fill only runs keeping the text read
def test_interrupt_leaves_no_process(package, run_exe, tmp_path):
    psutil = pytest.importorskip("psutil")
    root = tmp_path / "escaneados"
    for n in range(12):
        make_scanned_pdf(root / f"lote_{n:02d}.pdf", [scanned_receipt()] * 10)
    env = dict(os.environ, TEMP=str(run_exe.temp), TMP=str(run_exe.temp))
    proc = subprocess.Popen([str(run_exe.exe), "ocr", "fill", "-i", str(root), "-w", "2", "-q"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and not psutil.Process(proc.pid).children():
        time.sleep(0.2)
    assert psutil.Process(proc.pid).children(), "os workers não começaram"
    proc.send_signal(subprocess.signal.CTRL_BREAK_EVENT)
    proc.wait(timeout=60)
    exe = str(run_exe.exe).lower()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        left = [p for p in psutil.process_iter(["exe"]) if (p.info["exe"] or "").lower() == exe]
        if not left:
            break
        time.sleep(0.5)
    assert not left, f"spdf.exe sobrando: {[p.pid for p in left]}"
    assert not any(run_exe.temp.iterdir())


def run_path_script(folder: Path, action: str, local: Path, user_path: str) -> tuple[int, str, str]:
    """Run Invoke-SpdfInstall/Uninstall of the package's spdf-path.ps1 with LOCALAPPDATA in a
    temporary folder and the Registry replaced by a variable: the real PATH is never touched."""
    command = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
               "$env:LOCALAPPDATA = $env:T_LOCAL; "
               f". '{folder / 'spdf-path.ps1'}'; "
               "$global:FakePath = $env:T_PATH; "
               "function Get-UserPath { return [string]$global:FakePath }; "
               "function Set-UserPath { param([string]$Value) $global:FakePath = $Value }; "
               f"$code = Invoke-Spdf{action}; "
               "Write-Host \"PATH=$global:FakePath\"; exit $code")
    env = dict(os.environ, T_LOCAL=str(local), T_PATH=user_path)
    proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                           "Bypass", "-Command", command], env=env, capture_output=True,
                          timeout=300)
    out = proc.stdout.decode("utf-8", "replace")
    message, _, path = out.rpartition("PATH=")
    return proc.returncode, message.strip(), path.strip()


def test_install_update_and_remove(package, tmp_path):
    folder = package[1]
    local = tmp_path / "Local Ação"
    target = local / "Programs" / "spdf"
    windows = r"C:\Windows;%USERPROFILE%\bin"

    code, message, path = run_path_script(folder, "Install", local, windows)
    assert code == 0, message
    assert message.startswith(f"✔ spdf {__version__} instalado em {target}. Abra um terminal novo")
    assert path == f"{windows};{target}"
    assert (target / "spdf.exe").is_file()
    installed = snapshot(target)
    assert installed == program_files(folder)
    r = subprocess.run([str(target / "spdf.exe"), "--version"], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    assert r.stdout.strip() == f"spdf {__version__} (executável)"  # path with accent and space

    code, message, path = run_path_script(folder, "Install", local, path)  # same version again
    assert code == 0 and "substituiu" not in message, message
    assert path == f"{windows};{target}"
    assert sorted(p.name for p in (local / "Programs").iterdir()) == ["spdf"]

    with open(target / "spdf.exe", "rb"):  # in use: nothing changes
        code, message, path = run_path_script(folder, "Install", local, path)
        assert code == 1
        assert message == ("✖ O spdf está aberto. Feche a janela do SearchPDF e os terminais que "
                           "estão usando o spdf e rode de novo.")
        code, message, _ = run_path_script(folder, "Uninstall", local, path)
        assert code == 1 and "está aberto" in message
    assert snapshot(target) == installed
    assert sorted(p.name for p in (local / "Programs").iterdir()) == ["spdf"]

    code, message, path = run_path_script(folder, "Uninstall", local, path)
    assert code == 0 and message.startswith("✔ spdf removido."), message
    assert "spdf ocr clear" in message
    assert path == windows and not target.exists()

    code, message, path = run_path_script(folder, "Uninstall", local, path)
    assert (code, message, path) == (0, "Nada a remover.", windows)

    code, message, path = run_path_script(folder, "Uninstall", local, f"{windows};{target}")
    assert code == 0 and message.startswith("✔ spdf removido.")  # folder deleted by hand
    assert path == windows


def test_install_needs_the_unzipped_program(package, tmp_path):
    lone = tmp_path / "sozinho"
    lone.mkdir()
    shutil.copy2(package[1] / "spdf-path.ps1", lone / "spdf-path.ps1")
    code, message, path = run_path_script(lone, "Install", tmp_path / "local", r"C:\Windows")
    assert code == 1 and "Descompacte o .zip inteiro" in message
    assert path == r"C:\Windows"
