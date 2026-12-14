"""The SearchPDF window: a second client of spdf.search, beside the command line (013).

Optional component (extra gui, constitution IV). It imports only spdf.search and spdf.shared,
and the command line never imports it (spdf gui only finds and starts this program). The window
library (webview) is imported only in spdf.gui.app. See specs/013-gui and ADR 0019.
"""

import multiprocessing


def main() -> int:
    """Entry point of the spdf-gui program (provisional until T029)."""
    multiprocessing.freeze_support()
    return 0
