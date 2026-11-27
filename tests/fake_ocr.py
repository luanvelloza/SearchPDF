"""A fake OCR engine for unit tests (implements spdf.shared.ocr.OcrEngine)."""

from __future__ import annotations

from spdf.shared import OCR_API_VERSION, PageImage


class FakeEngine:
    name = "fake"
    api_version = OCR_API_VERSION
    max_dimension: int | None = None
    max_workers: int | None = None

    # Default text looks like a real receipt, so automatic orientation accepts it at once.
    def __init__(self, text: str = "RECIBO DE PAGAMENTO Funcionário: MARIA JOSE DA SILVA Salário base",
                 fail: bool = False,
                 ready: bool = True) -> None:
        self.text = text
        self.fail = fail
        self.ready = ready
        self.calls: list[PageImage] = []

    def check(self) -> tuple[bool, str]:
        return (True, "") if self.ready else (False, "não está pronto: motivo de teste")

    def recognize(self, image: PageImage) -> str:
        self.calls.append(image)
        if self.fail:
            raise RuntimeError("falha simulada do motor")
        return self.text


class FakeEntryPoint:
    """Mimics importlib.metadata.EntryPoint for registry tests."""

    def __init__(self, name: str, factory=None, error: Exception | None = None) -> None:
        self.name = name
        self._factory = factory
        self._error = error

    def load(self):
        if self._error is not None:
            raise self._error
        return self._factory
