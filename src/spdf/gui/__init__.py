"""SearchPDF, the window app (specs/013-gui).

spdf-gui runs main(). It imports nothing heavy here: the window opens first and the search
is loaded behind it (research R15). The CLI never imports this package (research R18).
"""

from __future__ import annotations

import multiprocessing
import os

MISSING_RUNTIME = (
    "Falta o Microsoft Edge WebView2 Runtime, que o SearchPDF usa para desenhar a janela.\n\n"
    "Ele vem no Windows 11 e nas atualizações do Windows 10. Para instalar, procure "
    "\"WebView2 Runtime\" no site da Microsoft (developer.microsoft.com/microsoft-edge/webview2) "
    "e baixe o \"Evergreen Bootstrapper\".\n\n"
    "Enquanto isso, a linha de comando spdf continua funcionando."
)
OPEN_FAILED = "O SearchPDF não conseguiu abrir a janela."


def main() -> int:
    """Open the window; 0 when it closes, 1 if it cannot open (contracts/cli.md §2)."""
    multiprocessing.freeze_support()
    from spdf.gui import winsys
    from spdf.gui.records import Records
    from spdf.gui.store import WindowStore

    if winsys.webview2_version() is None:
        winsys.message_box("SearchPDF", MISSING_RUNTIME)
        return 1
    store = WindowStore()
    records = Records(store)
    records.prune()
    try:
        from spdf.gui.app import run

        return run(store, smoke=os.environ.get("SPDF_GUI_SMOKE") or None)
    except Exception as exc:
        details = records.error("abrir a janela", exc)
        text = OPEN_FAILED
        if details is not None:
            text += f"\n\nOs detalhes do erro estão em:\n{details}"
        winsys.message_box("SearchPDF", text)
        return 1
