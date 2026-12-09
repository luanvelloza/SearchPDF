"""cx_Freeze configuration of the executable (005, research R8 and R14).

Run by scripts/build_exe.py inside build/exe-env, an environment made only from uv.lock:

    build/exe-env/Scripts/python.exe packaging/windows/freeze.py build_exe --build-exe <dir>

The result is a folder (spdf.exe, python314.dll, lib/): nothing is unpacked to Temp (FR-015).
The spdf dist-info, with the spdf.ocr_engines entry points, is copied by cx_Freeze itself
(prototype T023), so no extra step is needed for the engines to be found.
"""

from pathlib import Path

from cx_Freeze import Executable, setup

HERE = Path(__file__).resolve().parent

# One item today. The window app (013) adds Executable(..., base="gui", target_name="spdf-gui")
# here: same folder, same lib/ (ADR 0015).
EXECUTABLES = [
    Executable(HERE / "spdf_entry.py", base="console", target_name="spdf"),
]

BUILD_EXE = {
    # winrt: namespace packages imported only when the engine is used.
    # rich: imports its unicode tables by name (rich._unicode_data.unicode17-0-0).
    "packages": ["spdf", "winrt", "rich"],
    # Not in the executable: the other OCR engines and what only they or the tests need.
    "excludes": ["rapidocr", "onnxruntime", "numpy", "tkinter", "unittest"],
    # The Visual C++ runtime goes in the folder: no Redistributable to install.
    "include_msvcr": True,
}

setup(name="spdf", executables=EXECUTABLES, options={"build_exe": BUILD_EXE})
