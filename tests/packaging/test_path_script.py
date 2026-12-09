"""Pure PATH functions of packaging/windows/spdf-path.ps1 (005, research R11).

The functions are called through PowerShell (dot-sourced); the Registry and the real PATH are
never touched. Cases: contracts/distribution.md (instalar.cmd, remover.cmd).
"""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "packaging" / "windows" / "spdf-path.ps1"
OURS = r"C:\Users\João Silva\AppData\Local\Programs\spdf"

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell")


def call(function: str, path: str, entry: str = OURS) -> str:
    command = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
               f". '{SCRIPT}'; "
               f"[Console]::Out.Write(({function} -Path $env:T_PATH -Entry $env:T_ENTRY))")
    env = dict(os.environ, T_PATH=path, T_ENTRY=entry)
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-Command", command],
        env=env, capture_output=True, timeout=60)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return proc.stdout.decode("utf-8")


def add(path: str) -> str:
    return call("Add-SpdfPathEntry", path)


def remove(path: str) -> str:
    return call("Remove-SpdfPathEntry", path)


def test_appends_at_the_end():
    assert add(r"C:\Windows;C:\Tools") == rf"C:\Windows;C:\Tools;{OURS}"


def test_does_not_duplicate():
    assert add(rf"C:\Windows;{OURS};C:\Tools") == rf"C:\Windows;C:\Tools;{OURS}"
    assert add(rf"C:\Windows;{OURS}") == rf"C:\Windows;{OURS}"


def test_case_and_trailing_backslash_do_not_matter():
    upper = OURS.upper() + "\\"
    assert add(rf"C:\Windows;{upper}") == rf"C:\Windows;{OURS}"
    assert remove(rf"C:\Windows;{upper}") == r"C:\Windows"


def test_replaces_an_old_spdf_entry():
    old = r"D:\Antigo\Programs\spdf"
    assert add(rf"{old};C:\Windows") == rf"C:\Windows;{OURS}"


def test_keeps_the_other_entries_as_written():
    path = r"%USERPROFILE%\bin;C:\Windows;;%SystemRoot%\system32;C:\Program Files\Git\cmd"
    assert add(path) == f"{path};{OURS}"
    assert remove(f"{path};{OURS}") == path


def test_trailing_semicolon():
    assert add("C:\\Windows;") == f"C:\\Windows;{OURS}"


def test_empty_path():
    assert add("") == OURS
    assert remove(OURS) == ""
    assert remove("") == ""


def test_removes_only_ours():
    other = r"D:\Antigo\Programs\spdf"
    assert remove(rf"C:\Windows;{OURS};{other}") == rf"C:\Windows;{other}"
    assert remove(r"C:\Windows;C:\Tools") == r"C:\Windows;C:\Tools"


def test_unexpanded_form_of_ours_is_recognized():
    entry = os.path.expandvars(r"%LOCALAPPDATA%\Programs\spdf")
    path = r"C:\Windows;%LOCALAPPDATA%\Programs\spdf"
    assert call("Remove-SpdfPathEntry", path, entry) == r"C:\Windows"
    assert call("Add-SpdfPathEntry", path, entry) == rf"C:\Windows;{entry}"


def test_script_encodings():
    """Windows PowerShell 5.1 reads a .ps1 without BOM as ANSI; cmd.exe reads OEM: keep the
    .cmd files ASCII and the messages in the .ps1."""
    assert SCRIPT.read_bytes().startswith(b"\xef\xbb\xbf")
    for name in ("instalar.cmd", "remover.cmd"):
        (SCRIPT.parent / name).read_bytes().decode("ascii")


@pytest.mark.parametrize("local", ["", r"relativa\Local"])
def test_target_is_never_relative(local):
    command = (f". '{SCRIPT}'; try {{ Get-SpdfTarget; exit 0 }} catch {{ exit 7 }}")
    env = dict(os.environ, LOCALAPPDATA=local)
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-Command", command], env=env, capture_output=True, timeout=60)
    assert proc.returncode == 7
