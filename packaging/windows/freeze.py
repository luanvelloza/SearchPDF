"""cx_Freeze configuration of the executable (prototype, T023)."""

import multiprocessing  # noqa: F401
from pathlib import Path

from cx_Freeze import Executable, setup

HERE = Path(__file__).resolve().parent

setup(
    name="spdf",
    executables=[Executable(HERE / "spdf_entry.py", base="console", target_name="spdf")],
    options={"build_exe": {
        "packages": ["spdf", "winrt", "rich"],  # rich imports its unicode tables by name
        "excludes": ["rapidocr", "onnxruntime", "numpy", "tkinter", "unittest"],
        "include_msvcr": True,
    }},
)
