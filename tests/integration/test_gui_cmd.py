"""`spdf gui` (013 contracts/cli.md §1, research R13), with subprocess.Popen replaced."""

import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from spdf.cli import gui_cmd
from spdf.cli.app import app


class FakePopen:
    calls: list = []

    def __init__(self, args, **kwargs):
        FakePopen.calls.append((args, kwargs))


@pytest.fixture
def popen(monkeypatch):
    FakePopen.calls = []
    monkeypatch.setattr(gui_cmd.subprocess, "Popen", FakePopen)
    return FakePopen


@pytest.fixture
def installed(monkeypatch):
    monkeypatch.setattr(gui_cmd, "_window_installed", lambda: True)


def _run(*args):
    return CliRunner().invoke(app, ["gui", *args], prog_name="spdf")


def _layout(monkeypatch, tmp_path, *, beside=False, scripts=False, pythonw=False,
            frozen=False):
    exe_dir = tmp_path / "exe"
    scripts_dir = tmp_path / "scripts"
    exe_dir.mkdir()
    scripts_dir.mkdir()
    executable = exe_dir / ("spdf.exe" if frozen else "python.exe")
    executable.write_bytes(b"")
    if beside:
        (exe_dir / "spdf-gui.exe").write_bytes(b"")
    if scripts:
        (scripts_dir / "spdf-gui.exe").write_bytes(b"")
    if pythonw:
        (exe_dir / "pythonw.exe").write_bytes(b"")
    monkeypatch.setattr(gui_cmd.sys, "executable", str(executable))
    monkeypatch.setattr(gui_cmd, "_scripts_dir", lambda: scripts_dir)
    if frozen:
        monkeypatch.setattr(gui_cmd.sys, "frozen", True, raising=False)
    return exe_dir, scripts_dir


def test_opens_the_window_detached(popen, installed, monkeypatch, tmp_path):
    exe_dir, _ = _layout(monkeypatch, tmp_path, beside=True, scripts=True, pythonw=True)
    result = _run()
    assert result.exit_code == 0, result.output
    assert result.output == ""
    args, kwargs = popen.calls[0]
    assert args == [str(exe_dir / "spdf-gui.exe")]
    if sys.platform == "win32":
        assert kwargs["creationflags"] & subprocess.DETACHED_PROCESS
        assert kwargs["creationflags"] & subprocess.CREATE_NEW_PROCESS_GROUP
    assert kwargs["stdin"] is subprocess.DEVNULL and kwargs["stdout"] is subprocess.DEVNULL
    assert kwargs["stderr"] is subprocess.DEVNULL and kwargs["close_fds"] is True


def test_then_the_scripts_folder(popen, installed, monkeypatch, tmp_path):
    _, scripts_dir = _layout(monkeypatch, tmp_path, scripts=True, pythonw=True)
    assert _run().exit_code == 0
    assert popen.calls[0][0] == [str(scripts_dir / "spdf-gui.exe")]


def test_then_pythonw(popen, installed, monkeypatch, tmp_path):
    exe_dir, _ = _layout(monkeypatch, tmp_path, pythonw=True)
    assert _run().exit_code == 0
    assert popen.calls[0][0] == [str(exe_dir / "pythonw.exe"), "-m", "spdf.gui"]


def test_window_not_installed(popen, monkeypatch, tmp_path):
    _layout(monkeypatch, tmp_path, beside=True)
    monkeypatch.setattr(gui_cmd.importlib.util, "find_spec",
                        lambda name: None if name == "webview" else object())
    result = _run()
    assert result.exit_code == 2
    assert "✖ A janela do SearchPDF não está instalada." in result.output
    assert '"spdf[gui,windows-ocr] @ ' in result.output and "INSTALACAO.md" in result.output
    assert popen.calls == []


def test_the_executable_always_has_the_window(popen, monkeypatch, tmp_path):
    exe_dir, _ = _layout(monkeypatch, tmp_path, beside=True, frozen=True)
    monkeypatch.setattr(gui_cmd.importlib.util, "find_spec", lambda name: None)
    assert _run().exit_code == 0
    assert popen.calls[0][0] == [str(exe_dir / "spdf-gui.exe")]


def test_program_not_found(popen, installed, monkeypatch, tmp_path):
    _layout(monkeypatch, tmp_path)
    result = _run()
    assert result.exit_code == 2
    assert "✖ Não encontrei o programa da janela (spdf-gui)." in result.output
    assert "reinstale" in result.output.lower()
    assert popen.calls == []


def test_extra_argument_is_a_usage_error(popen, installed):
    result = _run("x")
    assert result.exit_code == 2 and popen.calls == []


def test_help_lists_the_command():
    result = CliRunner().invoke(app, ["--help"], prog_name="spdf")
    assert result.exit_code == 0 and "Abre a janela do SearchPDF" in result.output


def test_the_cli_does_not_import_the_window():
    code = ("import sys\nfrom spdf.cli.app import app\n"
            "print(any(m == 'spdf.gui' or m.startswith('spdf.gui.') or m == 'webview' "
            "for m in sys.modules))\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         check=True)
    assert out.stdout.strip() == "False"


def test_scripts_dir_is_a_folder():
    assert isinstance(gui_cmd._scripts_dir(), Path)
