---

description: "Task list for feature 007 — spdf find"
---

# Tasks: Modo pesquisa (`spdf find`)

**Input**: Design documents from `specs/007-find/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- Todo teste com pasta de entrada usa as fixtures de integridade (`sample_tree`, `fuzzy_tree`, `clean_tree`, `ocr_tree`).
- A Fase 2 só reorganiza código existente: a suíte inteira tem de continuar verde depois de cada tarefa, sem mudar nenhum teste de comportamento (só alvos de `monkeypatch` que mudarem de módulo).

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: FindOptions.csv_path` apontam para a definição canônica do campo; mensagens e layout estão nos [contratos](contracts/).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 a US4

---

## Phase 1: Setup

Nenhuma dependência nova, nenhuma configuração nova: a fase começa direto na base.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase. São reorganizações **sem mudança de comportamento** do `extract`, mais os contratos novos.

- [X] T001 [P] Testes da base em `tests/unit/shared/test_paths.py` e `tests/unit/shared/test_guard.py`:
  - `spdf.shared.candidates` gera `lista.csv`, `lista (2).csv`... e `spdf.export.naming.candidates` é o mesmo objeto;
  - `InputGuard.validate_file_target(path, what)` recusa um arquivo dentro da entrada, com o texto de `what` na mensagem, e aceita fora dela.
- [X] T002 Mover `candidates()` de `src/spdf/export/naming.py` para `src/spdf/shared/paths.py`, exportar em `src/spdf/shared/__init__.py` e reexportar em `export/naming.py`. Em `src/spdf/shared/guard.py`, criar `validate_file_target(path, what)`, e o `validate_log_file` passa a chamá-lo com a mensagem atual ([R6](research.md#r6-csv-da-lista)). Faz passar T001.
- [X] T003 [P] Em `tests/unit/extraction/test_page_groups.py`, testar o `iter_page_groups`:
  - sem OCR, uma lista com um `PageText` da camada por página;
  - com OCR (motor falso), a lista da página com a camada e o texto do OCR;
  - ao parar de consumir o gerador depois da página N e fechá-lo, o motor falso **não** foi chamado para a página N+1 e o PDF foi fechado;
  - o `iter_page_texts` continua devolvendo a mesma sequência de antes.
- [X] T004 Em `src/spdf/extraction/pdf_text.py`, criar `iter_page_groups(pdf_file, ocr)` e reescrever o `iter_page_texts` como envoltório dele ([R3](research.md#r3-só-arquivos-sem-ler-a-página-seguinte)); exportar em `src/spdf/extraction/__init__.py`. Em `src/spdf/search/worker.py`, o `process_file` passa a iterar por página com `iter_page_groups` (sem o agrupamento manual de hoje), com o mesmo resultado. Faz passar T003; suíte inteira verde.
- [X] T005 Criar `src/spdf/search/pipeline_common.py` e mover do `src/spdf/search/extract_pipeline.py`, sem mudar o comportamento ([R1](research.md#r1-pipeline-próprio-reaproveitando-os-filtros)):
  - `_open_log`, `_log_result`, `_run_files`, `_ocr_settings` e `_enforce_cache_limit`;
  - as regras do fuzzy (`_with_fuzzy_rules`);
  - a gravação dos avisos de configuração no log (`config-warning <mensagem>`, 009 FR-016), hoje feita dentro do `run_extract`, numa função que os dois pipelines chamam logo depois de abrir o log;
  - a descoberta com contagem de nuvem e a fila de arquivos a processar.

  O `extract_pipeline.py` importa de lá. Em `tests/integration/test_interrupt.py`, trocar o alvo do `monkeypatch` para o `process_file` usado pelo `pipeline_common`. Suíte inteira verde.
- [X] T006 Criar `src/spdf/cli/options.py` com os aliases `Annotated` das opções comuns (origem, busca, OCR, busca aproximada, execução), com os mesmos nomes, atalhos e textos de ajuda de hoje ([R7](research.md#r7-linha-de-comando-sem-duplicar-o-extract)). Em `src/spdf/cli/app.py`:
  - o `extract` passa a usar os aliases;
  - a montagem do `ExtractRequest`, as validações comuns e a impressão dos avisos de configuração vão para uma função compartilhada.

  `spdf extract --help` deve listar as mesmas opções; a suíte inteira continua verde.
- [X] T007 [P] Em `tests/unit/report/test_csv_common.py`, testar o `csv_common` ([R6a](research.md#r6a-o-que-o-csv-do-find-compartilha-com-o-relatoriocsv)):
  - `open_spdf_csv(path)` grava UTF-8 com BOM, `;`, `\r\n` e escapa `;` e aspas;
  - abrir sobre um arquivo existente levanta `FileExistsError`;
  - `unverified_items(report)` devolve arquivos com falha e páginas com falha de OCR, ordenados por caminho e página, com `"não verificado: <motivo>"`.
- [X] T008 Criar `src/spdf/report/csv_common.py` com `open_spdf_csv` e `unverified_items`, e fazer o `write_csv` (`src/spdf/report/csv_report.py`) usá-los. O `relatorio.csv` não muda: os testes de relatório da 001 a 003 continuam verdes sem alteração. Faz passar T007.
- [X] T009 Em `src/spdf/shared/contracts.py`, criar o `FindOptions` e exportar em `src/spdf/shared/__init__.py`:
  - campos `data-model.md: FindOptions.target`, `FindOptions.input_dir`, `FindOptions.mode`, `FindOptions.recursive`, `FindOptions.include`, `FindOptions.exclude`, `FindOptions.skip_cloud`, `FindOptions.workers`, `FindOptions.verbosity`, `FindOptions.log_file`;
  - `FindOptions.ocr`, `FindOptions.ocr_engine`, `FindOptions.ocr_engine_source`, `FindOptions.ocr_min_chars`, `FindOptions.ocr_dpi`, `FindOptions.ocr_force`, `FindOptions.use_cache`, `FindOptions.ocr_rotate`, `FindOptions.ocr_cache_limit`, `FindOptions.ocr_source`;
  - `FindOptions.fuzzy`, `FindOptions.fuzzy_threshold`, `FindOptions.fuzzy_source`, `FindOptions.fuzzy_skipped`, `FindOptions.config_warnings`, `FindOptions.csv_path` e `FindOptions.files_only`.

  Em `RunReport`, acrescentar `RunReport.files_only` e `RunReport.csv_path` (`data-model.md: RunReport.files_only`, `RunReport.csv_path`). Criar `tests/unit/shared/test_contracts_find.py`: todo campo do `FindOptions` que também existe no `ExtractOptions` tem o mesmo padrão.

**Checkpoint**: `pytest` e `lint-imports` verdes; o `extract` se comporta exatamente como antes.

---

## Phase 3: User Story 1 — Ver onde o funcionário aparece, sem gerar nada (Priority: P1) 🎯 MVP

**Goal**: `spdf find` (e `spdf f`) mostra uma tabela com uma linha por página encontrada, com a contagem ao vivo durante a busca e o resumo no fim, sem gravar nada.

**Independent Test**: em `sample_tree`, `spdf find -t "maria jose"` lista as mesmas páginas que o `extract --dry-run`, e nenhum arquivo é criado.

### Testes

- [X] T010 [P] [US1] Em `tests/unit/report/test_find_report.py`, a tabela e o resumo:
  - colunas **Arquivo** e **Página**; título com o termo e a entrada;
  - linhas ordenadas por caminho (sem diferenciar maiúsculas) e página, uma por página;
  - sem resultados: `✖ Nenhuma página encontrada` e nenhuma tabela;
  - mais de 200 linhas: a sugestão de `--csv` do [cli-find.md](contracts/cli-find.md#console);
  - com `Verbosity.QUIET`, a tabela e o resumo continuam;
  - com a saída num arquivo (Console sem terminal), nenhum caractere de controle (`\x1b`);
  - resumo com os não verificados e o motivo;
  - a coluna da contagem ao vivo no progresso mostra `N páginas em M PDFs até agora`.
- [X] T011 [P] [US1] `tests/integration/test_find.py` com `sample_tree` e `clean_tree`:
  - cenários 1 a 5 da US1;
  - nada criado no diretório de trabalho nem na entrada;
  - códigos 0, 1 e 3;
  - `spdf f` idêntico a `spdf find`;
  - `-o` e `--dry-run` no `find` saem com 2;
  - **SC-001:** para a mesma massa e opções, as páginas do `find` são as mesmas do `extract --dry-run`;
  - **Ctrl+C:** com o `process_file` substituído para interromper no segundo arquivo (modelo do `test_interrupt.py`), o `run_find` devolve o encontrado até ali, os restantes como "execução interrompida" e código 3;
  - **opções de origem:** `--include "*Marco*"` e `-n` mudam as linhas da tabela como no `extract` (as opções estão ligadas no comando);
  - **SC-006:** `spdf find --help` mostra um exemplo de uso e não lista `-o`, `--per-page`, `--no-report` nem `--dry-run`.

### Implementação

- [X] T012 [US1] Criar `src/spdf/search/find_pipeline.py` com `run_find(options: FindOptions) -> RunReport`:
  - usa o `pipeline_common` (log, descoberta, OCR, regras do fuzzy, processamento, teto do cache) e o `RunAccumulator`;
  - não cria pasta de resultado nem PDFs;
  - mostra a tabela e o resumo pelo `ConsoleUI`;
  - lê `FindOptions.target`, `FindOptions.input_dir` e as demais opções (`data-model.md: FindOptions.target`, `FindOptions.input_dir`);
  - grava os avisos de `FindOptions.config_warnings` no `--log` com a função compartilhada da T005 (`data-model.md: FindOptions.config_warnings`), como o `extract`.

  Exportar em `src/spdf/search/__init__.py`.
- [X] T013 [US1] Em `src/spdf/report/console.py`:
  - `find_table(report, term, input_dir)` com a Rich `Table`, conforme o [R4](research.md#r4-tabela-no-console): caminho como link `file:///`, `overflow="fold"`, ordem por caminho e página;
  - `find_summary(report)`, que reaproveita as linhas comuns do `summary` (PDFs verificados, OneDrive, OCR, configuração, termo curto, não verificados) sem a linha "Resultado em";
  - a sugestão acima de 200 linhas;
  - a coluna da contagem ao vivo na barra de progresso, atualizada no `advance`.

  Faz passar T010.
- [X] T014 [US1] Em `src/spdf/cli/app.py`, criar o comando `find`:
  - opções de `cli/options.py` (sem as de saída de PDF), validações compartilhadas com o `extract`;
  - monta o `FindOptions` com os valores em vigor da configuração e chama o `run_find`;
  - o atalho `f` já existe no mapa de apelidos (008) e passa a funcionar;
  - o texto de ajuda do comando traz um exemplo de uso (SC-006), por exemplo `spdf find -t "maria jose" -i D:\RH --csv C:\Processos\lista.csv`.

  Faz passar T011.

**Checkpoint**: US1 utilizável sozinha (cenários D1 a D4, D11 a D13 do [quickstart](quickstart.md)).

---

## Phase 4: User Story 2 — Guardar a lista num CSV (Priority: P1)

**Goal**: `--csv ARQUIVO` grava a lista no formato estável do [lista-csv.md](contracts/lista-csv.md), fora da entrada, sem nunca sobrescrever.

**Independent Test**: `spdf find ... --csv lista.csv` duas vezes cria `lista.csv` e `lista (2).csv`, com o cabeçalho e as linhas do contrato.

### Testes

- [X] T015 [P] [US2] Em `tests/unit/report/test_find_report.py`, o `write_find_csv`:
  - cabeçalho `termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao`;
  - uma linha `ok` por página, com `exato`/`100%`/`não` sem a busca aproximada;
  - linhas de não verificado (arquivo inteiro com página vazia; página com falha de OCR), depois das `ok`;
  - caminho sem o prefixo `\\?\`;
  - `;` e aspas no caminho escapados;
  - sem resultados: só o cabeçalho.
- [X] T016 [P] [US2] Em `tests/integration/test_find.py`:
  - `--csv` cria o arquivo (e a pasta) e o resumo mostra `→ Lista gravada em: <caminho>`;
  - a segunda execução cria `lista (2).csv` sem alterar o primeiro;
  - `--csv` dentro da entrada e `--csv` igual ao `--log` saem com 2, sem nada criado;
  - com Ctrl+C (como no T011), o CSV é gravado com o encontrado e os "execução interrompida".

### Implementação

- [X] T017 [US2] Criar `src/spdf/report/find_csv.py` com `write_find_csv(report, path, term, files_only)`, usando `open_spdf_csv` e `unverified_items`. As colunas e o conteúdo seguem `data-model.md: FindRow.termo`, `FindRow.arquivo`, `FindRow.pagina`, `FindRow.tipo`, `FindRow.similaridade`, `FindRow.via_ocr` e `FindRow.situacao`. Exportar em `src/spdf/report/__init__.py`. Faz passar T015.
- [X] T018 [US2] Em `src/spdf/search/find_pipeline.py`, quando `FindOptions.csv_path` (`data-model.md: FindOptions.csv_path`):
  - criar a pasta se preciso;
  - `check_write_target` em cada candidato;
  - tentar os nomes de `candidates()` com o `write_find_csv`, até não dar `FileExistsError`;
  - preencher `RunReport.csv_path` com o caminho gravado (`data-model.md: RunReport.csv_path`);
  - gravar também quando a busca foi interrompida.

  No `src/spdf/report/console.py`, a linha `→ Lista gravada em:`.
- [X] T019 [US2] Em `src/spdf/cli/app.py`, criar `--csv ARQUIVO` no `find`, validado com `validate_file_target` (mensagem do [contrato](contracts/cli-find.md#validação-antes-de-começar-código-2-nada-é-criado)), e recusar `--csv` igual ao `--log`. Faz passar T016.

---

## Phase 5: User Story 3 — Busca aproximada e OCR no `find` (Priority: P2)

**Goal**: com OCR e busca aproximada (por opção ou pela configuração), a tabela ganha as colunas Tipo, Similaridade e OCR, com as aproximadas destacadas.

**Independent Test**: em `fuzzy_tree`, `spdf find ... --fuzzy` mostra as aproximadas com tipo e porcentagem; com `fuzzy.enabled` gravado, aparecem sem `--fuzzy`; com `--no-fuzzy`, não.

### Testes

- [X] T020 [P] [US3] Em `tests/unit/report/test_find_report.py`:
  - com `RunReport.fuzzy`, as colunas Tipo e Similaridade, e as linhas aproximadas com estilo amarelo;
  - sem ele, as colunas não aparecem;
  - a coluna OCR só se algum `Match.via_ocr`;
  - no resumo com a busca aproximada, a linha de aproximadas termina em "revisar" (sem `aproximados\`).
- [X] T021 [P] [US3] Em `tests/integration/test_find.py`, com `fuzzy_tree` e `ocr_tree`:
  - `--fuzzy` lista as aproximadas de `FUZZY_APPROX` com tipo e similaridade, sem "Souza" nem "Josefa";
  - com `fuzzy.enabled` gravado, a linha "ligada pela configuração" aparece e as aproximadas também;
  - `--no-fuzzy` as tira;
  - `--ocr` com o motor real (pulado se não estiver pronto) marca a página escaneada;
  - com um valor inválido gravado (`dpi = 5000`) e `--log`, o aviso aparece no stderr e o log contém `config-warning`, como no `extract`;
  - as combinações inválidas do `extract` (`--fuzzy --exact`, `--ocr --no-ocr`) saem com 2.

### Implementação

- [X] T022 [US3] Em `src/spdf/report/console.py`, colunas condicionais e destaque da `find_table` e o texto "revisar" do `find_summary`. No `find_pipeline.py`, preencher `RunReport.fuzzy`, `fuzzy_from_config`, `ocr_from_config` e `fuzzy_skipped` como no `extract`, a partir de `FindOptions.fuzzy`, `FindOptions.fuzzy_source`, `FindOptions.ocr_source` e `FindOptions.fuzzy_skipped` (`data-model.md: FindOptions.fuzzy`, `FindOptions.fuzzy_source`, `FindOptions.ocr_source`, `FindOptions.fuzzy_skipped`). Faz passar T020.
- [X] T023 [US3] Em `src/spdf/cli/app.py`, garantir que o `find` monta `FindOptions.ocr`, `FindOptions.ocr_engine`, `FindOptions.ocr_engine_source`, `FindOptions.ocr_min_chars`, `FindOptions.ocr_dpi`, `FindOptions.ocr_force`, `FindOptions.use_cache`, `FindOptions.ocr_rotate`, `FindOptions.ocr_cache_limit`, `FindOptions.fuzzy_threshold` e `FindOptions.config_warnings` a partir do `effective_extract_settings`, como o `extract` (`data-model.md: FindOptions.ocr`, `FindOptions.fuzzy_threshold`, `FindOptions.config_warnings`), e chama o `validate_ocr` quando o OCR estiver ligado. Faz passar T021.

---

## Phase 6: User Story 4 — Saber só quais arquivos têm o termo, mais rápido (Priority: P2)

**Goal**: `--files-only` lista um PDF por linha e para cada PDF na primeira página encontrada, sem ler nem passar pelo OCR as seguintes.

**Independent Test**: com o motor falso contando chamadas, um PDF com o termo na página 2 tem só as páginas 1 e 2 lidas; a tabela tem uma linha por PDF; o CSV, a página vazia.

### Testes

- [X] T024 [P] [US4] Em `tests/unit/search/test_worker_first_only.py`:
  - `process_file(..., first_only=True)` devolve um único `Match`, o da primeira página encontrada (exata ou aproximada, FR-019);
  - com OCR (motor falso), o motor não é chamado para as páginas depois dela;
  - sem resultado, lê o PDF inteiro;
  - `first_only=False` continua igual.
- [X] T025 [P] [US4] Em `tests/unit/report/test_find_report.py` e `tests/integration/test_find.py`:
  - a tabela com a coluna **1ª página** e uma linha por PDF;
  - o resumo `✔ N PDFs com o termo`;
  - a contagem ao vivo em PDFs;
  - o CSV com `pagina` vazia e `situacao=ok` (FR-020).

### Implementação

- [X] T026 [US4] Em `src/spdf/search/worker.py`, o parâmetro `first_only`: sai na primeira página com resultado e fecha o gerador com `contextlib.closing` ([R3](research.md#r3-só-arquivos-sem-ler-a-página-seguinte)). Em `src/spdf/search/pipeline_common.py`, repassar o `first_only` no `_run_files`. Faz passar T024.
- [X] T027 [US4] No `find_pipeline.py`, repassar `FindOptions.files_only` ao processamento e preencher `RunReport.files_only` (`data-model.md: FindOptions.files_only`, `RunReport.files_only`). No `console.py`, o cabeçalho **1ª página**, o resumo em PDFs e a contagem ao vivo em PDFs. No `find_csv.py`, a `pagina` vazia nas linhas `ok`. Em `src/spdf/cli/app.py`, a opção `--files-only`. Faz passar T025.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T028 [P] Em `tests/benchmark/test_throughput.py`, medir o `find` completo e o `--files-only` sobre PDFs de 1.000 páginas com o termo na página 1: `--files-only` ≥ 3× mais rápido (SC-003); a busca completa projetada para 1 milhão de páginas em ≤ 30 min (SC-002).
- [ ] T029 [P] Atualizar a documentação (FR-022):
  - `docs/CLI.md`: a seção do `find` (no lugar de "Subcomandos futuros"), a linha da visão geral, o atalho `f` como ativo, as opções, o console, a lista CSV e os códigos de saída;
  - `docs/ARQUITETURA.md`: §6 corrigida (o "parar na primeira" fica no worker, sobre o agrupamento por página), §3 e §9 com `find_pipeline`, `pipeline_common`, `csv_common` e `cli/options.py`;
  - `README.md`: exemplo e roadmap;
  - `docs/ROADMAP.md`: 007 implementada (v0.6.0), próxima a 010.
- [ ] T030 Versão `0.6.0` em `src/spdf/__init__.py` e entrada em `CHANGELOG.md` (Added: `spdf find`/`spdf f`, `--csv`, `--files-only`, tabela e contagem ao vivo; Changed: leitura por página, opções compartilhadas no CLI, auxiliares de CSV comuns).
- [ ] T031 Auditoria dos Princípios I e III: busca por gravações em `find_pipeline.py`, `find_csv.py` e `csv_common.py` (só o CSV pedido, com `check_write_target` e criação exclusiva); os não verificados aparecem no resumo e no CSV. Registrar em `specs/007-find/checklists/validation.md`.
- [ ] T032 Rodar `pytest`, `lint-imports` e `pytest -m benchmark -s`, e executar os cenários D1 a D15 do [quickstart.md](quickstart.md). Registrar em `specs/007-find/checklists/validation.md`.

---

## Dependencies & Execution Order

```
Foundational (T001–T009) ──► US1 (T010–T014) ──┬──► US2 (T015–T019)
                                               ├──► US3 (T020–T023)
                                               └──► US4 (T024–T027) ──► Polish (T028–T032)
```

- **Fase 2:** são refatorações do código do `extract`; cada uma termina com a suíte inteira verde. T002, T004, T005, T006 e T008 mexem em arquivos diferentes e podem andar em paralelo depois dos seus testes. T005 vem depois de T004, porque o worker muda.
- **US1** cria o `run_find`, a tabela e o comando; as demais dependem dela.
- **US2, US3 e US4** são independentes em comportamento, mas tocam `find_pipeline.py`, `console.py` e `app.py`. Ordem recomendada: US2 → US3 → US4.

### Parallel Opportunities

| Fase | Grupo paralelo |
|---|---|
| Foundational (testes) | T001, T003 e T007 |
| Foundational (impl.) | T002, T004, T006 e T008; depois T005 e T009 |
| US1 (testes) | T010 e T011 |
| US2 / US3 / US4 (testes) | os testes de cada fase entre si |
| Polish | T028 e T029 |

## Parallel Example: Foundational

```text
Task: "T001 tests/unit/shared/test_paths.py + test_guard.py"
Task: "T003 tests/unit/extraction/test_page_groups.py"
Task: "T007 tests/unit/report/test_csv_common.py"
```

## Implementation Strategy

1. **Foundational:** reorganizar sem mudar o comportamento (leitura por página, `pipeline_common`, opções do CLI, `csv_common`, `FindOptions`). A suíte da 0.5.0 fica verde a cada passo.
2. **US1 (MVP):** `spdf find` com a tabela. **Validar** com D1 a D4.
3. **US2:** a lista CSV, o elo com a 010.
4. **US3 e US4:** fuzzy, OCR e configuração na tabela; `--files-only`.
5. **Polish:** benchmark, documentação, `0.6.0` e validação.

Ao final, a versão `0.6.0` está pronta na branch `feat/007-find`, que contém também a 003 (0.5.0). **O merge só acontece a pedido do usuário**, depois do teste no escritório: primeiro a 003, depois a 007.

## Notes

- Commits por tarefa ou grupo lógico, em Conventional Commits em inglês (ex.: `refactor(search): move shared pipeline helpers to pipeline_common`, `feat(cli): add spdf find`).
- Evitar:
  - mudar o comportamento do `extract` na Fase 2;
  - o `report` importar o `export`;
  - o `find` gravar qualquer coisa além do CSV pedido, do log e do cache;
  - duplicar a declaração das opções no CLI.
