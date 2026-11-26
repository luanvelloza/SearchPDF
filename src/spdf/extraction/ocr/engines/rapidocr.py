"""RapidOCR engine (alternative for hard scans). Models ship inside the package: offline
(research R1). Heavy imports happen only when the engine is used."""

from __future__ import annotations

import logging

from spdf.shared import OCR_API_VERSION, PageImage

INSTALL_HINT = "não está instalado. Instale com: pip install spdf[rapidocr]"


class RapidOcrEngine:
    name = "rapidocr"
    api_version = OCR_API_VERSION
    max_dimension = None  # the global 10,000 px cap still applies
    max_workers = 4       # ~320 MB per process (research R8)

    def __init__(self) -> None:
        self._engine = None

    def check(self) -> tuple[bool, str]:
        try:
            import numpy  # noqa: F401
            import rapidocr  # noqa: F401
        except ImportError:
            return False, INSTALL_HINT
        return True, ""

    def _ocr(self):
        if self._engine is None:
            ready, reason = self.check()
            if not ready:
                raise RuntimeError(f"motor rapidocr {reason}")
            from rapidocr import RapidOCR

            self._engine = RapidOCR()
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)  # keep the console clean
        return self._engine

    def recognize(self, image: PageImage) -> str:
        import numpy as np

        engine = self._ocr()
        rgba = np.frombuffer(image.rgba, dtype=np.uint8).reshape(image.height, image.width, 4)
        result = engine(np.ascontiguousarray(rgba[:, :, :3]))
        return "\n".join(result.txts or ())
