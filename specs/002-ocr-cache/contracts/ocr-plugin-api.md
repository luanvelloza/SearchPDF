# Contrato: API de plugins de OCR (versão 1)

**Feature**: [spec.md](../spec.md) | **Data model**: [data-model.md](../data-model.md#contratos-de-plugin-srcspdfsharedocrpy)

Este é um contrato **público**: motores de terceiros dependem dele. Mudanças incompatíveis exigem incrementar `OCR_API_VERSION` e, depois da `1.0.0`, uma versão MAJOR do `spdf`.

## Registro

Um motor se registra como **entry point** no grupo `spdf.ocr_engines`, no `pyproject.toml` do pacote que o fornece:

```toml
[project.entry-points."spdf.ocr_engines"]
meu-motor = "meu_pacote.ocr:MeuMotor"
```

- O nome do entry point é o nome usado em `--ocr-engine`.
- O objeto referenciado é uma **classe** instanciada sem argumentos.
- A instanciação deve ser barata: imports pesados e o carregamento de modelos acontecem em `check()` ou na primeira chamada a `recognize()`.

## Interface (`from spdf.shared.ocr import OCR_API_VERSION, PageImage`)

```python
class MeuMotor:
    name = "meu-motor"            # igual ao nome do entry point
    api_version = 1               # == OCR_API_VERSION
    max_dimension = None          # maior lado aceito, em pixels, ou None
    max_workers = None            # opcional: máximo de processos simultâneos, ou None (sem limite)

    def check(self) -> tuple[bool, str]:
        """(True, "") se pronto; (False, "motivo e como resolver") se não."""

    def recognize(self, image: PageImage) -> str:
        """Texto reconhecido. Lança exceção em caso de falha (vira 'falha no OCR')."""
```

`PageImage` tem `width`, `height`, `dpi` e `rgba` (bytes RGBA contíguos).

## Garantias do núcleo

- **Uma instância por processo**, reutilizada para todas as páginas daquele processo.
- **Limite de processos respeitado:** se o motor declarar `max_workers`, o núcleo nunca roda mais processos com OCR do que isso. É útil para motores que consomem muita memória.
- **Orientação cuidada pelo núcleo:** a imagem chega já girada para a orientação em teste (`--ocr-rotate`). Com `auto`, o núcleo pode chamar `recognize` até 4 vezes para a mesma página, uma por orientação. O motor não precisa detectar a rotação.
- **Só imagens dentro do limite:** `recognize` só recebe imagens com o maior lado ≤ 10.000 px (teto global) e ≤ `max_dimension`. O núcleo reduz a escala se necessário.
- **Exceções contidas:** uma exceção em `recognize` afeta só aquela página. Uma exceção ao importar ou instanciar o motor faz ele aparecer como "com erro" no `check-ocr`, sem derrubar o programa.
- **Versão conferida:** um motor com `api_version` diferente de `OCR_API_VERSION` é recusado com uma mensagem clara.
- **O texto é guardado pelo núcleo:** o motor não precisa cuidar de cache.

## Motores embutidos

| Nome | Classe | Extra | `max_workers` |
|---|---|---|---|
| `windows` (padrão) | `spdf.extraction.ocr.engines.windows:WindowsOcrEngine` | `spdf[windows-ocr]` | sem limite |
| `rapidocr` | `spdf.extraction.ocr.engines.rapidocr:RapidOcrEngine` | `spdf[rapidocr]` | 4 |
