# Data Model: Modo pesquisa (`spdf find`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Research**: [research.md](research.md)

---

## FindOptions (`shared/contracts.py`, novo)

Configuração validada de uma execução do `spdf find` ([R2](research.md#r2-opções-do-find-um-contrato-próprio)). Os campos em comum têm **o mesmo nome e o mesmo padrão** do `ExtractOptions`. Um teste garante isso, para que as funções compartilhadas aceitem os dois.

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `target` | `str` | — (obrigatório) | Termo não vazio |
| `input_dir` | `Path` | — (obrigatório) | Pasta existente |
| `mode` | `MatchMode` | `NORMALIZED` | Como no `extract` |
| `recursive`, `include`, `exclude`, `skip_cloud` | — | como no `extract` | |
| `workers`, `verbosity`, `log_file` | — | como no `extract` | `log_file` fora da entrada |
| `ocr`, `ocr_engine`, `ocr_engine_source`, `ocr_min_chars`, `ocr_dpi`, `ocr_force`, `use_cache`, `ocr_rotate`, `ocr_cache_limit`, `ocr_source` | — | como no `extract` | |
| `fuzzy`, `fuzzy_threshold`, `fuzzy_source`, `fuzzy_skipped` | — | como no `extract` | |
| `config_warnings` | `tuple[str, ...]` | `()` | |
| `csv_path` | `Path \| None` | `None` | Fora da entrada; diferente do `log_file` (FR-015) |
| `files_only` | `bool` | `False` | Para cada PDF na primeira página encontrada (FR-018, FR-019) |

## RunReport (campos novos)

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `files_only` | `bool` | `False` | Muda o resumo para contar PDFs |
| `csv_path` | `Path \| None` | `None` | Caminho **realmente gravado** (com ` (2)` se for o caso), para o resumo (FR-016) |

Nenhum outro campo novo: as linhas da tabela e do CSV saem de `RunReport.matches`, `failures` e `ocr_failures`, que já existem.

## FindRow (`report/find_csv.py`, interno)

Uma linha da lista, igual no CSV e na tabela ([contracts/lista-csv.md](contracts/lista-csv.md)).

| Campo | Origem | Regra |
|---|---|---|
| `termo` | `FindOptions.target` | Como digitado |
| `arquivo` | `PdfFile.path` | Caminho completo, sem o prefixo `\\?\` |
| `pagina` | `Match.page_number` | Vazio no `--files-only` (só no CSV) e nos não verificados de arquivo inteiro |
| `tipo` | `Match.kind` | `exato` / `aproximado`; vazio nos não verificados |
| `similaridade` | `Match.similarity` | `NN%`; vazio nos não verificados |
| `via_ocr` | `Match.via_ocr` | `sim` / `não`; vazio nos não verificados |
| `situacao` | — | `ok` ou `não verificado: <motivo>` |

## Funções novas ou alteradas

| Onde | Função | Regra |
|---|---|---|
| `extraction/pdf_text.py` | `iter_page_groups(pdf_file, ocr)` | Uma lista de `PageText` por página; o `iter_page_texts` passa a ser um envoltório ([R3](research.md#r3-só-arquivos-sem-ler-a-página-seguinte)) |
| `search/worker.py` | `process_file(..., first_only=False)` | Com `first_only`, para na primeira página encontrada e fecha o gerador |
| `search/pipeline_common.py` | auxiliares movidos do `extract_pipeline` | Mesmo comportamento ([R1](research.md#r1-pipeline-próprio-reaproveitando-os-filtros)) |
| `search/find_pipeline.py` | `run_find(options) -> RunReport` | Descoberta → worker → acumulador → tabela, resumo e CSV |
| `shared/paths.py` | `candidates(path)` | Movido de `export/naming.py` (que o reexporta) |
| `shared/guard.py` | `validate_file_target(path, what)` | Generaliza a regra do `--log` para o `--csv`; o `validate_log_file` continua existindo |
| `report/csv_common.py` | `open_spdf_csv(path)`, `unverified_items(report)` | Dialeto comum (UTF-8 com BOM, `;`, `\r\n`, `"x"`) e a lista ordenada de não verificados; usados pelos dois gravadores ([R6a](research.md#r6a-o-que-o-csv-do-find-compartilha-com-o-relatoriocsv)) |
| `report/csv_report.py` | `write_csv` | Passa a usar `csv_common`; o `relatorio.csv` não muda (os testes da 001 a 003 garantem) |
| `report/find_csv.py` | `write_find_csv(report, path, term, files_only)` | Usa `csv_common`; o laço de nomes " (2)" fica no pipeline |
| `report/console.py` | `find_table(report, term)`, `find_summary(report)`, contagem ao vivo no progresso | [R4](research.md#r4-tabela-no-console), [R5](research.md#r5-contagem-ao-vivo-e-interrupção) |
