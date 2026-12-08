---

description: "Task list for feature 011 — spdf ocr (status, clear, fill)"
---

# Tasks: Comando `spdf ocr` (motores, cache e preenchimento do cache)

**Input**: Design documents from `specs/011-ocr-command/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli-ocr.md](contracts/cli-ocr.md), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- Testes de unidade do OCR usam o motor falso (`tests/fake_ocr.py`) contando chamadas, e um `SPDF_CACHE_DIR` temporário.
- Todo teste com PDFs de origem usa as fixtures de integridade (`ocr_tree`, `sample_tree`, `clean_tree`): o hash da entrada é conferido no fim.
- Integração com o OCR de verdade só com `needs_windows_ocr` / `needs_rapidocr`.

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: FillEstimate.fits` apontam para a definição canônica do campo; telas, mensagens e códigos estão no [contrato](contracts/cli-ocr.md).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 (`ocr fill`), US2 (`spdf ocr`), US3 (`ocr clear`)

---

## Phase 1: Setup

**Purpose**: massa com páginas escaneadas em volume, para o quickstart e o benchmark.

- [X] T001 Em `scripts/make_sample.py`, opção `--scanned N`: cria `escaneados\` com N páginas escaneadas espalhadas por vários PDFs (no máximo 10 páginas por PDF, nomes e textos variados), com `make_scanned_pdf` e `scanned_receipt` de `tests/pdf_factory.py`; a saída do script informa a pasta e o total. Sem `--scanned`, a massa não muda.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase. Contratos, a regra de "precisa de OCR" como função, as validações comuns da CLI num módulo só e o grupo `spdf ocr` vazio. O `extract`, o `find`, o `check-ocr` e o `clear-cache` não mudam de comportamento nesta fase.

- [X] T002 [P] Testes dos contratos em `tests/unit/shared/test_contracts_fill.py`:
  - `FillOptions` tem os mesmos nomes e padrões do `ExtractOptions` nos campos comuns (`data-model.md: FillOptions`; mesma técnica do teste do `FindOptions` em `tests/unit/shared/test_contracts_find.py`), com `FillOptions.ocr` `True` e `FillOptions.dry_run` `False` por padrão;
  - `FillReport.exit_code()`: 1 sem PDF (`data-model.md: FillReport.files_found`); 3 com `FillReport.failures`, `FillReport.ocr_failures` ou `FillReport.interrupted`; senão 0;
  - `EngineUsage`, `ClearResult`, `SurveyResult`, `FillTask`, `FillFileResult` e `FillEstimate` imutáveis e serializáveis (`pickle`); `CacheStats.engines` vazio por padrão (`data-model.md: CacheStats.engines`).
- [X] T003 [P] Testes de `format_duration` em `tests/unit/shared/test_formatting.py` (novo): menos de 60 s → "menos de 1 min"; 25 min → "cerca de 25 min"; 3 h 10 min → "cerca de 3 h 10 min"; 2 h exatas → "cerca de 2 h"; arredondamento ao minuto ([R6](research.md#r6-amostra-de-tempo)).
- [X] T004 [P] Testes em `tests/unit/extraction/test_ocr_pages.py`: a função `needs_ocr(page, layer_text, settings)` dá o mesmo resultado do `OcrContext.needs_ocr` de hoje (sem texto, menos de `min_chars`, `force` com ≥ 80% imagem) ([R2](research.md#r2-levantamento-sem-motor-e-sem-ocr)).
- [X] T005 Implementar em `src/spdf/shared/contracts.py` e exportar em `src/spdf/shared/__init__.py`: `EngineUsage` (`data-model.md: EngineUsage.engine`, `EngineUsage.pages`, `EngineUsage.text_bytes`, `EngineUsage.approx_bytes`); `CacheStats.engines`; `ClearResult` (`data-model.md: ClearResult.engine`, `ClearResult.pages`, `ClearResult.freed_bytes`, `ClearResult.compacted`); `FillOptions` (`data-model.md: FillOptions`, com `FillOptions.ocr` `True`, `FillOptions.use_cache` (`False` com `--no-cache`), `FillOptions.ocr_source` `"fill"` e `FillOptions.dry_run`); `SurveyResult` (`data-model.md: SurveyResult.file`, `SurveyResult.pages_total`, `SurveyResult.to_read`, `SurveyResult.stored`, `SurveyResult.not_needed`, `SurveyResult.failure`); `FillTask` (`data-model.md: FillTask.file`, `FillTask.pages`); `FillFileResult` (`data-model.md: FillFileResult.pages_done`, `FillFileResult.pages_stored`, `FillFileResult.ocr_seconds`, `FillFileResult.text_bytes`, `FillFileResult.ocr_failures`, `FillFileResult.failure`); `FillEstimate` (`data-model.md: FillEstimate`, incluindo `FillEstimate.fits`, `FillEstimate.bytes_to_evict`, `FillEstimate.pages_redo` e as contagens); `FillReport` (`data-model.md: FillReport`, incluindo `FillReport.evicted_from_run` e `FillReport.exit_code`). Em `src/spdf/shared/formatting.py`, `format_duration`. Faz passar T002 e T003.
- [X] T006 Em `src/spdf/extraction/ocr/context.py`, extrair a regra do método para a função `needs_ocr(page, layer_text, settings)` (exportada em `src/spdf/extraction/__init__.py`); `OcrContext.needs_ocr` passa a chamá-la. Faz passar T004; suíte verde.
- [X] T007 Mover as validações comuns de `src/spdf/cli/app.py` para `src/spdf/cli/common.py` (novo): `usage_error`, `validated_input`, `check_parent`, a validação do `--log` (arquivo, fora da entrada, pasta possível), `--workers` ≥ 1 e `-q` × `-v` → `Verbosity` ([R12](research.md#r12-cli)). O `extract` e o `find` passam a usá-las; mensagens e códigos idênticos (testes existentes inalterados e verdes).
- [X] T008 Criar `src/spdf/cli/ocr_cmd.py` com `ocr_app` (Typer, `invoke_without_command=True`, sem atalho) e registrá-lo em `src/spdf/cli/app.py` (`app.add_typer(ocr_app, name="ocr")`). Nesta fase o callback só mostra a ajuda; em `tests/integration/test_root_cli.py`, o `--help` principal passa a listar `ocr`.

**Checkpoint**: base pronta; o programa se comporta como na 0.7.0, com o grupo `ocr` vazio.

---

## Phase 3: User Story 1 - Preencher o cache com antecedência (Priority: P1) 🎯 MVP

**Goal**: `spdf ocr fill -i PASTA` passa o OCR só nas páginas que o `extract --ocr` leria, guarda o texto e mais nada; estima volume e tempo antes; recusa acima do teto; `--dry-run` para depois da amostra; Ctrl+C mantém o que foi feito.

**Independent Test**: `spdf ocr fill` numa pasta com páginas escaneadas e, depois, `spdf find -t TERMO -i PASTA --ocr` com o mesmo motor: nenhuma página passa pelo OCR de novo (SC-001).

### Tests for User Story 1 ⚠️

- [X] T009 [P] [US1] Testes do cache em `tests/unit/extraction/ocr/test_cache.py`:
  - `stored_pages` devolve só as páginas válidas para o motor, o DPI e a orientação pedidos (outro motor, outro DPI, outra orientação, PDF alterado → fora) e não muda o `last_used`;
  - `average_page_bytes(engine)` (média e quantidade, só do motor); `text_bytes()`; `count_since(t)` conta as linhas com `last_used` ≥ t ([R4](research.md#r4-estimativa-do-volume), [R5](research.md#r5-conferência-do-teto-90-do-teto)).
- [X] T010 [P] [US1] Testes do worker em `tests/unit/search/test_worker_fill.py` (novo; motor falso no `_engine` do worker, cache temporário):
  - `survey_file`: PDF com páginas de texto e escaneadas → `to_read` só com as escaneadas (`data-model.md: SurveyResult.to_read`), `not_needed` com as de texto; com `force`, a página de scanner ruim entra; páginas já guardadas contam em `stored` e saem de `to_read`; com `use_cache=False`, as guardadas voltam para `to_read`; PDF com senha ou corrompido → `failure`; o motor **não** é carregado;
  - `fill_file`: só as páginas da tarefa passam pelo OCR (chamadas contadas); o texto guardado é o mesmo que um `process_file` com OCR guardaria (mesma chave); página guardada por outra execução no meio do caminho → `pages_stored` sem chamada ao motor; falha do motor → `ocr_failures` e nada guardado; `ocr_seconds` > 0 e `text_bytes` = soma dos textos (`data-model.md: FillFileResult.ocr_seconds`, `FillFileResult.text_bytes`).
- [X] T011 [P] [US1] Testes do pipeline em `tests/unit/search/test_fill_pipeline.py` (novo; motor falso; `ocr_tree` e PDFs da `tests/pdf_factory.py`):
  - `estimate_volume`: média do próprio cache com ≥ 50 páginas do motor, senão `DEFAULT_PAGE_BYTES`; fator do arquivo idem ([R4](research.md#r4-estimativa-do-volume));
  - conferência do teto: volume > 90% do teto → `FillCapacityError` com estimativa, teto e sugestão de `ocr.cache_max`, e **nenhuma** chamada ao motor (`data-model.md: FillEstimate.fits`); cabe no teto mas não no livre → `FillEstimate.bytes_to_evict` > 0; cabe no livre → 0 ([R5](research.md#r5-conferência-do-teto-90-do-teto));
  - `sample_tasks`: `min(páginas, 2 × processos, 16)` páginas, espalhadas por PDFs; `estimate_time`: média × restantes ÷ processos (`data-model.md: FillEstimate.sample_pages`, `FillEstimate.seconds_per_page`, `FillEstimate.seconds_estimated`) ([R6](research.md#r6-amostra-de-tempo));
  - `run_fill`: contagens do `FillReport` (`data-model.md: FillReport.pages_done`, `FillReport.pages_stored`) e do `FillEstimate` (`data-model.md: FillEstimate.pages_to_read`, `FillEstimate.pages_stored`, `FillEstimate.pages_not_needed`); páginas da amostra guardadas e não lidas de novo (SC-005a); segunda execução sem nenhuma chamada ao motor (SC-002); `--no-cache` refaz tudo (`data-model.md: FillEstimate.pages_redo`); `--dry-run` só lê a amostra e guarda o texto dela (`data-model.md: FillReport.dry_run`); sem páginas para ler → sem amostra, código 0; nenhum PDF → código 1; falha de OCR → código 3; `KeyboardInterrupt` no meio → `interrupted`, o já lido continua guardado, código 3 e a execução seguinte só lê o que faltou (SC-003); descarte do fim que tira páginas deste `fill` → `FillReport.evicted_from_run`;
  - nada é gravado fora do cache (e do `--log`): a árvore de entrada e a pasta de trabalho ficam iguais (SC-005);
  - cache inacessível (arquivo bloqueado ou pasta sem permissão, simulados) → erro de uso com a mensagem do contrato, antes do levantamento, nenhuma página lida;
  - Ctrl+C no levantamento → `FillReport.estimate` com o que foi levantado até ali, `interrupted`, nenhuma página passa pelo OCR.
- [X] T012 [P] [US1] Testes da saída em `tests/unit/report/test_fill_console.py` (novo): as linhas da estimativa, do aviso de texto antigo, do `--no-cache`, do `--dry-run`, de "Nenhuma página precisava de OCR", do resumo (com o lembrete da validade e o `spdf ocr clear --ocr-engine`), da interrupção, das falhas e do teto atingido no fim, como no [contrato](contracts/cli-ocr.md#saída); `-q` sem barras nem estimativa.
- [X] T013 [P] [US1] Testes de integração em `tests/integration/test_ocr_command.py` (novo; `python -m spdf`):
  - opções recusadas com a explicação e código 2: `-t`, `-o`, `--fuzzy`, `--csv`, `--from-csv`, `--no-ocr`; `--ocr` com "o OCR é sempre ligado" ([R12](research.md#r12-cli));
  - pasta de entrada inexistente → 2; `--log` dentro da entrada → 2; motor da configuração inexistente → 2 com a dica da configuração; `--ocr-engine windows,rapidocr` → 2 (FR-019);
  - com `ocr.engine` gravado na configuração, o `fill` usa esse motor e `--ocr-engine` vence (US1 cenário 5; com `needs_rapidocr` e `needs_windows_ocr`, ou conferindo a linha da estimativa com `--dry-run` numa pasta só com texto);
  - com `needs_windows_ocr` e `ocr_tree`: `spdf ocr fill -i` guarda a página escaneada (código 0); depois `spdf find -t "maria jose" -i ... --ocr` informa a página reaproveitada do cache e nenhuma nova (SC-001); um segundo `fill` diz "Nenhuma página precisava de OCR"; `--dry-run` mostra a estimativa e o tempo; a entrada fica intacta.

### Implementation for User Story 1

- [X] T014 [US1] Em `src/spdf/extraction/ocr/cache.py`: `stored_pages`, `average_page_bytes`, `text_bytes` e `count_since` (`data-model.md: OcrCache`), sem mudar o esquema nem a validade de hoje. Faz passar T009.
- [X] T015 [US1] Em `src/spdf/search/worker.py`: `survey_file(pdf_file, settings)` (camada de texto + `needs_ocr` + `stored_pages`, sem carregar o motor; [R2](research.md#r2-levantamento-sem-motor-e-sem-ocr)) e `fill_file(task, settings)` (`iter_listed_pages` com um `OcrContext` forçado nas páginas da tarefa, tempo só do OCR, texto guardado; [R3](research.md#r3-o-preenchimento-usa-o-mesmo-leitor-do-extract)). Faz passar T010.
- [X] T016 [US1] Em `src/spdf/search/fill_pipeline.py` (novo): `run_fill(options)`, `FillCapacityError`, `estimate_volume`, `estimate_time`, `sample_tasks`, calculando `data-model.md: FillEstimate.fits` (volume ≤ 90% do teto), `FillEstimate.bytes_to_evict`, `FillEstimate.pages_redo` e `FillReport.evicted_from_run` (com `count_since` antes e depois do descarte), com `DEFAULT_PAGE_BYTES` e `DEFAULT_FILE_FACTOR` medidos com a massa do `--scanned` e os dois motores (valores e medição anotados no docstring); reaproveita `open_log`, `files_to_process`, `ocr_settings`, `run_tasks` e `enforce_cache_limit` do `pipeline_common`; Ctrl+C como o `process_all` ([R1](research.md#r1-um-pipeline-próprio-para-o-fill), [R5](research.md#r5-conferência-do-teto-90-do-teto)–[R8](research.md#r8-ctrlc)); linhas do `--log` do [contrato](contracts/cli-ocr.md#--log-do-fill). Exportar em `src/spdf/search/__init__.py`. Faz passar T011.
- [X] T017 [US1] Em `src/spdf/report/fill_console.py` (novo, exportado em `src/spdf/report/__init__.py`): barra do levantamento (a de hoje), linhas da estimativa, barra por página com tempo restante ([R7](research.md#r7-progresso-e-mensagens)), resumo e avisos do [contrato](contracts/cli-ocr.md#saída). Faz passar T012.
- [X] T018 [US1] Em `src/spdf/cli/ocr_cmd.py`: subcomando `fill` com as opções do [contrato](contracts/cli-ocr.md#opções) (as de `src/spdf/cli/options.py`), configuração por `effective_extract_settings(ExtractRequest(ocr=True, ...))` ([R13](research.md#r13-configuração-e-opções)), validações na ordem do contrato com `src/spdf/cli/common.py`, `FillCapacityError` → código 2, e a classe Click que troca o "No such option" das opções de busca e saída pela explicação ([R12](research.md#r12-cli)). Faz passar T013.

**Checkpoint**: `spdf ocr fill` completo e testado sozinho (quickstart Q4 a Q10, Q16).

---

## Phase 4: User Story 2 - Ver os motores e o uso do cache por motor (Priority: P2)

**Goal**: `spdf ocr` mostra o que o `check-ocr` mostrava e uma linha por motor com texto guardado; `check-ocr` deixa de existir.

**Independent Test**: com páginas dos dois motores no cache, `spdf ocr` mostra as duas linhas de motor; `spdf check-ocr` dá comando desconhecido.

### Tests for User Story 2 ⚠️

- [X] T019 [P] [US2] Testes em `tests/unit/extraction/ocr/test_cache.py`: `stats()` com `CacheStats.engines` (um por motor, em ordem de nome, com páginas, soma dos textos e espaço aproximado; `data-model.md: EngineUsage.approx_bytes`); cache vazio ou inexistente → sem motores ([R9](research.md#r9-spdf-ocr-uso-por-motor)).
- [X] T020 [P] [US2] Testes em `tests/unit/search/test_ocr_admin.py`: `ocr_status` traz os motores do cache, inclusive um que não está instalado (FR-004).
- [X] T021 [P] [US2] Testes de integração em `tests/integration/test_ocr_command.py` (cache preparado com `OcrCache.put` no `SPDF_CACHE_DIR` do teste): `spdf ocr` com a saída do [contrato](contracts/cli-ocr.md#spdf-ocr) (motores, total, linhas por motor, caminho, aviso citando `spdf ocr clear`); motor em vigor pronto → 0, não pronto → 1; `spdf check-ocr` → comando desconhecido (código 2). Mover para cá os testes de situação de `tests/integration/test_check_ocr.py`, os do `clear-cache` sem mudança (a T026 os troca pelo `ocr clear`) e o teste de extração com o RapidOCR para `tests/integration/test_extract_ocr.py`; apagar `tests/integration/test_check_ocr.py`.

### Implementation for User Story 2

- [X] T022 [US2] Em `src/spdf/extraction/ocr/cache.py`, `stats()` com os motores (`GROUP BY engine`, espaço proporcional; `data-model.md: CacheStats.engines`); em `src/spdf/search/ocr_admin.py`, `ocr_status` repassa. Faz passar T019 e T020.
- [X] T023 [US2] Em `src/spdf/cli/ocr_cmd.py`, o callback do `ocr_app` mostra a situação quando não há subcomando (o código do `check_ocr` de hoje, com as linhas por motor) e sai com 0/1; em `src/spdf/cli/app.py`, remover o comando `check-ocr` (sem apelido); ajuda do `--ocr-engine` em `src/spdf/cli/options.py` cita `spdf ocr`; docstrings em `src/spdf/extraction/ocr/registry.py` e `src/spdf/shared/ocr.py`. Faz passar T021.

**Checkpoint**: `spdf ocr` substitui o `check-ocr` (quickstart Q1 a Q3, Q11).

---

## Phase 5: User Story 3 - Apagar o texto guardado, todo ou de um motor (Priority: P3)

**Goal**: `spdf ocr clear` apaga tudo como o `clear-cache`; com `--ocr-engine`, só aquele motor, compactando o arquivo; funciona com o cache aberto por outra execução.

**Independent Test**: com páginas dos dois motores, `spdf ocr clear --ocr-engine rapidocr` deixa 0 páginas do `rapidocr`, todas as do `windows`, e o arquivo menor (SC-004).

### Tests for User Story 3 ⚠️

- [X] T024 [P] [US3] Testes em `tests/unit/extraction/ocr/test_cache.py`:
  - `clear_engine`: só o motor pedido sai, os outros continuam válidos (`get` acha), o arquivo diminui, `ClearResult` com páginas e espaço (`data-model.md: ClearResult.pages`, `ClearResult.freed_bytes`); motor sem texto → 0 páginas e compactação se houver espaço livre ([R10](research.md#r10-ocr-clear---ocr-engine));
  - `clear()` com o arquivo aberto por outra conexão (simulando outra execução) apaga as linhas e compacta em vez de apagar os arquivos ([R11](research.md#r11-ocr-clear-sem-opção)); compactação impossível → `ClearResult.compacted` `False`.
- [X] T025 [P] [US3] Testes em `tests/unit/search/test_ocr_admin.py`: `clear_ocr_cache(engine)` e `clearable_engine_names()` (instalados ∪ com texto guardado); nome fora dessa lista → `ValueError` com os nomes.
- [X] T026 [P] [US3] Testes de integração em `tests/integration/test_ocr_command.py`: `spdf ocr clear` (tudo, espaço liberado; cache vazio → "Nenhum texto guardado."); `--ocr-engine rapidocr` com as mensagens do [contrato](contracts/cli-ocr.md#spdf-ocr-clear) e `spdf ocr` depois só com o `windows`; motor sem texto → mensagem e 0; `xyz` → 2 com os nomes, nada apagado; `spdf clear-cache` → comando desconhecido (código 2).

### Implementation for User Story 3

- [X] T027 [US3] Em `src/spdf/extraction/ocr/cache.py`: `clear_engine(engine) -> ClearResult` e `clear() -> ClearResult` com a limpeza por linhas quando o arquivo estiver em uso. Faz passar T024.
- [X] T028 [US3] Em `src/spdf/search/ocr_admin.py`: `clear_ocr_cache(engine=None) -> ClearResult` e `clearable_engine_names()`; em `src/spdf/search/config_admin.py`, a mensagem do `ocr.cache_max` cita `spdf ocr clear`. Faz passar T025.
- [X] T029 [US3] Em `tests/architecture/test_core_dependencies.py` (ou um teste novo em `tests/architecture/`), conferir que nenhum arquivo de `src/spdf` cita `check-ocr` nem `clear-cache` (SC-006). Em `src/spdf/cli/ocr_cmd.py`, subcomando `clear` com `--ocr-engine` e as mensagens e códigos do [contrato](contracts/cli-ocr.md#spdf-ocr-clear); em `src/spdf/cli/app.py`, remover o comando `clear-cache` (sem apelido). Faz passar T026.

**Checkpoint**: as três histórias completas; nenhum comando ou mensagem cita `check-ocr` ou `clear-cache` (SC-006).

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T030 [P] Benchmark em `tests/benchmark/test_throughput.py`: um `fill` sem nada a ler (cache já preenchido com o motor falso, ou massa só com texto) leva no máximo o dobro de um `find` sem OCR na mesma massa (SC-002).
- [X] T031 [P] Documentação:
  - `docs/CLI.md`: tabela de comandos com `ocr`; seção `spdf ocr` (situação, `clear`, `fill` com opções, estimativa, `--dry-run`, teto, códigos) no lugar de `check-ocr`/`clear-cache`; todas as referências aos nomes antigos;
  - `docs/adr/0014-comando-ocr.md` (novo) e uma linha "Atualização (0.8.0)" nas ADRs 0006, 0010, 0011 e 0012 ([R14](research.md#r14-documentação-adr-e-versão)); índice em `docs/adr/README.md`;
  - `docs/ARQUITETURA.md`: §3 (métodos novos do cache), §6 (linha do `ocr fill`), §9 (arquivos novos);
  - `README.md` (utilitários, privacidade) e `docs/ROADMAP.md` (011 implementada).
- [X] T032 Versão `0.8.0` em `src/spdf/__init__.py` e entrada no `CHANGELOG.md` (Added: `spdf ocr fill`, uso por motor, `ocr clear --ocr-engine`; Changed: `check-ocr` → `spdf ocr`, `clear-cache` → `spdf ocr clear`, sem apelidos; `ocr clear` funciona com o cache em uso).
- [ ] T033 Revisão dos Princípios I e III: buscar gravações (`open(`, `makedirs`, `mkdir`, `os.remove`, `check_write_target`, `put`, `DELETE`) nos arquivos novos e alterados e confirmar que o `fill` só grava no cache e no `--log`, e que toda falha aparece no resumo; registrar em `specs/011-ocr-command/checklists/validation.md`.
- [ ] T034 Validação final em `specs/011-ocr-command/checklists/validation.md`: `pytest` inteiro, `lint-imports`, `compileall -W error` em `src`, `tests` e `scripts`, e os cenários Q1 a Q16 do [quickstart](quickstart.md), com o resultado de cada um, incluindo o tempo da amostra com os dois motores (SC-005a: ≤ 1 min).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: começa já; só o quickstart, o benchmark e a medição dos padrões da T016 dependem dela.
- **Foundational (Phase 2)**: começa já; bloqueia todas as histórias.
- **US1 (Phase 3)**: depende da Fase 2.
- **US2 (Phase 4)**: depende da Fase 2; independente da US1.
- **US3 (Phase 5)**: depende da Fase 2; independente da US1 e da US2 (mesmos arquivos `cache.py`, `ocr_admin.py`, `ocr_cmd.py` e `test_ocr_command.py`: não em paralelo com elas).
- **Polish (Phase 6)**: depois das três histórias (a documentação e a versão descrevem o comando completo).

### Within Each Phase

- Testes primeiro (devem falhar), depois a implementação na ordem: `shared` → `extraction` → `search` → `report` → `cli`.
- Tarefas no mesmo arquivo não são paralelas entre si (ex.: T014, T022 e T027 em `cache.py`; T018, T023 e T029 em `ocr_cmd.py`).

### Parallel Opportunities

- Fase 2: T002, T003 e T004 juntos; depois T005 e T006 (arquivos diferentes); T007 e T008 em sequência (`app.py`).
- US1: T009 a T013 juntos; depois T014 → T015 → T016 → T017 → T018.
- Fase 6: T030 e T031 juntos.

---

## Parallel Example: User Story 1

```bash
# Testes da US1 juntos:
Task: "T009 Testes do cache em tests/unit/extraction/ocr/test_cache.py"
Task: "T010 Testes do worker em tests/unit/search/test_worker_fill.py"
Task: "T011 Testes do pipeline em tests/unit/search/test_fill_pipeline.py"
Task: "T012 Testes da saída em tests/unit/report/test_fill_console.py"
Task: "T013 Testes de integração em tests/integration/test_ocr_command.py"

# Depois, em sequência (dependem uns dos outros):
Task: "T014 cache.py" → "T015 worker.py" → "T016 fill_pipeline.py" → "T017 fill_console.py" → "T018 ocr_cmd.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Fase 1 e Fase 2 (base).
2. US1: `spdf ocr fill` completo.
3. **Parar e validar**: quickstart Q4 a Q10 e Q16.

### Incremental Delivery

1. Base + US1 → MVP (o `check-ocr` e o `clear-cache` ainda existem).
2. US2 → `spdf ocr` com o uso por motor; sai o `check-ocr`.
3. US3 → `ocr clear` com `--ocr-engine`; sai o `clear-cache`.
4. Polish → documentação, ADR 0014, versão 0.8.0, validação.

---

## Notes

- **[P]** = arquivos diferentes, sem dependência pendente.
- Commits no padrão Conventional Commits, em inglês, por tarefa ou grupo lógico (ex.: `feat(ocr): fill the OCR cache ahead of time (011 US1)`).
- Nada de merge na `main` sem pedido do usuário.
