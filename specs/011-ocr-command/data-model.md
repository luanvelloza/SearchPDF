# Data Model: Comando `spdf ocr`

**Feature**: [spec.md](spec.md) | **Research**: [research.md](research.md)

Todos os contratos novos ficam em `spdf.shared` (o `search` e o `report` os usam), exceto onde
indicado. Os tipos existentes não mudam de forma, salvo o `CacheStats`.

## `shared` (contratos)

### `EngineUsage` (novo)

| Campo | Tipo | Observação |
|---|---|---|
| `engine` | `str` | Nome do motor gravado no cache (instalado ou não, FR-004) |
| `pages` | `int` | Páginas guardadas desse motor |
| `text_bytes` | `int` | Soma dos textos desse motor |
| `approx_bytes` | `int` | `text_bytes` × (espaço do arquivo ÷ soma de todos os textos); mostrado com "≈" (R9) |

### `CacheStats` (alterado)

| Campo | Tipo | Observação |
|---|---|---|
| `path`, `size_bytes`, `pages`, `limit_bytes` | — | Como hoje |
| `engines` | `tuple[EngineUsage, ...]` | **Novo.** Um por motor com texto, em ordem de nome; vazio sem cache |

### `ClearResult` (novo)

| Campo | Tipo | Observação |
|---|---|---|
| `engine` | `str \| None` | `None` = tudo (`ocr clear`); senão o motor (`--ocr-engine`) |
| `pages` | `int` | Páginas apagadas (0 = nada guardado desse motor) |
| `freed_bytes` | `int` | Espaço do arquivo antes − depois |
| `compacted` | `bool` | `False` se o cache estava em uso e não pôde ser compactado (R10, R11): código 1 |

### `FillOptions` (novo)

Mesmos nomes e padrões do `ExtractOptions` para os campos comuns (R13); um teste confere.

| Campo | Tipo | Padrão | Observação |
|---|---|---|---|
| `input_dir` | `Path` | — | `-i` (padrão: pasta atual) |
| `recursive`, `include`, `exclude`, `skip_cloud` | — | como no `extract` | Origem |
| `workers`, `verbosity`, `log_file` | — | como no `extract` | Execução |
| `ocr` | `bool` | `True` | Sempre ligado no `fill` |
| `ocr_engine`, `ocr_engine_source` | — | como no `extract` | Motor da opção ou da configuração (FR-019) |
| `ocr_min_chars`, `ocr_dpi`, `ocr_force`, `use_cache`, `ocr_rotate` | — | como no `extract` | `use_cache=False` com `--no-cache` (FR-013) |
| `ocr_cache_limit` | `int` | `1 << 30` | `ocr.cache_max` em vigor |
| `ocr_source` | `str \| None` | `"fill"` | Só para o log (o resumo não mostra "OCR ligado pela configuração") |
| `config_warnings` | `tuple[str, ...]` | `()` | Como no `extract` |
| `dry_run` | `bool` | `False` | FR-013a |

### `SurveyResult` (novo, devolvido pelo worker do levantamento)

| Campo | Tipo | Observação |
|---|---|---|
| `file` | `PdfFile` | |
| `pages_total` | `int` | Páginas do PDF |
| `to_read` | `tuple[int, ...]` | Páginas que passarão pelo OCR, em ordem (inclui as guardadas com `--no-cache`) |
| `stored` | `int` | Páginas que precisam de OCR e já estão guardadas (puladas; com `--no-cache`, contadas também em `to_read`) |
| `not_needed` | `int` | Páginas com texto suficiente (sem OCR) |
| `failure` | `FileFailure \| None` | PDF com senha, corrompido, ilegível: não verificado (código 3) |

### `FillTask` (novo, enviado ao worker do preenchimento e da amostra)

| Campo | Tipo | Observação |
|---|---|---|
| `file` | `PdfFile` | |
| `pages` | `tuple[int, ...]` | Páginas a ler nesta tarefa (≥ 1) |

### `FillFileResult` (novo)

| Campo | Tipo | Observação |
|---|---|---|
| `file` | `PdfFile` | |
| `pages_done` | `int` | Páginas que passaram pelo OCR agora e foram guardadas |
| `pages_stored` | `int` | Páginas que outra execução guardou no meio do caminho (cache consultado antes do OCR, R3) |
| `ocr_seconds` | `float` | Tempo só do OCR, somado (R6) |
| `text_bytes` | `int` | Soma dos textos guardados agora |
| `ocr_failures` | `tuple[OcrPageFailure, ...]` | Páginas que falharam (nada guardado) |
| `failure` | `FileFailure \| None` | O PDF não pôde ser aberto desta vez |

### `FillEstimate` (novo)

| Campo | Tipo | Observação |
|---|---|---|
| `files` | `int` | PDFs verificados no levantamento |
| `pages_total` | `int` | Páginas desses PDFs |
| `pages_to_read` | `int` | Páginas que passarão pelo OCR |
| `pages_stored` | `int` | Já guardadas (puladas) |
| `pages_redo` | `int` | Guardadas que serão refeitas (`--no-cache`) |
| `pages_not_needed` | `int` | Sem necessidade de OCR |
| `bytes_estimated` | `int` | R4 |
| `limit_bytes` | `int` | Teto em vigor |
| `usage_bytes` | `int` | Uso do cache antes do `fill` |
| `fits` | `bool` | `bytes_estimated` ≤ 90% do teto (R5); `False` → código 2 |
| `bytes_to_evict` | `int` | Texto antigo que vai sair (0 se nada); aviso (R5) |
| `sample_pages` | `int` | Páginas da amostra (0 sem páginas para ler) |
| `seconds_per_page` | `float \| None` | Média medida na amostra |
| `seconds_estimated` | `float \| None` | Tempo estimado para as páginas restantes (R6) |

Regras: `pages_to_read + pages_stored + pages_not_needed = pages_total` sem `--no-cache`; com
`--no-cache`, `pages_redo ⊂ pages_to_read` e `pages_stored = 0`.

### `FillReport` (novo)

| Campo | Tipo | Observação |
|---|---|---|
| `estimate` | `FillEstimate \| None` | `None` se nenhum PDF foi encontrado; interrompido no levantamento, com o que foi levantado até ali |
| `files_found` | `int` | PDFs encontrados na descoberta |
| `cloud_files`, `cloud_bytes` | `int` | Como no `RunReport` |
| `pages_done` | `int` | Passaram pelo OCR e foram guardadas (amostra + preenchimento) |
| `pages_stored` | `int` | Já estavam guardadas (levantamento + no meio do caminho) |
| `ocr_failures` | `tuple[OcrPageFailure, ...]` | |
| `failures` | `tuple[FileFailure, ...]` | Não verificados (senha, corrompido, nuvem pulada, interrompido) |
| `interrupted` | `bool` | Ctrl+C |
| `dry_run` | `bool` | Parou depois da amostra |
| `cache_after` | `CacheStats` | Uso do cache no fim, com os motores |
| `evicted_from_run` | `int` | Páginas deste `fill` que o descarte do fim tirou (R5) |
| `elapsed` | `timedelta` | |

`exit_code()`: 1 se `files_found == 0`; 3 se houver `failures`, `ocr_failures` ou `interrupted`;
senão 0. (Código 2 é da CLI: opções, motor, teto.)

## `extraction`

### `needs_ocr(page, layer_text, settings) -> bool` (extraído de `OcrContext.needs_ocr`)

Mesma regra; o método passa a chamar a função (R2).

### `OcrCache` (alterado)

| Método | Observação |
|---|---|
| `stored_pages(pdf_file, engine, dpi, rotate) -> set[int]` | **Novo.** Mesma validade do `get`, sem tocar `last_used` (R2) |
| `average_page_bytes(engine) -> tuple[int, int]` | **Novo.** (média, quantidade) do motor, para a estimativa (R4) |
| `text_bytes() -> int` | **Novo.** Soma de todos os textos (fator do arquivo, R4 e R9) |
| `stats(limit) -> CacheStats` | Agora com `engines` (R9) |
| `clear_engine(engine) -> ClearResult` | **Novo.** Apaga um motor e compacta (R10) |
| `clear() -> ClearResult` | Antes devolvia `int`; agora cai na limpeza por linhas se o arquivo estiver em uso (R11) |
| `count_since(timestamp) -> int` | **Novo.** Linhas com `last_used` ≥ o início do `fill`; contadas antes e depois do descarte do fim dão `evicted_from_run` (R5) |

## `search`

| Nome | Onde | Observação |
|---|---|---|
| `run_fill(options) -> FillReport` | `fill_pipeline.py` (novo) | R1 |
| `FillCapacityError` | `fill_pipeline.py` | Teto (R5): mensagem pronta; a CLI sai com 2 |
| `survey_file`, `fill_file` | `worker.py` | R2, R3 |
| `ocr_status` | `ocr_admin.py` | Agora com o uso por motor |
| `clear_ocr_cache(engine=None) -> ClearResult` | `ocr_admin.py` | R10, R11 |
| `clearable_engine_names() -> list[str]` | `ocr_admin.py` | Instalados ∪ com texto guardado (R10) |
| `estimate_volume`, `estimate_time`, `sample_tasks` | `fill_pipeline.py` | Funções puras, testadas sozinhas (R4–R6) |

## `report`

| Nome | Observação |
|---|---|
| `FillConsole` (novo, `report/fill_console.py`) | Barra do levantamento (a de hoje), linhas da estimativa, barra por página do preenchimento, resumo (contrato [cli-ocr.md](contracts/cli-ocr.md)) |

## `shared/formatting.py`

| Nome | Observação |
|---|---|
| `format_duration(seconds) -> str` | "menos de 1 min", "cerca de 25 min", "cerca de 3 h 10 min" |
