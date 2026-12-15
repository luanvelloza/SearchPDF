"""cx_Freeze configuration of the executables (005, research R8 and R14; 013, research R14).

Run by scripts/build_exe.py inside build/exe-env, an environment made only from uv.lock:

    build/exe-env/Scripts/python.exe packaging/windows/freeze.py build_exe --build-exe <dir>

The result is a folder (spdf.exe, spdf-gui.exe, python314.dll, lib/): nothing is unpacked to Temp (FR-015).
The spdf dist-info, with the spdf.ocr_engines entry points, is copied by cx_Freeze itself
(prototype T023), so no extra step is needed for the engines to be found.
"""

from pathlib import Path

from cx_Freeze import Executable, setup

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ICON = HERE.parent / "icon" / "SearchPDF.ico"

# The command line and the window: same folder, same lib/ (ADR 0015, ADR 0019).
EXECUTABLES = [
    Executable(HERE / "spdf_entry.py", base="console", target_name="spdf", icon=ICON),
    Executable(HERE / "spdf_gui_entry.py", base="gui", target_name="spdf-gui", icon=ICON),
]

BUILD_EXE = {
    # winrt: namespace packages imported only when the engine is used.
    # rich: imports its unicode tables by name (rich._unicode_data.unicode17-0-0).
    # webview, clr_loader, pythonnet: carry the WebView2 and .NET DLLs the window loads by path.
    "packages": ["spdf", "winrt", "rich", "webview", "clr_loader", "pythonnet"],
    # The screen: files that are not Python, whatever cx_Freeze does with package data.
    "include_files": [(ROOT / "src" / "spdf" / "gui" / "web", "lib/spdf/gui/web")],
    # Not in the executable: the other OCR engines, what only they or the tests need, and the
    # parts of pywebview for other systems.
    "excludes": ["rapidocr", "onnxruntime", "numpy", "tkinter", "unittest",
                 *(f"webview.platforms.{name}" for name in ("android", "cef", "cocoa", "gtk", "qt"))],
    # The Visual C++ runtime goes in the folder: no Redistributable to install.
    "include_msvcr": True,
}

setup(name="spdf", executables=EXECUTABLES, options={"build_exe": BUILD_EXE})
