"""Entry script of the executable: cx_Freeze turns it into spdf.exe (research R8).

spdf.cli.main() calls multiprocessing.freeze_support() first (research R10).
"""

from spdf.cli import main

if __name__ == "__main__":
    main()
