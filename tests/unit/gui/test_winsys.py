"""winsys: what the window asks Windows (013 research R2, R11, R16), with test doubles."""

import sys
from pathlib import Path

import pytest

from spdf.gui import winsys

GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


@pytest.fixture
def registry(monkeypatch):
    """A fake registry: {(root, path, name): value}."""
    values: dict = {}
    monkeypatch.setattr(winsys, "_read_value",
                        lambda root, path, name: values.get((root, path, name)))
    return values


# -- WebView2 Runtime -------------------------------------------------------------------
@pytest.mark.parametrize("root, path", [
    ("HKLM", rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{GUID}"),
    ("HKLM", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{GUID}"),
    ("HKCU", rf"Software\Microsoft\EdgeUpdate\Clients\{GUID}"),
])
def test_runtime_present(registry, root, path):
    registry[(root, path, "pv")] = "131.0.2903.70"
    assert winsys.webview2_version() == "131.0.2903.70"


@pytest.mark.parametrize("pv", [None, "", "0.0.0.0", 3])
def test_runtime_missing(registry, pv):
    registry[("HKLM", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{GUID}", "pv")] = pv
    assert winsys.webview2_version() is None


# -- Documents --------------------------------------------------------------------------
def test_documents_from_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(winsys, "_known_folder", lambda: str(tmp_path / "OneDrive" / "Docs"))
    assert winsys.documents_dir() == tmp_path / "OneDrive" / "Docs"
    assert winsys.first_output_dir() == tmp_path / "OneDrive" / "Docs" / "SearchPDF"
    assert not (tmp_path / "OneDrive").exists()  # nothing is created


def test_documents_fallback(monkeypatch):
    monkeypatch.setattr(winsys, "_known_folder", lambda: None)
    assert winsys.documents_dir() == Path.home() / "Documents"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_documents_for_real():
    assert winsys.documents_dir().is_dir()


# -- theme and text size ----------------------------------------------------------------
PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
ACCESSIBILITY = r"Software\Microsoft\Accessibility"


@pytest.mark.parametrize("value, dark", [(0, True), (1, False), (None, False)])
def test_system_dark(registry, value, dark):
    registry[("HKCU", PERSONALIZE, "AppsUseLightTheme")] = value
    assert winsys.system_dark() is dark


@pytest.mark.parametrize("value, scale", [(None, 1.0), (100, 1.0), (150, 1.5), (225, 2.25),
                                          (50, 1.0), (300, 1.0), ("x", 1.0)])
def test_text_scale(registry, value, scale):
    registry[("HKCU", ACCESSIBILITY, "TextScaleFactor")] = value
    assert winsys.text_scale() == scale


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_real_registry_answers():
    assert isinstance(winsys.system_dark(), bool)
    assert 1.0 <= winsys.text_scale() <= 2.25
    version = winsys.webview2_version()
    assert version is None or version.count(".") == 3


# -- message box and work area ----------------------------------------------------------
def test_message_box_calls_windows(monkeypatch):
    calls = []
    monkeypatch.setattr(winsys, "_message_box_w", lambda *args: calls.append(args) or 1)
    winsys.message_box("SearchPDF", "Falta o WebView2.")
    assert calls == [(None, "Falta o WebView2.", "SearchPDF", winsys.MB_ICONERROR)]


def test_work_area_fallback(monkeypatch):
    monkeypatch.setattr(winsys, "_work_area_raw", lambda: None)
    assert winsys.work_area() is None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_work_area_for_real():
    width, height = winsys.work_area()
    assert width > 0 and height > 0


def test_no_window_library_is_imported():
    assert "webview" not in winsys.__dict__ and "clr" not in winsys.__dict__


# -- title bar and taskbar ----------------------------------------------------------------
def test_title_bar_colors(monkeypatch):
    calls = []
    monkeypatch.setattr(winsys, "_dwm_set", lambda *args: calls.append(args))
    winsys.title_bar(5, True, "#221819", "#F6EDED")
    assert calls == [(5, 20, 1), (5, 35, 0x191822), (5, 36, 0xEDEDF6)]  # 0x00BBGGRR


def test_title_bar_and_app_id_never_raise(monkeypatch):
    def fail(*args):
        raise OSError("sem dwmapi")

    monkeypatch.setattr(winsys, "_dwm_set", fail)
    monkeypatch.setattr(winsys, "_set_app_id", fail)
    winsys.title_bar(5, False, "#FFFFFF", "#000000")
    winsys.set_app_id("SearchPDF")
