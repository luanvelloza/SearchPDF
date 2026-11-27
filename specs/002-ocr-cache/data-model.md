# Data Model: OCR opcional com motores plugáveis e cache

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Research**: [research.md](research.md)

Este documento estende o [data-model da 001](../001-extract-pages/data-model.md). Só as mudanças e os contratos novos estão descritos aqui. Todos os dataclasses continuam `frozen=True, slots=True`, em `src/spdf/shared/`.

---

## ExtractOptions (campos novos)

| Campo | Tipo | Origem | Regra |
|---|---|---|---|
| `ocr` | `bool` | `--ocr` | padrão `False` |
| `ocr_engine` | `str \| None` | `--ocr-engine` | `None` = padrão (`windows`). Exige `ocr=True` |
| `ocr_min_chars` | `int` | `--ocr-min-chars` | ≥ 0; padrão 50. A opção exige `ocr=True` |
| `ocr_dpi` | `int` | `--ocr-dpi` | 72 a 600; padrão 300. A opção exige `ocr=True` |
| `ocr_force` | `bool` | `--ocr-force` | exige `ocr=True` |
| `use_cache` | `bool` | `--no-cache` | padrão `True`. Se `False`, não lê o cache, mas grava. A opção exige `ocr=True` |
| `ocr_rotate` | `str` | `--ocr-rotate` | `auto` (padrão), `cw`, `ccw`, `180` ou `none`: como o conteúdo aparece girado na folha. A opção exige `ocr=True` ([research R15](research.md#r15-orientação-do-conteúdo-ajuste-após-o-teste-de-aprovação-real)) |

Com `ocr=True`, o número efetivo de processos é `min(workers, motor.max_workers)` quando o motor declara limite (`rapidocr` = 4), ou `workers` quando não declara (`windows`) ([research R8](research.md#r8-paralelismo-e-memória-com-ocr)).

---

## TextSource (valor novo)

| Valor | Significado |
|---|---|
| `LAYER` | camada de texto do PDF (como na 001) |
| `OCR` | texto reconhecido por um motor de OCR |

Uma página que passou pelo OCR gera **dois** `PageText` com o mesmo `page_number`: o da camada (pode ser vazio) e o do OCR (`source=OCR`). O matcher testa os dois; a página entra uma vez (FR-004).

---

## Match (campo novo)

| Campo | Tipo | Regra |
|---|---|---|
| `via_ocr` | `bool` | `True` se o termo foi encontrado **só** no texto do OCR (se também estava na camada, `False`) |

---

## FileResult (campos novos)

| Campo | Tipo | Descrição |
|---|---|---|
| `pages_ocr` | `int` | Páginas que precisaram de OCR (reconhecidas agora ou reaproveitadas) |
| `pages_ocr_cached` | `int` | Destas, quantas vieram do cache |
| `ocr_failures` | `tuple[OcrPageFailure, ...]` | Páginas em que o OCR falhou |

`pages_without_text` mantém o significado da 001: páginas sem texto na camada. Com `--ocr`, essas páginas também entram em `pages_ocr`.

---

## OcrPageFailure (novo)

| Campo | Tipo | Descrição |
|---|---|---|
| `relative_path` | `PurePath` | Arquivo |
| `page_number` | `int` | Página (base 1) |
| `detail` | `str` | Mensagem curta do motor |

Uma falha de página **não** descarta as demais páginas do arquivo (spec, casos de borda).

---

## FailureReason (valor novo)

| Valor | Texto | Quando |
|---|---|---|
| `OCR_ERROR` | falha no OCR | usado nas linhas do relatório de páginas com `OcrPageFailure` |

---

## RunReport (campos novos)

| Campo | Tipo | Descrição |
|---|---|---|
| `pages_ocr` | `int` | Soma de `FileResult.pages_ocr` |
| `pages_ocr_cached` | `int` | Soma de `FileResult.pages_ocr_cached` |
| `ocr_failures` | `tuple[OcrPageFailure, ...]` | Todas, ordenadas por caminho e página |
| `ocr_engine` | `str \| None` | Motor usado na execução (`None` sem `--ocr`) |

**Código de saída** (estende a 001): `3` se houver `failures`, **`ocr_failures`** ou interrupção; caso contrário, `0` se houver matches e `1` se não houver.

---

## Contratos de plugin (`src/spdf/shared/ocr.py`)

Ver [contracts/ocr-plugin-api.md](contracts/ocr-plugin-api.md).

### PageImage

| Campo | Tipo | Regra |
|---|---|---|
| `width`, `height` | `int` | pixels, > 0; o maior lado é ≤ 10.000 e ≤ `OcrEngine.max_dimension` |
| `dpi` | `int` | resolução usada na renderização |
| `rgba` | `bytes` | `width × height × 4` bytes, linhas contíguas, ordem R, G, B, A |

### EngineStatus

| Campo | Tipo | Descrição |
|---|---|---|
| `name` | `str` | Nome do motor (`rapidocr`, `windows`, ...) |
| `ready` | `bool` | Pronto para uso |
| `reason` | `str` | Se não estiver pronto, o motivo e como resolver |
| `is_default` | `bool` | É o motor padrão |
| `api_version` | `int \| None` | Versão da API que o motor implementa (`None` se não carregou) |

### OcrEngine (protocolo)

| Membro | Descrição |
|---|---|
| `name: str` | Nome único, usado em `--ocr-engine` |
| `api_version: int` | Deve ser igual a `OCR_API_VERSION` (1) |
| `max_dimension: int \| None` | Maior lado aceito, em pixels (`None` = sem limite) |
| `max_workers: int \| None` | Opcional. Máximo de processos simultâneos com este motor (`None` ou ausente = sem limite) |
| `check() -> tuple[bool, str]` | Pronto? Se não, o motivo e a instrução |
| `recognize(image: PageImage) -> str` | Texto reconhecido; lança exceção em caso de falha |

---

## OcrCacheEntry (tabela SQLite `ocr_text`)

| Coluna | Tipo | Regra |
|---|---|---|
| `path` | TEXT | Caminho absoluto com `normcase`; parte da chave |
| `page` | INTEGER | Base 1; parte da chave |
| `engine` | TEXT | Nome do motor; parte da chave |
| `size` | INTEGER | Tamanho do arquivo, para conferir a validade |
| `mtime_ns` | INTEGER | Data de modificação do arquivo, para conferir a validade |
| `dpi` | INTEGER | Resolução, para conferir a validade |
| `rotate` | TEXT | Opção de giro pedida (`ExtractOptions.ocr_rotate`), para conferir a validade |
| `text` | TEXT | Texto reconhecido |
| `bytes` | INTEGER | Tamanho do texto em UTF-8, usado para o teto |
| `last_used` | REAL | Último uso (epoch), usado para o descarte |

- **Chave primária:** `(path, page, engine)`. Há no máximo uma entrada por combinação, e a gravação **substitui** a anterior (FR-015).
- **Validade:** a entrada vale se `size`, `mtime_ns`, `dpi` e `rotate` forem iguais aos atuais. Senão, o OCR é refeito e a entrada substituída.
- **Versão do esquema:** `PRAGMA user_version = 2`. Um banco de versão anterior é recriado vazio.
- **Teto:** 1 GiB de tamanho do arquivo (banco + WAL). Ao passar dele, as entradas de menor `last_used` são apagadas, e rodam o checkpoint do WAL e o `VACUUM`, repetindo até que o tamanho do arquivo fique em ≤ 90% do teto ([research R7](research.md#r7-cache)).

### CacheStats

| Campo | Tipo | Descrição |
|---|---|---|
| `path` | `Path` | Arquivo do banco |
| `size_bytes` | `int` | Espaço em disco (banco + WAL) |
| `pages` | `int` | Número de entradas |
| `limit_bytes` | `int` | Teto (1 GiB) |
