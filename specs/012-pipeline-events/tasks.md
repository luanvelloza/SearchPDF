---

description: "Task list for feature 012 — pipeline events, cancellation and confirmation"
---

# Tasks: Eventos e cancelamento nos pipelines

**Input**: Design documents from `specs/012-pipeline-events/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/events.md](contracts/events.md), [contracts/cli-unchanged.md](contracts/cli-unchanged.md), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI; SC-001 a SC-007). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- **O teste de ouro é gravado com o código da 0.9.0, antes de qualquer mudança em `src/`.** Depois disso, a referência nunca é regravada nesta etapa. Um caso que mudar é defeito da refatoração ([R11](research.md#r11-saída-idêntica-teste-de-ouro)).
- **OCR nos testes:** motor falso (`tests/fake_ocr.py`), com `monkeypatch.setattr(worker, "_engine", ...)` e `-w 1` quando o teste roda no mesmo processo. Os testes com vários processos (`-w 2`) usam PDFs com texto ou o motor falso registrado num módulo importável pelos processos (ver T030).
- **Integridade:** todo teste com PDFs de origem usa as fixtures de integridade (`sample_tree`, `clean_tree`, `ocr_tree`): o hash da entrada é conferido no fim (FR-019).

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: RunControl.cancel` apontam para a definição canônica; a ordem e o JSON dos avisos estão em [contracts/events.md](contracts/events.md).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**:
  - **US1:** a CLI continua igual;
  - **US2:** outro apresentador acompanha;
  - **US3:** cancelar sem Ctrl+C;
  - **US4:** confirmar antes das etapas longas.

---

## Phase 1: Setup (referência da 0.9.0)

**Purpose**: congelar o comportamento atual antes de mexer no código.

**⚠️ CRITICAL**: T001 a T003 são feitos e commitados **antes** de qualquer mudança em `src/`.

- [X] T001 Criar o teste de ouro em `tests/golden/`.
  - **Onde roda:** no mesmo processo, pelo `typer.testing.CliRunner` sobre `spdf.cli.app`, com `COLUMNS=200` e `PYTHONIOENCODING=utf-8` fixos (`monkeypatch.setenv`, como o `run_spdf`), para as tabelas do Rich não dependerem da máquina; sem terminal: as barras do Rich não aparecem, como num agendador.
  - **`cases.py`:** os 31 casos de [contracts/cli-unchanged.md §3](contracts/cli-unchanged.md#3-prova-teste-de-ouro), cada um com nome, argumentos da CLI, árvore de entrada e preparação. A árvore vem de `tests/pdf_factory.py` e das árvores de `tests/conftest.py`. A preparação faz:
    - o motor falso, pelo `registry.discover_engines` e pelo `worker._engine`, com `-w 1`;
    - os PDFs só na nuvem, pelo `scanner.is_cloud_only` / `listing.is_cloud_only`;
    - a interrupção: o `KeyboardInterrupt` no 2º `process_file` / `process_listed` / `fill_file`, como em `tests/integration/test_interrupt.py`;
    - datas fixas no `started_at`.
  - **`normalize.py`:**
    - pasta temporária → `<TMP>`;
    - tempo decorrido ("em 1,2 s", "0:00:01") → `<T>`;
    - data e hora → `<DATA>`;
    - nome da pasta de resultado `spdf_*` → `<RUN>`;
    - fins de linha → `\n`.
  - **`test_golden.py`:** para cada caso, compara saída padrão, saída de erro, código, lista ordenada dos arquivos gerados (caminhos relativos), `relatorio.csv`, lista do `find --csv` e log com os arquivos de `tests/golden/expected/<caso>/`. Um caso sem referência **falha**; ele não é gravado.
- [X] T002 Criar `tests/golden/record.py`, um script, fora do pytest, que grava `tests/golden/expected/<caso>/{stdout,stderr,code,files,report_csv,find_csv,log}.txt` com o código atual. Rodar **uma vez** (`uv run python -m tests.golden.record`) com o código da 0.9.0.
  - **Conferir à mão** três referências (um `extract`, um `find --files-only` e um `ocr fill` interrompido) contra a saída real do `spdf` no terminal.
  - **`uv run pytest tests/golden`** fica verde.
  - **Commit isolado:** `test(golden): record the 0.9.0 output before the 012 refactor`.
- [X] T003 [P] Medir o benchmark da 0.9.0. Rodar `uv run pytest -m benchmark -s` 3 vezes no código atual e anotar as páginas por segundo (mediana) em `specs/012-pipeline-events/checklists/benchmark.md`, com a data e a máquina. Essa é a base do SC-007.

**Checkpoint**: referência gravada e commitada; nada em `src/` mudou.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: os tipos da interface, o emissor e a separação do `report` em dados e apresentação.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase. A saída da CLI não muda (teste de ouro verde ao fim de cada tarefa).

- [X] T004 [P] Testes da conversão em `tests/unit/shared/test_events_json.py`:
  - **Ida e volta igual** (`event_from_json(event_to_json(e)) == e`) para **cada** tipo do registro de `spdf.shared.events`, com um exemplo preenchido de cada um. A lista é tirada do próprio registro, para um tipo novo sem exemplo falhar.
  - **Exemplos que cobrem:**
    - `RunFinished.report` com `matches` (tupla de `(PdfFile, Match)`), `failures`, `exports`, `list_issues`, `elapsed`, `output_run_dir`;
    - `FileResult.out_of_range` (tupla de `(ListedPage, int)`);
    - `FillFinished.report` com `FillReport.declined`;
    - caminhos com acento, espaço e mais de 260 caracteres (`\\?\`);
    - `float` com casas decimais;
    - `None` nos campos opcionais.
  - **O JSON dos campos:**
    - `timedelta` sai em microssegundos inteiros;
    - `Enum`, pelo nome;
    - `Path` / `PurePath`, como texto;
    - todo JSON tem `"kind"`.
  - **Erro:** `kind` desconhecido → `ValueError`.
  - **Tipos dos campos:** um teste percorre as anotações de cada aviso (recursivamente nos registros) e falha se algum tipo estiver fora da tabela de [R2](research.md#r2-forma-dos-avisos-e-conversão-para-json).
- [X] T005 [P] Testes do controle em `tests/unit/shared/test_run_control.py`:
  - `data-model.md: RunControl.cancelled` começa falso;
  - o primeiro `data-model.md: RunControl.cancel` fixa `data-model.md: RunControl.reason`, e os seguintes não mudam nada (FR-012);
  - `cancel` chamado de outra thread (`threading.Thread`) é visto na thread principal;
  - `NullListener.ask` devolve `True`, e `notify` não faz nada.
- [X] T006 Implementar `src/spdf/shared/events.py` e exportar os nomes em `src/spdf/shared/__init__.py`. Faz passar T004 e T005.
  - **Os tipos** (todos em `data-model.md`):
    - `Phase` e `StopReason`;
    - os 13 avisos de `data-model.md: Event`, com os campos da tabela, incluindo `data-model.md: RunFinished.exit_code` e `data-model.md: FillFinished.exit_code`;
    - as 2 perguntas de `data-model.md: Question`;
    - `RunListener` (Protocol), `NullListener`, `RunControl` (`data-model.md: RunControl.cancel`, `RunControl.cancelled`, `RunControl.reason`; sobre `threading.Event`) e `ListenerError` (`data-model.md: ListenerError.original`, `data-model.md: ListenerError.report`).
  - **A conversão:** `event_to_json` / `event_from_json`, com o registro por `kind`. Só a biblioteca padrão e `spdf.shared.contracts`.
  - **Em `src/spdf/shared/contracts.py`:** `data-model.md: FillReport.declined` (padrão `False`).
- [X] T007 [P] Teste de arquitetura em `tests/architecture/test_events_module.py`: `spdf/shared/events.py` só importa a biblioteca padrão e `spdf.shared.contracts`. Usar `ast` sobre o arquivo e `sys.stdlib_module_names`.
- [X] T008 Mover o `RunAccumulator` (e o `lines_label`/`_issue_key` se só ele usar) de `src/spdf/report/console.py` para `src/spdf/report/accumulator.py` ([R4](research.md#r4-o-terminal-como-ouvinte)).
  - **`src/spdf/report/__init__.py`:** passa a exportar só dados e CSV: `RunAccumulator`, `REPORT_NAME`, `write_csv`, `FIND_COLUMNS`, `write_find_csv`, `format_bytes`, `format_int`. Mover estes dois últimos, que hoje estão no `console.py`, para `src/spdf/shared/formatting.py`. **Não** importa mais `console` nem `fill_console`.
  - **Quem importa `ConsoleUI` / `FillConsole`:** passa a importar dos submódulos (`spdf.report.console`, `spdf.report.fill_console`). Isso vale para `src/spdf/search/*.py`, `src/spdf/cli/*.py` e `tests/`.
  - **Resultado:** suíte e ouro verdes, sem nenhuma mudança de saída.
- [X] T009 [P] Ouvinte de teste em `tests/listeners.py`: `RecordingListener`.
  - **Guarda:** os avisos e as perguntas, em ordem.
  - **`kinds()`:** a sequência de `kind`.
  - **Respostas programadas:** `answers={"confirm_ocr": False}`, padrão `True`.
  - **`cancel_on`:** com `(kind, n, control, reason)`, chama `control.cancel(reason)` ao receber o n-ésimo aviso daquele tipo.
  - **`fail_on`:** com `(kind, exc)`, levanta `exc` ao receber aquele aviso.
- [X] T010 [P] Testes do emissor em `tests/unit/search/test_event_emitter.py`, com `RecordingListener` e `RunControl`:
  - `notify` repassa em ordem;
  - uma exceção do ouvinte vira `control.cancel(StopReason.LISTENER_ERROR)`, guarda a exceção (`data-model.md: ListenerError.original`) e o ouvinte não é mais chamado;
  - `KeyboardInterrupt` vindo do ouvinte **não** é engolido;
  - `stopping_once()` emite `stopping` uma vez só, e só se `control.cancelled`;
  - `page(...)` descarta o andamento de um arquivo já marcado como terminado (`finished(rel)`).
- [X] T011 Implementar `EventEmitter` em `src/spdf/search/pipeline_common.py`. Ver `data-model.md: EventEmitter` e [R10](research.md#r10-erro-no-ouvinte); o log registra `listener-error` com a exceção. Faz passar T010.

**Checkpoint**: tipos e emissor prontos; a CLI se comporta como na 0.9.0 (ouro verde).

---

## Phase 3: User Story 1 - A linha de comando continua exatamente igual (Priority: P1) 🎯 MVP

**Goal**: os quatro pipelines passam a emitir avisos, e o terminal vira um ouvinte (`ConsoleListener`). A saída da CLI continua idêntica em todos os modos, e o `search` não importa mais o terminal.

**Independent Test**: `uv run pytest tests/golden` (31 casos idênticos à 0.9.0) e `uv run lint-imports` com o contrato novo `KEPT`.

> O Ctrl+C mais rápido (cenário 3 da US1) vem do mecanismo da US3. Nesta fase, o Ctrl+C mantém mensagens, resumo e código de hoje (casos de ouro 14, 21, 26 e 30).

### Tests for User Story 1 ⚠️

- [X] T012 [P] [US1] Testes do adaptador em `tests/unit/report/test_console_listener.py`. Para cada aviso, o `ConsoleListener` chama o método certo do `ConsoleUI` / `FillConsole` com os argumentos certos (dublê que grava as chamadas), conforme a tabela de [R3](research.md#r3-quais-avisos-existem):
  - **Avisos que o terminal ignora:** `run_started`, `page_progress` e `stopping` não geram chamada;
  - **`processing_started`:** `phase=FILES|SURVEY` → `start(total)`; `phase=SAMPLE` → `start_pages(total, "Medindo o tempo (amostra)")`; `phase=FILL` → `start_pages(total, "Passando o OCR")`;
  - **`file_finished`:** → `advance(result)`;
  - **`run_finished`:**
    - no `extract` e na lista: `dry_run_table` (só com `dry_run`) + `summary(report, skip_cloud=..., dry_run=...)`;
    - no `find`: `find_table(report, term, input_dir)` + `find_summary(report, skip_cloud=...)`, com `show_found` e `files_only` ligados como hoje;
  - **`fill_finished`:** → `fill_summary`;
  - **`ask`:** devolve `True` e não escreve nada.
- [X] T013 [P] [US1] Contrato novo do import-linter em `pyproject.toml` (tipo `forbidden`, [R12](research.md#r12-regras-de-arquitetura)):
  - **Origem:** `spdf.search`, `spdf.shared`, `spdf.extraction`, `spdf.discovery`, `spdf.matching`, `spdf.export` e `spdf.config`;
  - **Proibidos:** `spdf.report.console`, `spdf.report.fill_console`, `spdf.report.console_listener` e `rich`.

  `tests/architecture/test_import_contracts.py` já roda o `lint-imports`, e o contrato **falha** até a T020.

### Implementation for User Story 1

- [X] T014 [US1] Criar `src/spdf/report/console_listener.py` com `ConsoleListener(command, verbosity, *, term=None, input_dir=None, files_only=False)`. Ele cria o `ConsoleUI` ou o `FillConsole`, como os pipelines fazem hoje, e traduz cada aviso (`data-model.md: RunListener`). Faz passar T012.
- [X] T015 [US1] Em `src/spdf/search/pipeline_common.py`, trocar o `ui` pelo `EventEmitter`:
  - **`files_to_process(options, acc, emitter)`:** emite `cloud_files_found` (`data-model.md: CloudFilesFound.count`, `.bytes`, `.skip`) no lugar de `ui.cloud_warning`. Emite só quando há PDF só na nuvem ([contracts/events.md §2](contracts/events.md#2-ordem-dos-avisos)); com `count=0` o `cloud_warning` de hoje já não escrevia nada, então o terminal não muda.
  - **`process_all(..., emitter, ...)`:** emite `processing_started(FILES, total)`, `file_finished(result)` por resultado e `processing_finished` no `finally`.
  - **O Ctrl+C** continua pelo `except KeyboardInterrupt` de hoje nesta fase.
- [X] T016 [US1] Em `src/spdf/search/extract_pipeline.py`, `run_extract(options, listener=None, control=None)`.
  - **Emissor:** cria o `EventEmitter` (sem ouvinte, o `NullListener`; sem controle, um `RunControl()` novo).
  - **Avisos:** `run_started(command="extract", input_dir)`, emitido **depois** de `open_log` e da guarda da entrada (uma execução recusada não emite nenhum aviso), e, no fim, `run_finished(report, exit_code=report.exit_code(), skip_cloud=options.skip_cloud, dry_run=options.dry_run)`.
  - **Fim:** se o emissor guardou um erro do ouvinte, levanta `ListenerError` depois do aviso final.
  - **Imports:** remove a importação do `ConsoleUI`.
- [X] T017 [US1] O mesmo em `src/spdf/search/find_pipeline.py` (`run_find`, `command="find"`) e em `src/spdf/search/list_pipeline.py` (`run_extract_list(options, plan, listener=None, control=None)`, `command="extract_list"`). A lista emite o `cloud_files_found` no ponto em que hoje chama `ui.cloud_warning`.
- [X] T018 [US1] Em `src/spdf/search/fill_pipeline.py`, `run_fill(options, listener=None, control=None)`. O `_Run` recebe o emissor no lugar do `FillConsole` e emite:
  - `run_started(command="fill")`, depois de `_ocr_settings` (motor e cache validados);
  - `processing_started(SURVEY, total)` + `survey_finished(result)` + `processing_finished`;
  - `fill_estimated(estimate, engine, no_cache)`;
  - `processing_started(SAMPLE|FILL, páginas)` + `fill_file_finished(result, pages)` + `processing_finished`;
  - `time_estimated(estimate)`;
  - `fill_finished(report, exit_code, skip_cloud)`.

  A ordem é a de [contracts/events.md §2](contracts/events.md#2-ordem-dos-avisos). O `_collect` mantém o `except KeyboardInterrupt` nesta fase.
- [X] T019 [US1] CLI: em `src/spdf/cli/app.py` (`extract`, `extract --from-csv`, `find`) e em `src/spdf/cli/ocr_cmd.py` (`fill`), criar o `ConsoleListener` com o contexto do comando e passá-lo a `run_*`.
  - **`ListenerError`** é tratado em `_run_checked` e no `fill`: escreve `✖ Erro ao mostrar o andamento: <tipo>: <mensagem>` na saída de erro e sai com o código 3 ([contracts/events.md §6](contracts/events.md#6-ouvinte-com-erro)).
- [X] T020 [US1] Atualizar os testes que chamam `run_*` direto e conferem a saída:
  - `tests/integration/test_find.py`;
  - `tests/integration/test_extract_from_csv.py`;
  - `tests/unit/report/test_fill_console.py`;
  - os outros que usam `capsys` com `run_*`.

  Eles passam a passar `listener=ConsoleListener(...)`. **Só a chamada muda; nenhuma mensagem esperada muda (SC-001).** Confirmar: `uv run pytest`, `uv run pytest tests/golden` e `uv run lint-imports` (T013 agora `KEPT`) verdes.

**Checkpoint**: MVP. A CLI é idêntica à 0.9.0, e o `search` não depende do terminal.

---

## Phase 4: User Story 2 - Outro apresentador acompanha uma execução (Priority: P2)

**Goal**: um ouvinte qualquer recebe, em ordem, tudo o que acontece, incluindo o andamento por página com OCR. Sem ouvinte, nada é mostrado.

**Independent Test**: `uv run pytest tests/integration/test_events_order.py tests/unit/shared/test_events_json.py`.

### Tests for User Story 2 ⚠️

- [X] T021 [P] [US2] Testes em `tests/integration/test_events_order.py`, com `RecordingListener`:
  - **Ordem:** a de [contracts/events.md §2](contracts/events.md#2-ordem-dos-avisos) no `extract`, no `find`, no `extract --from-csv` e no `ocr fill`. Inclui o caso sem nenhum PDF (`processing_started(total=0)`) e o caso com PDFs só na nuvem.
  - **Contagens e códigos:** um `file_finished` por PDF processado; `run_finished.exit_code` igual ao código da CLI no mesmo caso.
  - **Resumo montado só dos avisos (SC-003):** os números de `files_found`, `files_verified`, `pages_verified`, encontrados e falhas, contados dos `file_finished`, batem com o relatório do aviso final nos 31 casos. Em `tests/golden/test_golden.py`, a criação do `ConsoleListener` na CLI é trocada (monkeypatch) por um ouvinte que **grava os avisos e os repassa** ao `ConsoleListener`; a comparação da saída continua a mesma. Não dá para fazer isso na T001: antes da refatoração o ouvinte não existe.
  - **Execução recusada** (saída dentro da entrada → `GuardViolation`): o `RecordingListener` não recebe nenhum aviso.
  - **Ouvinte lento** (espera de 50 ms em cada aviso, `-w 2`): a mesma ordem, nenhum aviso perdido e o mesmo relatório.
  - **Sem ouvinte:** `run_*` sem `listener` não escreve nada (`capsys` vazio) e devolve o mesmo relatório (cenário 4 da US2).
  - **Cada aviso recebido** vai e volta pelo JSON igual.
- [X] T022 [P] [US2] Testes do andamento por página, no mesmo arquivo (T021), com o motor falso e `-w 1`:
  - `page_progress` só para PDFs lidos com OCR; nenhum sem `--ocr` (`data-model.md: PageProgress.done` entre 1 e `data-model.md: PageProgress.total`);
  - nenhum `page_progress` de um arquivo depois do `file_finished` dele;
  - o último `page_progress` de cada PDF com OCR tem `done == total`;
  - no `fill`, o total é o das páginas da tarefa; na lista, o das páginas pedidas.
- [X] T023 [P] [US2] Teste em `tests/unit/extraction/test_page_groups.py`: `iter_page_groups(pdf, ocr, on_total=f)` chama `f(n)` uma vez, com o número de páginas, ao abrir o PDF. Sem `on_total`, o comportamento é o de hoje.

### Implementation for User Story 2

- [X] T024 [US2] Em `src/spdf/extraction/pdf_text.py`, o parâmetro opcional `on_total` em `iter_page_groups`. Faz passar T023.
- [X] T025 [US2] Em `src/spdf/search/worker.py`, o andamento por página ([R7](research.md#r7-andamento-por-página)):
  - **Estado do processo:** `init_worker(cancel_event=None, progress_queue=None)` guarda os dois em variáveis do módulo (mantendo o `SIGINT` ignorado) e chama `progress_queue.cancel_join_thread()`.
  - **Envio:** uma função interna `_report_page(rel, page, done, total)` põe a tupla na fila (`data-model.md: PageProgress.relative_path`, `PageProgress.page`, `PageProgress.done`, `PageProgress.total`), ou chama o callback do processo principal com `-w 1`. Faz no máximo um envio a cada 0,25 s por processo, mais o da última página.
  - **Onde:** `process_file` (total pelo `on_total`), `process_listed` (total = páginas pedidas) e `fill_file` (total = páginas da tarefa) chamam `_report_page` só quando a página passa pelo OCR.
- [X] T026 [US2] Em `src/spdf/search/pipeline_common.py`:
  - **Com vários processos,** `run_tasks(func, items, args, workers, emitter=None)`:
    - cria um `multiprocessing.Queue` e um `multiprocessing.Event` e os passa pelo `ProcessPoolExecutor(initializer=init_worker, initargs=(event, queue))`;
    - troca o `wait(FIRST_COMPLETED)` por `wait(..., timeout=0.1)`;
    - a cada volta, esvazia a fila (`get_nowait`) para `emitter.page(...)`.
  - **Com `-w 1`,** liga o callback de `_report_page` ao `emitter.page` durante a execução.
  - **Ao terminar um resultado,** `emitter.finished(rel)`.

  Os quatro pipelines passam o emissor. Faz passar T021 e T022; ouro verde.

**Checkpoint**: US1 e US2 funcionam; a interface de acompanhamento da 013 está pronta.

---

## Phase 5: User Story 3 - Cancelar sem Ctrl+C (Priority: P3)

**Goal**: `control.cancel(...)` (de outra thread) e o Ctrl+C param depois da página em andamento com OCR, ou do arquivo sem OCR. O efeito é o mesmo do Ctrl+C de hoje: aviso `stopping`, código 3, nenhum PDF parcial, nada sobrando. A execução seguinte lê só o que faltou.

**Independent Test**: `uv run pytest tests/integration/test_cancel.py tests/integration/test_listener_error.py tests/integration/test_interrupt.py`.

### Tests for User Story 3 ⚠️

- [X] T027 [P] [US3] Testes em `tests/integration/test_cancel.py`, com `-w 1`, motor falso e `RecordingListener(cancel_on=...)`:
  - **Cancelar no meio de um PDF com OCR** (no `page_progress` com `page=3` de um PDF escaneado de 6 páginas):
    - o motor falso não é chamado para as páginas 4 a 6;
    - o PDF aparece com `FailureReason.INTERRUPTED` e `detail` vazio;
    - nenhum PDF dele na pasta de resultado; `report.interrupted`; código 3;
    - `stopping` antes de `processing_finished`, uma vez só.
  - **Retomada (SC-005b):** um `extract --ocr` seguinte chama o motor só para as páginas 4 a 6 (contagem de chamadas); o mesmo com `ocr fill` seguido de `ocr fill`.
  - **Sem OCR:** o cancelamento no 1º `file_finished` termina o arquivo atual e não começa outro.
  - **Pedidos repetidos e Ctrl+C junto (FR-012):** cancelar 3 vezes, e um `KeyboardInterrupt` depois do pedido, dão um resumo só.
  - **Antes de qualquer PDF começar** (cancelar no `processing_started`): todos os PDFs ficam interrompidos; código 3.
  - **Durante a descoberta** (com um `discover` lento simulado): os PDFs já descobertos ficam interrompidos ([R13](research.md#r13-ctrlc-fora-do-processamento)).
  - **Depois do fim:** sem efeito.
  - **Igual ao Ctrl+C (SC-005):** os mesmos arquivos gerados, as mesmas linhas no `relatorio.csv` e o mesmo código do Ctrl+C no mesmo ponto.
- [X] T028 [P] [US3] Testes com vários processos em `tests/integration/test_cancel.py` (`-w 2`). Com PDFs com texto (sem OCR), cancelar de outra thread (`threading.Timer`) no meio do lote:
  - o resultado tem interrompidos e código 3;
  - `stopping` chega em até 1 s depois do pedido;
  - o `run_extract` volta em até 5 s;
  - depois, nenhum processo filho do pool continua vivo (`multiprocessing.active_children()` vazio).
- [X] T029 [P] [US3] Testes em `tests/integration/test_listener_error.py`, com `RecordingListener(fail_on=...)`:
  - **Falha num `file_finished`:**
    - `run_*` levanta `ListenerError` (`data-model.md: ListenerError.original`, `data-model.md: ListenerError.report` com `interrupted`);
    - o log tem `listener-error`;
    - nenhum processo sobrando com `-w 2`.
  - **Falha no `ask`:** o mesmo.
  - **Pela CLI** (ouvinte trocado por um que falha, via monkeypatch do `ConsoleListener`): a mensagem `✖ Erro ao mostrar o andamento: ...` na saída de erro e o código 3.
  - **Entrada:** intacta em todos os casos.

### Implementation for User Story 3

- [X] T030 [US3] Em `src/spdf/search/worker.py`, a conferência entre páginas ([R6](research.md#r6-parar-depois-da-página-em-andamento)):
  - **Onde:** `process_file`, `process_listed` e `fill_file` conferem, **antes de cada página com OCR**, o evento do processo, ou o `RunControl` com `-w 1` (ligado pelo `run_tasks`).
  - **Com um pedido,** devolvem um resultado parcial:
    - `FileResult` sem `matches`, com `data-model.md: FileResult.failure` = `FileFailure(rel, FailureReason.INTERRUPTED)`;
    - `FillFileResult` com `data-model.md: FillFileResult.pages_done` e `data-model.md: FillFileResult.text_bytes` das páginas já guardadas e a mesma falha.
  - **Log:** `interrupted <rel> page=<n> of=<total>`.
  - **Teste com vários processos:** se for preciso o motor falso em `-w 2`, criar `tests/fake_ocr_plugin.py` registrado por variável de ambiente lida em `init_worker` **só nos testes**. Senão, manter o T028 sem OCR.
- [X] T031 [US3] Em `src/spdf/search/pipeline_common.py` (`run_tasks`), o cancelamento ([R5](research.md#r5-pedido-de-cancelamento-runcontrol)):
  - **Ligação:** a cada volta do laço, se `control.cancelled`, `mp_event.set()`, `emitter.stopping_once()`, para de mandar tarefas e cancela as que não começaram (`future.cancel()`). Continua recolhendo as que estão em andamento.
  - **Ctrl+C:** um `KeyboardInterrupt` no laço vira `control.cancel(StopReason.INTERRUPT)` e o laço continua; um segundo Ctrl+C é absorvido do mesmo jeito.
  - **Com `-w 1`:**
    - confere o controle antes de cada item;
    - um `KeyboardInterrupt` vindo de `func(item)` vira `cancel(INTERRUPT)`, e o item não é entregue (fica como interrompido, como hoje);
    - o `stopping` sai pela conferência entre páginas.
  - **Fechamento:** `pool.shutdown(wait=True, cancel_futures=True)`, que agora só espera páginas.
- [X] T032 [US3] Nos pipelines, trocar o `except KeyboardInterrupt` pela conferência de `control.cancelled` depois de recolher os resultados:
  - `process_all` (`src/spdf/search/pipeline_common.py`);
  - `_collect` e `_survey` (`src/spdf/search/fill_pipeline.py`);
  - `run_extract_list` (`src/spdf/search/list_pipeline.py`).

  `acc.interrupted` / `self.interrupted` vêm de `control.cancelled`, e a marcação dos não processados como interrompidos fica como está. Em `files_to_process`, conferir o controle a cada arquivo descoberto: com pedido, para a descoberta, e os descobertos viram interrompidos. Faz passar T027, T028 e T029; `tests/integration/test_interrupt.py` e ouro (casos 14, 21, 26, 30) verdes, sem mudar mensagens.
- [X] T033 [US3] Erro do ouvinte como interrupção: o `EventEmitter` (T011) já cancela. Conferir que os quatro pipelines levantam `ListenerError` **depois** de gravar o resultado e de fechar o log, e que o `fill` também fecha o cache. Faz passar T029.

**Checkpoint**: cancelamento, Ctrl+C por página e erro no ouvinte funcionam; a CLI continua idêntica.

---

## Phase 6: User Story 4 - Confirmar antes das etapas longas (Priority: P4)

**Goal**: o pipeline pergunta antes de baixar da nuvem (4 comandos) e antes do OCR restante (`fill`). "Não" tem o efeito de `--skip-cloud` / `--dry-run`, e a CLI responde "sim".

**Independent Test**: `uv run pytest tests/integration/test_confirmations.py`.

### Tests for User Story 4 ⚠️

- [ ] T034 [P] [US4] Testes em `tests/integration/test_confirmations.py`, com `RecordingListener(answers=...)` e PDFs simulados só na nuvem (`is_cloud_only` com monkeypatch):
  - **Nuvem com "não" (SC-006):** nos 4 comandos, o resultado é igual ao da mesma execução com `--skip-cloud`: mesmas falhas `CLOUD_SKIPPED`, mesmo código, mesmos arquivos gerados, e `data-model.md: RunFinished.skip_cloud` verdadeiro. A pergunta leva `data-model.md: ConfirmCloudDownload.count` e `.bytes` corretos.
  - **Nuvem sem pergunta:** com `--skip-cloud` ou sem PDF só na nuvem, nenhum `confirm_cloud_download`.
  - **OCR do `fill` com "não":** o resultado é igual ao de `ocr fill --dry-run`: a amostra guardada, o mesmo resumo e código, `data-model.md: FillReport.dry_run` verdadeiro, `data-model.md: FillReport.declined` verdadeiro. A pergunta leva `data-model.md: ConfirmOcr.pages`, `.bytes` e `.seconds`.
  - **OCR sem pergunta:** com `--dry-run` ou sem páginas restantes, nenhum `confirm_ocr`.
  - **Ordem:** `confirm_cloud_download` logo depois do `cloud_files_found`; `confirm_ocr` logo depois do `time_estimated`.
  - **Cancelar durante a pergunta:** o ouvinte cancela dentro do `ask` e responde `True`; a execução termina interrompida (código 3) sem começar a etapa.
  - **Na CLI:** nenhuma pergunta muda a saída (coberto pelo ouro).

### Implementation for User Story 4

- [ ] T035 [US4] Pergunta da nuvem em `src/spdf/search/pipeline_common.py` (`files_to_process`) e no ponto equivalente de `src/spdf/search/list_pipeline.py`. Depois do `cloud_files_found`, se há PDF só na nuvem e não há `--skip-cloud`, `emitter.ask(ConfirmCloudDownload(count, bytes))` (`data-model.md: ConfirmCloudDownload.count`, `ConfirmCloudDownload.bytes`).
  - **Com "não":** a execução segue com o `skip_cloud` efetivo verdadeiro (os PDFs só na nuvem viram `CLOUD_SKIPPED`), e esse valor vai para `data-model.md: RunFinished.skip_cloud` / `FillFinished.skip_cloud`.
  - **Depois da resposta:** conferir o `RunControl` ([R9](research.md#r9-perguntas-de-confirmação)).
- [ ] T036 [US4] Pergunta do OCR em `src/spdf/search/fill_pipeline.py`. Depois do `time_estimated`, se não há `--dry-run` e há tarefas restantes, `emitter.ask(ConfirmOcr(...))`, com `data-model.md: ConfirmOcr.pages` = páginas das tarefas restantes, `ConfirmOcr.bytes` = `estimate.bytes_estimated` e `ConfirmOcr.seconds` = `estimate.seconds_estimated`.
  - **Com "não":** não roda o OCR restante, e o `FillReport` sai com `dry_run=True` e `declined=True`.
  - **Com pedido de parada durante a pergunta:** os restantes ficam interrompidos (`_interrupted_tasks`). Faz passar T034; ouro verde.

**Checkpoint**: todas as histórias funcionam; a CLI continua idêntica.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T037 [P] ADR `docs/adr/0018-eventos-e-cancelamento.md` ([R15](research.md#r15-versão-adr-e-documentação)), com o índice em `docs/adr/README.md`. Registra:
  - o ouvinte no `shared`;
  - o terminal como adaptador;
  - parar por página com `multiprocessing.Event` / `Queue` via `initargs`;
  - perguntas com efeito de opções existentes;
  - JSON garantido por teste, sem opção;
  - as alternativas rejeitadas.
- [ ] T038 [P] `docs/ARQUITETURA.md`:
  - a seção do pipeline descreve os avisos, o ouvinte, o `RunControl` e o `report` dividido em dados e apresentação;
  - as fitness functions ganham a regra "o `search` não depende do terminal" e o teste do `shared/events.py`.
- [ ] T039 [P] `docs/CLI.md`: no Ctrl+C dos quatro comandos, "Com OCR, o Ctrl+C para depois da página em andamento; rodar de novo lê só as páginas que faltaram." Nada mais muda ([contracts/cli-unchanged.md §2](contracts/cli-unchanged.md#2-o-que-muda-ctrlc)).
- [ ] T040 Versão `0.10.0` em `src/spdf/__init__.py`; entrada em `CHANGELOG.md` (Ctrl+C por página; interface de avisos para a janela; nenhuma mudança de saída); `docs/ROADMAP.md` com a 012 concluída e a 013 como próxima.
- [ ] T041 Benchmark depois: `uv run pytest -m benchmark -s` 3 vezes. Ajustar a chamada a `process_file` em `tests/benchmark/test_throughput.py` à assinatura nova, se mudou. Anotar a mediana em `specs/012-pipeline-events/checklists/benchmark.md` ao lado da base da T003. No máximo 5% mais lento (SC-007).
- [ ] T042 Validação final:
  - `uv run pytest`, `uv run pytest tests/golden` e `uv run lint-imports` verdes;
  - `git log -- tests/golden/expected` mostra só o commit da T002;
  - quickstart itens 1 a 5 e 8 a 9;
  - itens manuais 6 (Ctrl+C num `ocr fill` e num `extract --ocr`, com o motor do Windows e PDFs escaneados de 100 páginas: ≤ 5 s, sem processos sobrando, retomada mais rápida) e 7 (script com `threading.Timer`: `stopping` ≤ 1 s, `run_finished` ≤ 5 s, JSON válido), anotados em `specs/012-pipeline-events/checklists/validation.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1):** começa já; **T001 → T002 antes de qualquer mudança em `src/`**; T003 em paralelo.
- **Foundational (Phase 2):** depois da T002; bloqueia todas as histórias.
- **US1 (Phase 3):** depende da Fase 2.
- **US2 (Phase 4):** depende da US1, que transforma os pipelines em emissores; os arquivos são os mesmos (`pipeline_common.py`, `worker.py`).
- **US3 (Phase 5):** depende da US2: usa o laço com `timeout`, o `Event` via `initargs` e o `_report_page`, que dá o ponto de conferência entre páginas.
- **US4 (Phase 6):** depende da US1 (emissor e `ask`); a parte de "cancelar durante a pergunta" depende da US3. Pode ir antes da US2 se preferir, exceto por esse teste.
- **Polish (Phase 7):** depois das quatro histórias.

### Within Each Phase

- Testes primeiro (devem falhar); depois a implementação na ordem `shared` → `extraction` → `search` → `report` → `cli`.
- Tarefas no mesmo arquivo não são paralelas entre si: `pipeline_common.py` (T011, T015, T026, T031, T032, T035), `worker.py` (T025, T030), `fill_pipeline.py` (T018, T032, T036).
- Ouro verde ao fim de cada tarefa de implementação.

### Parallel Opportunities

- **Fase 1:** T003 junto com T001/T002.
- **Fase 2:**
  - T004, T005, T007, T009 e T010 juntos;
  - depois T006, e T008 em paralelo com ela;
  - depois T011.
- **US1:** T012 e T013 juntos; T014 em paralelo com T015; T016 e T017 depois da T015; T018; T019; T020.
- **US2:** T021, T022 e T023 juntos; T024 → T025 → T026.
- **US3:** T027, T028 e T029 juntos; T030 → T031 → T032 → T033.
- **US4:** T034; T035 e T036 (arquivos diferentes) juntos.
- **Fase 7:** T037, T038 e T039 juntos.

---

## Parallel Example: User Story 3

```bash
# Testes da US3 juntos:
Task: "T027 Cancelamento com -w 1 em tests/integration/test_cancel.py"
Task: "T028 Cancelamento com -w 2 em tests/integration/test_cancel.py"   # mesmo arquivo: escrever em sequência, rodar juntos
Task: "T029 Ouvinte com erro em tests/integration/test_listener_error.py"

# Depois, em sequência (mesmos módulos):
Task: "T030 worker.py" → "T031 run_tasks" → "T032 pipelines" → "T033 ListenerError"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. **Fase 1:** a referência da 0.9.0 gravada e commitada.
2. **Fase 2:** tipos, emissor e o `report` separado.
3. **US1:** os pipelines como emissores e o terminal como ouvinte.
4. **Parar e validar:** ouro (31 casos), suíte inteira e `lint-imports`. A CLI está idêntica, e a separação que a 013 precisa já existe.

### Incremental Delivery

1. Base + US1 → MVP (refatoração sem mudança visível).
2. US2 → andamento por página para outros ouvintes.
3. US3 → cancelamento e Ctrl+C por página (a única mudança que o usuário percebe).
4. US4 → perguntas.
5. Polish → ADR 0018, documentação, 0.10.0, benchmark, validação manual.

---

## Notes

- **[P]** = arquivos diferentes, sem dependência pendente.
- Commits no padrão Conventional Commits, em inglês, por tarefa ou grupo lógico (ex.: `refactor(search): emit events instead of writing to the console (012 US1)`).
- A referência de ouro nunca é regravada nesta etapa.
- Nada de merge na `main` sem pedido do usuário.
