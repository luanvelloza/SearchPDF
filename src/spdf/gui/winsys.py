"""What the window asks Windows, without pywebview (013 research R2, R11, R16).

The registry and the Win32 calls go through small module functions (_read_value,
_known_folder, _message_box_w, _work_area_raw) so the tests replace them with doubles.
Every answer has a safe fallback: nothing here raises.
"""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

_RUNTIME_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
_RUNTIME_KEYS = (
    ("HKLM", rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{_RUNTIME_GUID}"),
    ("HKLM", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{_RUNTIME_GUID}"),
    ("HKCU", rf"Software\Microsoft\EdgeUpdate\Clients\{_RUNTIME_GUID}"),
)
_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_ACCESSIBILITY = r"Software\Microsoft\Accessibility"
_FOLDERID_DOCUMENTS = "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"
MB_ICONERROR = 0x10
DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR = 20, 35, 36
OUTPUT_FOLDER_NAME = "SearchPDF"


# -- raw calls (replaced in the tests) --------------------------------------------------
def _read_value(root: str, path: str, name: str) -> object | None:
    """A registry value, or None if the key or the value is missing."""
    if sys.platform != "win32":
        return None
    import winreg

    hive = winreg.HKEY_LOCAL_MACHINE if root == "HKLM" else winreg.HKEY_CURRENT_USER
    try:
        with winreg.OpenKey(hive, path) as key:
            value, _ = winreg.QueryValueEx(key, name)
    except OSError:
        return None
    return value


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]


def _known_folder() -> str | None:
    """SHGetKnownFolderPath(FOLDERID_Documents): follows the redirection to OneDrive."""
    if sys.platform != "win32":
        return None
    try:
        guid = _GUID()
        ctypes.oledll.ole32.CLSIDFromString(_FOLDERID_DOCUMENTS, ctypes.byref(guid))
        out = ctypes.c_wchar_p()
        ctypes.oledll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None,
                                                   ctypes.byref(out))
        try:
            return out.value
        finally:
            ctypes.windll.ole32.CoTaskMemFree(out)
    except OSError:
        return None


def _message_box_w(hwnd, text: str, title: str, flags: int) -> int:
    if sys.platform != "win32":
        print(f"{title}: {text}", file=sys.stderr)
        return 0
    return ctypes.windll.user32.MessageBoxW(hwnd, text, title, flags)


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def _work_area_raw() -> tuple[int, int] | None:
    """SystemParametersInfoW(SPI_GETWORKAREA): the screen without the taskbar, in pixels."""
    if sys.platform != "win32":
        return None
    rect = _RECT()
    if not ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
        return None
    return rect.right - rect.left, rect.bottom - rect.top


def _dwm_set(hwnd: int, attribute: int, value: int) -> None:
    """DwmSetWindowAttribute; a Windows that does not know the attribute only refuses it."""
    if sys.platform != "win32":
        return
    data = ctypes.c_int(value)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), ctypes.c_uint(attribute),
                                               ctypes.byref(data), ctypes.sizeof(data))


def _set_app_id(name: str) -> None:
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(name))


# -- answers ----------------------------------------------------------------------------
def webview2_version() -> str | None:
    """The installed Microsoft Edge WebView2 Runtime, or None (R2)."""
    for root, path in _RUNTIME_KEYS:
        value = _read_value(root, path, "pv")
        if isinstance(value, str) and value and value != "0.0.0.0":
            return value
    return None


def documents_dir() -> Path:
    """The Documents folder Windows reports (it may live in OneDrive)."""
    found = _known_folder()
    return Path(found) if found else Path.home() / "Documents"


def first_output_dir() -> Path:
    """Destination the first time: Documentos\\SearchPDF (created only when writing, R11)."""
    return documents_dir() / OUTPUT_FOLDER_NAME


def system_dark() -> bool:
    """Windows apps in dark mode (AppsUseLightTheme = 0)."""
    return _read_value("HKCU", _PERSONALIZE, "AppsUseLightTheme") == 0


def text_scale() -> float:
    """Accessibility > Text size (TextScaleFactor, 100 to 225%) as a factor; 1.0 otherwise."""
    value = _read_value("HKCU", _ACCESSIBILITY, "TextScaleFactor")
    if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 225:
        return value / 100
    return 1.0


def work_area() -> tuple[int, int] | None:
    """Width and height of the usable screen area, or None."""
    try:
        return _work_area_raw()
    except (OSError, AttributeError):
        return None


def message_box(title: str, text: str) -> None:
    """A Windows error box, for when the window itself cannot open."""
    try:
        _message_box_w(None, text, title, MB_ICONERROR)
    except (OSError, AttributeError):
        print(f"{title}: {text}", file=sys.stderr)


def title_bar(hwnd: int, dark: bool, background: str, text: str) -> None:
    """Paint the title bar like the page ("#RRGGBB"). Windows 11 takes any color; Windows 10
    only light or dark (the buttons follow the same choice in both)."""

    def colorref(color: str) -> int:  # 0x00BBGGRR
        red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        return blue << 16 | green << 8 | red

    try:
        _dwm_set(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, int(dark))
        _dwm_set(hwnd, DWMWA_CAPTION_COLOR, colorref(background))
        _dwm_set(hwnd, DWMWA_TEXT_COLOR, colorref(text))
    except (OSError, AttributeError):
        pass


def set_app_id(name: str) -> None:
    """The taskbar identity: without it, a window opened by Python is shown as Python."""
    try:
        _set_app_id(name)
    except (OSError, AttributeError):
        pass


def cpu_count() -> int:
    return os.cpu_count() or 1


def _process_age_raw() -> float | None:
    """Seconds since this process was created (GetProcessTimes), or None."""
    if sys.platform != "win32":
        return None
    creation, exit_, kernel, user = (ctypes.c_ulonglong() for _ in range(4))
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    if not kernel32.GetProcessTimes(ctypes.c_void_p(kernel32.GetCurrentProcess()),
                                    ctypes.byref(creation), ctypes.byref(exit_),
                                    ctypes.byref(kernel), ctypes.byref(user)):
        return None
    now = ctypes.c_ulonglong()
    kernel32.GetSystemTimeAsFileTime(ctypes.byref(now))
    return (now.value - creation.value) / 10_000_000


def process_age() -> float | None:
    """How long ago the process started, for the opening measurement (R15)."""
    try:
        return _process_age_raw()
    except (OSError, AttributeError):
        return None


class _UnicodeString(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ushort), ("maximum", ctypes.c_ushort),
                ("buffer", ctypes.c_void_p)]


def _command_line_raw(pid: int) -> str | None:
    """The command line of another process (NtQueryInformationProcess, class 60), or None."""
    if sys.platform != "win32":
        return None
    kernel32, ntdll = ctypes.windll.kernel32, ctypes.windll.ntdll
    kernel32.OpenProcess.restype = ctypes.c_void_p
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        size = ctypes.c_ulong(0)
        ntdll.NtQueryInformationProcess(ctypes.c_void_p(handle), 60, None, 0, ctypes.byref(size))
        if not size.value:
            return None
        data = ctypes.create_string_buffer(size.value)
        if ntdll.NtQueryInformationProcess(ctypes.c_void_p(handle), 60, data, size,
                                           ctypes.byref(size)) != 0:
            return None
        text = _UnicodeString.from_buffer(data)
        return ctypes.wstring_at(text.buffer, text.length // 2) if text.buffer else None
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(handle))


def command_line(pid: int) -> str | None:
    """How a process was started, for the WebView2 check of the measurement mode (014 R9)."""
    try:
        return _command_line_raw(pid)
    except (OSError, AttributeError, ValueError):
        return None
