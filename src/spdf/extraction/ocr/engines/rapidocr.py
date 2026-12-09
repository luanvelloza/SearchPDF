"""RapidOCR engine (alternative for hard scans). Models ship inside the package: offline
(research R1). Heavy imports happen only when the engine is used."""

from __future__ import annotations

import logging
import os

from spdf.shared import OCR_API_VERSION, PageImage

INSTALL_HINT = 'não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).'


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

            # Without a limit, each process uses every core and up to 4 processes fight for the
            # CPU (measured: 2.55 -> 1.45 s/page with 3 threads, even in a single process).
            threads = max(1, (os.cpu_count() or 4) // (self.max_workers or 1))
            self._engine = RapidOCR(params={
                "EngineConfig.onnxruntime.intra_op_num_threads": threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            })
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)  # keep the console clean
        return self._engine

    def recognize(self, image: PageImage) -> str:
        import numpy as np

        engine = self._ocr()
        rgba = np.frombuffer(image.rgba, dtype=np.uint8).reshape(image.height, image.width, 4)
        result = engine(np.ascontiguousarray(rgba[:, :, :3]))
        return "\n".join(result.txts or ())
