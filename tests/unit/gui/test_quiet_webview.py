"""The quiet WebView2 of 014 R9 without opening a window: the real one is in test_exe."""

from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

from spdf.gui import app, winsys


class _Settings:
    IsReputationCheckingRequired = True
    IsGeneralAutofillEnabled = True
    IsPasswordAutosaveEnabled = True


def test_a_failed_patch_leaves_pywebview_as_it_was(monkeypatch):
    broken = ModuleType("webview.platforms.edgechromium")  # no WebView2, no EdgeChrome
    monkeypatch.setitem(sys.modules, "webview.platforms.edgechromium", broken)
    quiet = app._Quiet()
    assert quiet.install() is False
    assert quiet.errors and quiet.errors[0].startswith("install:")
    assert not hasattr(broken, "WebView2")


def test_the_three_settings_are_turned_off_and_read_back():
    core = SimpleNamespace(Settings=_Settings(), BrowserProcessId=4321)
    quiet = app._Quiet()
    quiet.settle(core)
    assert quiet.settings == {"smartscreen": False, "autofill": False,
                              "password_autosave": False}
    assert quiet.browser_pid == 4321


def test_settings_that_fail_do_not_stop_the_window():
    quiet = app._Quiet()
    quiet.settle(SimpleNamespace())  # no Settings
    assert quiet.settings["smartscreen"] is None
    assert quiet.errors[0].startswith("settings:")


def test_the_report_looks_at_the_browser_process(monkeypatch):
    seen = []
    monkeypatch.setattr(winsys, "command_line",
                        lambda pid: seen.append(pid) or f"msedgewebview2.exe {app.CRASH_FLAG}")
    quiet = app._Quiet()
    quiet.settle(SimpleNamespace(Settings=_Settings(), BrowserProcessId=77))
    quiet.environment = "custom"
    assert quiet.report() == {"smartscreen": False, "autofill": False,
                              "password_autosave": False, "environment": "custom",
                              "crash_reporting_off": True, "errors": []}
    assert seen == [77]


def test_without_the_flag_the_report_says_so(monkeypatch):
    monkeypatch.setattr(winsys, "command_line", lambda pid: "msedgewebview2.exe --type=x")
    quiet = app._Quiet()
    quiet.browser_pid = 5
    assert quiet.report()["crash_reporting_off"] is False


def test_without_a_browser_process_nothing_is_claimed():
    assert app._Quiet().report()["crash_reporting_off"] is None


def test_the_patch_is_made_once_per_process(monkeypatch):
    made = []
    monkeypatch.setattr(app, "_QUIET", [])
    monkeypatch.setattr(app._Quiet, "install", lambda self: made.append(self) or True)
    first = app.quiet_webview()
    assert app.quiet_webview() is first
    assert made == [first]


def test_command_line_of_a_process_that_is_not_there():
    assert winsys.command_line(0) is None
