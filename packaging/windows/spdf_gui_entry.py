"""Entry script of the window: cx_Freeze turns it into spdf-gui.exe (013, research R14).

spdf.gui.main() calls multiprocessing.freeze_support() first: the worker processes of a run and
of the page preview start through this same executable (005 R10).
"""

import sys

from spdf.gui import main

if __name__ == "__main__":
    sys.exit(main())
