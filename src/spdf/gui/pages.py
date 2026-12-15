"""The preview process: draws the pages the person looks at (013 research R8).

PDFium does not accept two threads (ADR 0009), and a run may be using it in the process of the
window; so the pages are drawn in another process, opened in the background and kept while the
window is open. A PDF that brings PDFium down takes only this process, reopened by the next
request. The image goes from memory to the screen: nothing is written to disk.
"""

from __future__ import annotations

import base64
import io
import multiprocessing
import signal
import threading
import traceback
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

QUALITY = 85
MIN_WIDTH, MAX_WIDTH = 200, 4096
TIMEOUT = 60.0  # seconds for one page, with a download from the cloud; then the process is closed


class ViewerError(Exception):
    """An unexpected error of the preview process, with its own traceback as the message."""


def _draw(request: dict[str, Any]) -> dict[str, Any]:
    """PageViewRequest -> PageViewResult (data-model), in the preview process."""
    from PIL import Image

    from spdf.search.page_view import Highlight, PageUnreadable, page_view
    from spdf.shared import MatchMode

    rule = request["highlight"]
    highlight = Highlight(rule["term"], MatchMode(rule["mode"]), rule.get("threshold")) \
        if rule else None
    try:
        view = page_view(Path(request["path"]), request["page"], request["width_px"], highlight)
    except FileNotFoundError:
        return {"status": "missing"}
    except PageUnreadable:
        return {"status": "unreadable"}
    out = io.BytesIO()
    Image.frombytes("RGB", (view.width, view.height), view.rgb).save(out, "JPEG",
                                                                      quality=QUALITY)
    return {
        "status": "ok",
        "image": "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii"),
        "width": view.width,
        "height": view.height,
        "page_count": view.page_count,
        "highlights": [list(box) for box in view.highlights],
        "highlight_status": view.highlight_status,
    }


def serve(connection: Connection) -> None:
    """The loop of the preview process: one request at a time, until the window closes."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    import PIL.JpegImagePlugin  # noqa: F401 - loaded now, not with the first page (SC-013)

    import spdf.search.page_view  # noqa: F401

    while True:
        try:
            request = connection.recv()
        except (EOFError, OSError):
            return
        try:
            answer: Any = _draw(request)
        except Exception:  # noqa: BLE001 - reported by the window, with a record (FR-028)
            answer = traceback.format_exc()
        try:
            connection.send(answer)
        except OSError:
            return


class PageViewer:
    """The window's side of the preview process."""

    def __init__(self, target=serve, timeout: float = TIMEOUT) -> None:
        self._target = target
        self._timeout = timeout
        self._talk = threading.Lock()  # one conversation at a time
        self._latest = 0
        self._closed = False
        self._process: Any = None
        self._connection: Connection | None = None

    def open(self) -> None:
        """Open the process, if it is not open (called in the background after ready())."""
        with self._talk:
            self._ensure()

    def _ensure(self) -> Connection:
        if self._closed:
            raise ViewerError("a janela está fechando")
        if self._connection is None or not self._process.is_alive():
            self._drop()
            context = multiprocessing.get_context("spawn")
            self._connection, theirs = context.Pipe()
            self._process = context.Process(target=self._target, args=(theirs,),
                                            name="spdf-gui-view", daemon=True)
            self._process.start()
            theirs.close()
        assert self._connection is not None
        return self._connection

    def _drop(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
        if self._process is not None:
            self._process.kill()
            self._process.join(5)
            self._process = None

    def view(self, request: dict[str, Any]) -> dict[str, Any]:
        """Ask for a page. Only the most recent ``request_id`` counts: an older one still
        waiting, or already drawn, comes back as ``stale`` without the image."""
        wanted = request["request_id"]
        self._latest = max(self._latest, wanted)
        with self._talk:
            if wanted < self._latest:
                return {"status": "stale"}
            answer = self._ask(request)
        if isinstance(answer, str):
            raise ViewerError(answer)
        return answer if wanted >= self._latest else {"status": "stale"}

    def _ask(self, request: dict[str, Any]) -> Any:
        """The answer of the process; one that died is opened again, once (a page that brings
        it down twice cannot be shown)."""
        for _ in range(2):
            connection = self._ensure()
            try:
                connection.send(request)
                if not connection.poll(self._timeout):
                    self._drop()
                    break
                return connection.recv()
            except (EOFError, OSError):
                self._drop()
        return {"status": "unreadable"}

    def close(self) -> None:
        """Close the process with the window, without waiting for a page being drawn."""
        self._closed = True
        process = self._process
        if process is not None:
            process.kill()
