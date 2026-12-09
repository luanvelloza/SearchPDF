"""Entry script of the executable: cx_Freeze turns it into spdf.exe (research R8)."""

import multiprocessing

from spdf.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()  # provisional (T023 prototype); moves into main() in T032
    main()
