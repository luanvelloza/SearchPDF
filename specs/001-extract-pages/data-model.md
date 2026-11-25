# Data Model: Extrair páginas por termo (`spdf extract`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Research**: [research.md](research.md)

Os dados que passam pelos *pipes* do pipeline ([ARQUITETURA §5](../../docs/ARQUITETURA.md#5-contratos-o-que-passa-pelos-pipes)). Todos são **imutáveis** (dataclasses `frozen`, com `slots`) e ficam em `src/spdf/shared/contracts.py`. Nada aqui é persistido além do `relatorio.csv` e dos PDFs gerados.

```
ExtractOptions ──► discovery ──► PdfFile ──► [worker: extraction + matching] ──► FileResult
                                                                                    │
                                     (coletados e ordenados por caminho de origem)  │
                                     export ◄── Match ◄─────────────────────────────┤
                                       │                                            │
                                  ExportResult ──► report ◄── FileFailure ◄─────────┘
                                                     │
                                                 RunReport ──► código de saída
```

---

## ExtractOptions

Configuração validada de uma execução de `spdf extract`. É montada pelo `cli` e repassada pelo `search` a cada filtro: cada filtro recebe só a parte que lhe interessa.

| Campo | Tipo | Origem | Regra de validação |
|---|---|---|---|
| `target` | `str` | `--target` | Exatamente 1 ocorrência; não vazio após `strip()` (FR-004) |
| `mode` | `MatchMode` | `--exact` / `--regex` | `NORMALIZED` (padrão), `EXACT` ou `REGEX`; `--exact` e `--regex` juntos são erro (FR-016) |
| `input_dir` | `Path` | `--input` (padrão: diretório atual) | Limpo de aspas finais, resolvido, deve existir e ser pasta |
| `output_dir` | `Path` | `--output` (padrão: diretório atual) | Limpo e resolvido; **fora** de `input_dir` (FR-006) |
| `recursive` | `bool` | `--no-recursive` | padrão `True` |
| `include` | `tuple[str, ...]` | `--include` (repetível) | padrões `fnmatch` |
| `exclude` | `tuple[str, ...]` | `--exclude` (repetível) | padrões `fnmatch` |
| `skip_cloud` | `bool` | `--skip-cloud` | padrão `False` |
| `per_page` | `bool` | `--per-page` | — |
| `write_report` | `bool` | `--no-report` | padrão `True` |
| `dry_run` | `bool` | `--dry-run` | — |
| `workers` | `int` | `--workers` | ≥ 1; padrão `os.cpu_count()` |
| `verbosity` | `Verbosity` | `--quiet` / `--verbose` | `QUIET`, `NORMAL` (padrão), `VERBOSE`; os dois juntos são erro |
| `log_file` | `Path \| None` | `--log` | Se informado, **fora** de `input_dir` |
| `started_at` | `datetime` | relógio | Usado no nome da pasta da execução |

`MatchMode.REGEX` exige que `target` compile como expressão regular; se não compilar, é erro de uso (código 2).

---

## PdfFile

Um PDF descoberto na entrada. É produzido por `discovery`.

| Campo | Tipo | Descrição |
|---|---|---|
| `path` | `Path` | Caminho absoluto (forma estendida `\\?\` aplicada só na E/S) |
| `relative_path` | `PurePath` | Caminho relativo a `input_dir`. Usado nos filtros, no relatório e na ordenação que define a numeração ` (2)` dos nomes repetidos |
| `size` | `int` | Tamanho lógico em bytes (vale também para arquivos só na nuvem) |
| `cloud_only` | `bool` | `True` se os atributos indicam arquivo só na nuvem (research R5) |

**Regras:**
- Só arquivos com extensão `.pdf`, sem diferenciar maiúsculas e minúsculas.
- Nunca é produzido a partir de um link ou junção.
- Sempre fica dentro de `input_dir`.

---

## PageText

O texto de uma página. É produzido por `extraction` dentro do worker e **não sai do worker** (só os `Match`es saem).

| Campo | Tipo | Descrição |
|---|---|---|
| `page_number` | `int` | Base 1 |
| `text` | `str` | Texto da camada de texto; `""` se a página não tem texto |
| `source` | `TextSource` | `LAYER` na 001; `OCR` chega na 002 |

**Regra:** uma página é considerada **sem texto** se `text.strip() == ""` e é contada em `FileResult.pages_without_text`. Na 002 esse critério ganha `--ocr-min-chars`.

---

## Match

Uma página que contém o termo. É produzido por `matching`.

| Campo | Tipo | Descrição |
|---|---|---|
| `page_number` | `int` | Base 1 |
| `snippet` | `str` | Trecho encontrado, como aparece no PDF (research R8), com espaços colapsados e cortado em 120 caracteres |

**Regras:**
- No máximo um `Match` por página.
- Campos previstos para etapas futuras, **não** incluídos na 001 (Princípio VII): `kind` (exato/aproximado) e `similarity` (003), `via_ocr` (002).

---

## FileFailure

Um arquivo que não pôde ser verificado.

| Campo | Tipo | Descrição |
|---|---|---|
| `relative_path` | `PurePath` | Arquivo afetado |
| `reason` | `FailureReason` | Ver tabela abaixo |
| `detail` | `str` | Mensagem técnica curta (ex.: código do erro do sistema) |

**`FailureReason`** (texto exibido em português):

| Valor | Texto | Quando |
|---|---|---|
| `PASSWORD` | protegido por senha | `PdfiumError` com "password" |
| `CORRUPT` | arquivo corrompido ou inválido | demais `PdfiumError` |
| `CLOUD_DOWNLOAD` | falha ao baixar do OneDrive | `OSError` num arquivo com `cloud_only` |
| `CLOUD_SKIPPED` | só na nuvem (pulado com --skip-cloud) | `skip_cloud` e `cloud_only` |
| `READ_ERROR` | falha de leitura | demais `OSError`, inclusive pasta ilegível na varredura |
| `WRITE_ERROR` | falha ao gravar o resultado | o arquivo foi verificado, mas o PDF gerado não pôde ser gravado (ex.: disco cheio) |
| `UNEXPECTED` | erro inesperado | qualquer outra exceção |
| `INTERRUPTED` | execução interrompida | arquivo pendente no Ctrl+C |

---

## FileResult

O retorno de um worker para um `PdfFile`. É pequeno, para atravessar a fronteira entre processos com pouco custo.

| Campo | Tipo | Descrição |
|---|---|---|
| `file` | `PdfFile` | O arquivo processado |
| `pages_total` | `int` | Páginas do documento (0 se falhou) |
| `pages_without_text` | `int` | Páginas sem texto |
| `matches` | `tuple[Match, ...]` | Em ordem de página |
| `failure` | `FileFailure \| None` | Preenchido se o arquivo não pôde ser verificado; nesse caso `matches == ()` |

**Estados de um `PdfFile` durante a execução:**

```
descoberto ──► [cloud_only e skip_cloud] ───────────────────► não verificado (CLOUD_SKIPPED)
    │
    └──► em processamento ──► verificado (com ou sem matches)
                │
                ├──► falhou ─────────────────────────────────► não verificado (PASSWORD | CORRUPT | ...)
                └──► [Ctrl+C antes de terminar] ─────────────► não verificado (INTERRUPTED)
```

---

## ExportResult

Um PDF gravado por `export`.

| Campo | Tipo | Descrição |
|---|---|---|
| `source` | `PurePath` | `relative_path` do PDF de origem |
| `pages` | `tuple[int, ...]` | Páginas copiadas (base 1, ordem original) |
| `output_path` | `Path` | Caminho final gravado, diretamente na pasta da execução: `<nome original>-<termo>[-p<NNN>][ (N)].pdf` (research R10) |

**Regras:**
- Com `--per-page`, há um `ExportResult` por página.
- O destino nunca está dentro de `input_dir`, nunca é um arquivo de origem e nunca sobrescreve nada (gravado com criação exclusiva).
- Os `ExportResult` são produzidos **em ordem** de `PdfFile.relative_path` e, dentro de cada arquivo, de página, depois que todos os `FileResult` foram coletados. É essa ordem que define quem recebe ` (2)`, ` (3)`.
- Uma falha de gravação vira um `FileFailure` com `WRITE_ERROR`: aparece no resumo, no relatório e no log, e o código de saída passa a ser `3`. Nenhum arquivo parcial é deixado. A entrada continua intacta.

---

## RunReport

O resultado consolidado da execução, produzido por `report`.

| Campo | Tipo | Descrição |
|---|---|---|
| `files_found` | `int` | PDFs descobertos |
| `files_verified` | `int` | PDFs processados sem falha |
| `pages_verified` | `int` | Soma de `pages_total` dos verificados |
| `pages_without_text` | `int` | Soma das páginas sem texto |
| `cloud_files` / `cloud_bytes` | `int` / `int` | Arquivos só na nuvem encontrados e seu tamanho (aviso prévio e resumo) |
| `matches` | `tuple[tuple[PdfFile, Match], ...]` | Todas as ocorrências, ordenadas por caminho relativo e página |
| `failures` | `tuple[FileFailure, ...]` | Todos os não verificados |
| `exports` | `tuple[ExportResult, ...]` | Vazio em `--dry-run` |
| `output_run_dir` | `Path \| None` | Pasta da execução, se foi criada |
| `interrupted` | `bool` | Ctrl+C |
| `elapsed` | `timedelta` | Duração |

**Derivação do código de saída** (FR-029):

```
se houve erro de uso (antes de começar) ............ 2
senão, se failures não vazio ou interrupted ........ 3
senão, se matches não vazio ......................... 0
senão ............................................... 1
```

Em `--dry-run` a mesma regra vale, de modo que o código é o mesmo que uma execução real teria (US2, cenário 1).
