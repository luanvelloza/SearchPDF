"""Windows OCR engine (default). Uses the OCR built into Windows via WinRT (research R2)."""

from __future__ import annotations

import asyncio

from spdf.shared import OCR_API_VERSION, PageImage

INSTALL_HINT = 'não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).'
LANGUAGE_HINT = (
    "não está pronto: falta o idioma Português (Brasil) para OCR no Windows. Instale em "
    "Configurações → Hora e idioma → Idioma e região → Português (Brasil) → Opções de idioma "
    "→ Reconhecimento óptico de caracteres (ou, como administrador: Add-WindowsCapability "
    "-Online -Name \"Language.OCR~~~pt-BR~0.0.1.0\"). Ou use --ocr-engine rapidocr."
)


def _available_languages() -> list[str]:
    from winrt.windows.media.ocr import OcrEngine

    return [lang.language_tag for lang in OcrEngine.available_recognizer_languages]


def _portuguese(tags: list[str]) -> str | None:
    for preferred in ("pt-BR", "pt-PT"):
        if preferred in tags:
            return preferred
    return next((t for t in tags if t.lower().startswith("pt")), None)


class WindowsOcrEngine:
    name = "windows"
    api_version = OCR_API_VERSION
    max_dimension = 10_000  # OcrEngine.max_image_dimension
    max_workers = None      # negligible memory: no limit

    def __init__(self) -> None:
        self._engine = None

    def check(self) -> tuple[bool, str]:
        try:
            import winrt.windows.graphics.imaging  # noqa: F401
            import winrt.windows.media.ocr  # noqa: F401
            import winrt.windows.storage.streams  # noqa: F401
        except ImportError:
            return False, INSTALL_HINT
        try:
            tags = _available_languages()
        except Exception as exc:  # noqa: BLE001
            return False, f"não está pronto: OCR do Windows indisponível ({exc})."
        if _portuguese(tags) is None:
            return False, LANGUAGE_HINT
        return True, ""

    def _ocr_engine(self):
        if self._engine is None:
            ready, reason = self.check()
            if not ready:
                raise RuntimeError(f"motor windows {reason}")
            from winrt.windows.globalization import Language
            from winrt.windows.media.ocr import OcrEngine

            self._engine = OcrEngine.try_create_from_language(Language(_portuguese(_available_languages())))
            if self._engine is None:
                raise RuntimeError("não foi possível criar o OCR do Windows para português")
        return self._engine

    def recognize(self, image: PageImage) -> str:
        from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.storage.streams import DataWriter

        engine = self._ocr_engine()
        writer = DataWriter()
        writer.write_bytes(image.rgba)
        bitmap = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.RGBA8, image.width, image.height,
            BitmapAlphaMode.PREMULTIPLIED,
        )

        async def _recognize():
            return await engine.recognize_async(bitmap)

        result = asyncio.run(_recognize())
        return "\n".join(line.text for line in result.lines)
