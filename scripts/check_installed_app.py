"""Open and close the installed app many times (014, SC-009, research R13).

Usage:  uv run python scripts/check_installed_app.py [--name SearchPDF.Teste] [--times 50]

Half of the openings go through the Start menu (shell:AppsFolder, as a click on the icon) and
half through "spdf gui" (the alias of the package). Each one must show the title "SearchPDF"
and close when asked (WM_CLOSE, as the X of the window), with every process it started gone.
When one fails, the title, the class and the processes of the window are saved in the report,
and only the processes this script opened are ended. Nothing else is touched.

Exit code 0 when every opening worked; 1 otherwise; 2 when the package is not installed.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import asdict, dataclass, field
from pathlib import Path

TITLE = "SearchPDF"
WM_CLOSE = 0x0010
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_TERMINATE = 0x0001
SYNCHRONIZE = 0x00100000
TH32CS_SNAPPROCESS = 0x2


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.OpenProcess.restype = wintypes.HANDLE
ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


@dataclass
class Opening:
    number: int
    how: str
    ok: bool = False
    title_s: float | None = None
    close_s: float | None = None
    problem: str = ""
    diagnosis: dict = field(default_factory=dict)


# -- processes and windows ---------------------------------------------------------------------
def _image_path(pid: int) -> str:
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def package_processes(location: str) -> dict[int, str]:
    """{pid: program} of the processes running from the folder of the package."""
    found: dict[int, str] = {}
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    prefix = os.path.normcase(location.rstrip("\\") + "\\")
    try:
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.szExeFile.lower() in ("spdf-gui.exe", "spdf.exe"):
                path = _image_path(entry.th32ProcessID)
                if os.path.normcase(path).startswith(prefix):
                    found[entry.th32ProcessID] = entry.szExeFile
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return found


def windows_of(pids: set[int]) -> list[dict]:
    """The top-level windows of these processes: handle, title, class, visible."""
    windows: list[dict] = []

    def visit(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, title, 512)
            klass = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, klass, 256)
            windows.append({"hwnd": hwnd, "pid": pid.value, "title": title.value,
                            "class": klass.value, "visible": bool(user32.IsWindowVisible(hwnd))})
        return True

    user32.EnumWindows(ENUM_PROC(visit), 0)
    return windows


def end(pids: set[int]) -> None:
    """End only these processes (the ones this script opened)."""
    for pid in pids:
        handle = kernel32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, False, pid)
        if handle:
            kernel32.TerminateProcess(handle, 1)
            kernel32.WaitForSingleObject(handle, 5000)
            kernel32.CloseHandle(handle)


# -- the package -------------------------------------------------------------------------------
def installed(name: str) -> tuple[str, str] | None:
    """(PackageFamilyName, InstallLocation) of the package, or None."""
    command = (f"Get-AppxPackage -Name '{name}' | Select-Object PackageFamilyName, InstallLocation"
               " | ConvertTo-Json -Compress")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                         text=True).stdout.strip()
    if not out:
        return None
    data = json.loads(out)
    data = data[0] if isinstance(data, list) else data
    return data["PackageFamilyName"], data["InstallLocation"]


def launch(how: str, family: str) -> None:
    if how == "menu":
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{family}!SearchPDF"])
    else:
        alias = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "spdf.exe"
        subprocess.run([str(alias), "gui"], capture_output=True, timeout=60)


def open_and_close(number: int, how: str, family: str, location: str, timeout: float) -> Opening:
    result = Opening(number, how)
    before = set(package_processes(location))
    started = time.monotonic()
    launch(how, family)
    window = None
    mine: set[int] = set()
    while time.monotonic() - started < timeout:
        mine = set(package_processes(location)) - before
        window = next((w for w in windows_of(mine) if w["visible"] and w["title"] == TITLE), None)
        if window:
            break
        time.sleep(0.1)
    if window is None:
        result.problem = f"sem a janela com o título {TITLE} em {timeout:.0f} s"
        return _failed(result, mine, location)
    result.title_s = round(time.monotonic() - started, 2)
    time.sleep(0.5)  # the page is loading: the person would see it before closing
    closing = time.monotonic()
    user32.PostMessageW(window["hwnd"], WM_CLOSE, 0, 0)
    while time.monotonic() - closing < timeout:
        mine |= set(package_processes(location)) - before
        alive = set(package_processes(location)) & mine
        if not alive:
            result.close_s = round(time.monotonic() - closing, 2)
            result.ok = True
            return result
        time.sleep(0.1)
    result.problem = f"não fechou em {timeout:.0f} s depois do pedido"
    return _failed(result, mine, location)


def _failed(result: Opening, mine: set[int], location: str) -> Opening:
    processes = {pid: name for pid, name in package_processes(location).items() if pid in mine}
    result.diagnosis = {"windows": [{k: v for k, v in w.items() if k != "hwnd"}
                                    for w in windows_of(mine)],
                        "processes": processes}
    end(mine)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="SearchPDF.Teste", help="nome do pacote instalado")
    parser.add_argument("--times", type=int, default=50, help="aberturas (metade de cada jeito)")
    parser.add_argument("--timeout", type=float, default=20.0, help="segundos para cada etapa")
    parser.add_argument("--report", type=Path, default=Path("build") / "aberturas.json")
    args = parser.parse_args(argv)
    found = installed(args.name)
    if found is None:
        print(f"✖ O pacote {args.name} não está instalado.")
        return 2
    family, location = found
    results = []
    for number in range(1, args.times + 1):
        how = "menu" if number % 2 else "spdf gui"
        result = open_and_close(number, how, family, location, args.timeout)
        mark = "✔" if result.ok else "✖"
        print(f"{mark} {number:>2} {how:<8} título {result.title_s} s · fechou {result.close_s} s"
              + (f" · {result.problem}" if result.problem else ""), flush=True)
        results.append(result)
        time.sleep(0.5)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=1),
                           encoding="utf-8")
    good = [r for r in results if r.ok]
    titles = sorted(r.title_s for r in good)
    summary = f"{len(good)} de {len(results)} aberturas fecharam"
    if titles:
        summary += (f" · título: mediana {titles[len(titles) // 2]} s, maior {titles[-1]} s")
    print(("✔ " if len(good) == len(results) else "✖ ") + summary + f" · {args.report}")
    return 0 if len(good) == len(results) else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
