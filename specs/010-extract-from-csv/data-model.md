# Data Model: Extrair a partir da lista do `find`

**Feature**: [spec.md](spec.md) | **Research**: [research.md](research.md)

Contratos novos ou alterados. Os demais (`PdfFile`, `PageText`, `Match`, `FileFailure`,
`ExportResult`) não mudam. Todos são dataclasses imutáveis; os que vão para os processos worker
são serializáveis.

## Fluxo

```
lista.csv ──discovery.read_list──► ListTable (linhas brutas numeradas)
          ──search.build_list_plan(opções)──► ListPlan (termo, modo, ListedFile[], ListIssue[])
          ──worker.process_listed──► FileResult (+ unconfirmed)
          ──export / report──► PDFs, relatorio.csv, resumo (RunReport)
```

## `discovery` (produtor)

### `ListRow`

Uma linha de dados da lista, com os valores **como estão no arquivo** (texto, sem validação).

| Campo | Tipo | Observação |
|---|---|---|
| `line` | `int` | Número da linha no arquivo, como no Excel (cabeçalho = 1) |
| `termo`, `arquivo`, `pagina` | `str` | Obrigatórias no cabeçalho; podem estar vazias na linha |
| `tipo`, `similaridade`, `via_ocr`, `situacao`, `modo` | `str \| None` | `None` quando a coluna não existe na lista |

### `ListTable`

| Campo | Tipo | Observação |
|---|---|---|
| `path` | `Path` | A lista lida |
| `encoding` | `str` | `utf-8-sig` ou `cp1252` (R3); vai para o log |
| `delimiter` | `str` | `;` ou `,` |
| `columns` | `tuple[str, ...]` | Colunas reconhecidas, normalizadas |
| `rows` | `tuple[ListRow, ...]` | Linhas não vazias, em ordem |

**Erros (`ListFormatError`, código 2):** arquivo inexistente ou ilegível, arquivo vazio, cabeçalho
sem `termo`, `arquivo` ou `pagina`.

### `stat_listed(path) -> PdfFile | None`

`None` se o arquivo não existe ou é uma pasta. Senão, `PdfFile(path, relative_path=path, size,
cloud_only)` (R11), com a mesma detecção de OneDrive da varredura.

## `shared` (contratos)

### `MatchMode` (alterado)

- `list_name` → `tolerante` | `exato` | `regex` (coluna `modo` da lista, R12).
- `from_list_name(texto) -> MatchMode | None` (sem diferenciar maiúsculas e acentos).

### `ListedPage`

| Campo | Tipo | Observação |
|---|---|---|
| `page_number` | `int` | ≥ 1 |
| `lines` | `tuple[int, ...]` | Linhas da lista que pediram esta página (mais de uma se repetida) |
| `approximate` | `bool` | Alguma linha disse `tipo=aproximado` |
| `min_similarity` | `int \| None` | Menor `similaridade` válida dessas linhas |
| `ocr_engine` | `str \| None` | Motor de `via_ocr` (primeira linha que nomeou um); `None` se nenhuma. Era `via_ocr: bool` (Session 2026-12-07) |

### `ListedFile`

| Campo | Tipo | Observação |
|---|---|---|
| `file` | `PdfFile` | Caminho completo também em `relative_path` |
| `pages` | `tuple[ListedPage, ...]` | Em ordem de página; vazio se `whole` |
| `whole` | `bool` | Alguma linha com `pagina` vazia (`--files-only`, R9) |
| `whole_lines` | `tuple[int, ...]` | Linhas de "o PDF inteiro" |
| `whole_approximate` | `bool` | Como em `ListedPage`, para o PDF inteiro |
| `whole_ocr_engine` | `str \| None` | Como `ListedPage.ocr_engine`, para o PDF inteiro |
| `whole_min_similarity` | `int \| None` | Idem |

### `ListIssueKind`

| Valor | Efeito no código de saída |
|---|---|
| `INVALID` (linha inválida) | 3 |
| `UNCONFIRMED` (página que não confere mais) | 3 |
| `DUPLICATE` (linha repetida) | nenhum (informativo) |
| `IGNORED` (não verificado do `find`) | nenhum (informativo) |

### `UnconfirmedReason`

`NOT_FOUND`, `NO_TEXT`, `OCR_OFF`, `FUZZY_OFF`, `NOT_IN_FILE` (PDF inteiro sem o termo, R9),
com o texto em português da R8 (`label`).

### `ListIssue`

| Campo | Tipo | Observação |
|---|---|---|
| `kind` | `ListIssueKind` | |
| `lines` | `tuple[int, ...]` | Linhas da lista (uma para `INVALID`/`IGNORED`) |
| `file` | `str` | Caminho como digitado (inválida) ou completo (demais) |
| `page` | `str` | Página como digitada (inválida) ou o número |
| `detail` | `str` | Motivo em português (ex.: "página 999 não existe (o PDF tem 10 páginas)") |

### `UnconfirmedPage`

Devolvido pelo worker em `FileResult.unconfirmed`.

| Campo | Tipo |
|---|---|
| `page_number` | `int` |
| `lines` | `tuple[int, ...]` |
| `reason` | `UnconfirmedReason` |

### `FileResult` (alterado)

- `unconfirmed: tuple[UnconfirmedPage, ...] = ()`
- `out_of_range: tuple[tuple[ListedPage, int], ...] = ()`: página pedida além do fim, com o total
  de páginas do PDF (vira `ListIssue` `INVALID` no processo principal).
- `pages_total` conta as páginas **lidas** (as pedidas que existem), para o resumo
  "N páginas reconferidas".

### `ExtractOptions` (alterado)

| Campo | Tipo | Padrão | Observação |
|---|---|---|---|
| `from_csv` | `Path \| None` | `None` | A lista; com ela, `input_dir` é a pasta da lista (só para mensagens) |
| `mode_source` | `str` | `"default"` | `list` \| `cli` \| `default`: de onde veio o modo (resumo); só usado com `from_csv` |
| `no_ocr` | `bool` | `False` | `--no-ocr` digitado: vence as linhas com motor em `via_ocr` (R8). Acrescentado na implementação: sem ele, o pipeline não distingue "OCR desligado" de "desligado por opção" |
| `no_fuzzy` | `bool` | `False` | `--no-fuzzy` digitado: vence as linhas `tipo=aproximado` (R8). Idem |

Os demais campos não mudam. `target` e `mode` vêm do `ListPlan`.

### `RunReport` (alterado)

| Campo | Tipo | Observação |
|---|---|---|
| `list_path` | `Path \| None` | A lista lida (`None` fora do `--from-csv`) |
| `list_rows` | `int` | Linhas de dados lidas |
| `list_mode` | `MatchMode \| None` | Modo da lista, para o resumo (`MatchMode.list_name`) |
| `list_mode_source` | `str \| None` | `list` \| `cli` \| `default` |
| `pages_requested` | `int` | Páginas pedidas (sem repetidas; PDFs inteiros contam as páginas lidas) |
| `list_issues` | `tuple[ListIssue, ...]` | Ordenados por tipo, caminho e página |

`exit_code()`: 3 também se houver `ListIssue` `INVALID` ou `UNCONFIRMED` (R13).

## `search` (regras)

### `ListPlan`

| Campo | Tipo | Observação |
|---|---|---|
| `term` | `str` | Termo da primeira linha válida |
| `mode` | `MatchMode` | R6 |
| `mode_source` | `str` | `list` \| `cli` \| `default` |
| `files` | `tuple[ListedFile, ...]` | Em ordem de caminho (`source_sort_key`) |
| `issues` | `tuple[ListIssue, ...]` | `INVALID`, `DUPLICATE`, `IGNORED` já conhecidos antes de abrir os PDFs |
| `rows` | `int` | Linhas de dados |
| `folders` | `tuple[Path, ...]` | Pastas protegidas (R10) |
| `engines` | `tuple[str, ...]` | Motores nomeados em `via_ocr`, em ordem alfabética (Session 2026-12-07) |
| `needs_ocr` | `bool` | Algum motor em `engines` |

**Erros de uso (`ListUsageError`, código 2):** modos diferentes; modo da lista × `--exact`/
`--regex`; termos diferentes (com contagem por termo); regex inválida. Uma lista sem nenhuma
linha `ok` válida **não** é erro de uso: é "nada para extrair" (código 1, ou 3 se houver
linhas inválidas).

### Estados de uma linha

```
lida ──► ignorada (situacao ≠ ok)                      → ListIssue IGNORED
     ──► inválida (R5)                                 → ListIssue INVALID
     ──► válida ──► repetida (mesmo arquivo + página)  → ListIssue DUPLICATE (a página entra 1 vez)
               ├──► PDF inteiro ──► alguma página confere → Match → PDF gerado
               │                   └─► nenhuma página        → ListIssue UNCONFIRMED (NOT_IN_FILE)
               └──► página pedida ──► confere          → Match → PDF gerado
                                  ├─► não confere      → ListIssue UNCONFIRMED
                                  ├─► além do fim      → ListIssue INVALID
                                  └─► PDF com falha    → FileFailure (não verificado, como hoje)
```
