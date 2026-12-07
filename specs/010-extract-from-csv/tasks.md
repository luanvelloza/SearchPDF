---

description: "Task list for feature 010 — spdf extract --from-csv"
---

# Tasks: Extrair a partir da lista do `find` (`spdf extract --from-csv`)

**Input**: Design documents from `specs/010-extract-from-csv/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- Todo teste com PDFs de origem usa as fixtures de integridade (`sample_tree`, `fuzzy_tree`, `clean_tree`, `ocr_tree`); os testes de integração conferem também que a lista não foi alterada.
- Listas de teste são geradas pelo próprio `spdf find --csv` ou escritas pelo teste (bytes exatos, quando a codificação importa).

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: ListedPage.min_similarity` apontam para a definição canônica do campo; mensagens, relatório e resumo estão nos [contratos](contracts/).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 a US4

---

## Phase 1: Setup

Nenhuma dependência nova, nenhuma configuração nova: a fase começa direto na base.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase. Contratos, trava com várias pastas, coluna `modo` no `find`, leitor da lista e leitor de páginas pedidas. O `extract` e o `find` comuns não mudam de comportamento (só a coluna nova da lista).

- [X] T001 [P] Testes dos contratos em `tests/unit/shared/test_contracts_list.py`:
  - `MatchMode.list_name` e `MatchMode.from_list_name` (ida e volta; `Tolerante`, ` REGEX ` aceitos; valor desconhecido → `None`) — `data-model.md: MatchMode`;
  - `RunReport.exit_code()` dá 3 com um `ListIssue` `INVALID` ou `UNCONFIRMED`, e não muda com `DUPLICATE` ou `IGNORED` — `data-model.md: ListIssueKind`, `RunReport.list_issues`;
  - `ExtractOptions` sem `from_csv` mantém os padrões da 0.6.0; `FindOptions` continua com os mesmos campos em comum (teste existente);
  - `ListedPage`, `ListedFile`, `ListIssue` e `UnconfirmedPage` são imutáveis e serializáveis (`pickle`).
- [X] T002 Implementar em `src/spdf/shared/contracts.py` e exportar em `src/spdf/shared/__init__.py`:
  - `MatchMode.list_name` / `from_list_name` (`data-model.md: MatchMode.list_name`, `MatchMode.from_list_name`; [R12](research.md#r12-coluna-modo-na-lista-do-find));
  - `ListedPage` (`data-model.md: ListedPage.page_number`, `ListedPage.lines`, `ListedPage.approximate`, `ListedPage.min_similarity`, `ListedPage.via_ocr`);
  - `ListedFile` (`data-model.md: ListedFile.file`, `ListedFile.pages`, `ListedFile.whole`, `ListedFile.whole_lines`, `ListedFile.whole_approximate`, `ListedFile.whole_via_ocr`, `ListedFile.whole_min_similarity`);
  - `ListIssueKind`, `UnconfirmedReason` (com `label`, textos da [R8](research.md#r8-reconferência-por-página), incluindo `NOT_IN_FILE`), `ListIssue` (`data-model.md: ListIssue.kind`, `ListIssue.lines`, `ListIssue.file`, `ListIssue.page`, `ListIssue.detail`), `UnconfirmedPage` (`data-model.md: UnconfirmedPage.page_number`, `UnconfirmedPage.lines`, `UnconfirmedPage.reason`);
  - `FileResult.unconfirmed` e `FileResult.out_of_range` (`data-model.md: FileResult.unconfirmed`, `FileResult.out_of_range`);
  - `ExtractOptions.from_csv` e `ExtractOptions.mode_source` (`data-model.md: ExtractOptions.from_csv`, `ExtractOptions.mode_source`);
  - `RunReport.list_path`, `list_rows`, `list_mode`, `list_mode_source`, `pages_requested`, `list_issues` (`data-model.md: RunReport.list_path`, `RunReport.list_rows`, `RunReport.list_mode`, `RunReport.list_mode_source`, `RunReport.pages_requested`, `RunReport.list_issues`) e a regra nova do `exit_code()`.

  Faz passar T001; suíte inteira verde.
- [X] T003 [P] Testes em `tests/unit/shared/test_guard_many.py` ([R10](research.md#r10-a-trava-da-entrada-com-várias-pastas)):
  - `InputGuard(a, b)` recusa saída, arquivo e gravação dentro de `a` **ou** de `b`, aceita fora das duas, inclusive em outra unidade;
  - pastas repetidas ou uma dentro da outra são reduzidas;
  - com várias pastas, a mensagem nomeia a pasta atingida ("dentro da pasta de um PDF da lista");
  - `InputGuard(entrada)` continua com as mensagens de hoje (testes existentes inalterados).
- [X] T004 Em `src/spdf/shared/guard.py`, o `InputGuard` aceita várias pastas protegidas (`InputGuard(*pastas, from_list=False)` ou equivalente), mantendo `input_dir` (a primeira) para os usos atuais. Faz passar T003.
- [X] T005 [P] Testes da coluna `modo` na lista do `find`:
  - em `tests/unit/report/test_find_report.py`: cabeçalho com 8 colunas terminando em `modo`; `tolerante`/`exato`/`regex` conforme o modo; o valor também nas linhas não verificadas e no `--files-only`;
  - em `tests/integration/test_find.py`: atualizar as asserções de cabeçalho para 8 colunas e conferir `modo` com `--exact` e `--regex`.
- [X] T006 Em `src/spdf/report/find_csv.py`, acrescentar `modo` ao fim de `FIND_COLUMNS` e o valor em todas as linhas, a partir do modo da busca (`MatchMode.list_name`); o `write_find_csv` recebe o modo (ajustar a chamada em `src/spdf/search/find_pipeline.py`). Faz passar T005.
- [X] T007 [P] Testes do leitor em `tests/unit/discovery/test_listing.py` (caso básico; as tolerâncias do Excel ficam na US3):
  - lista gravada pelo `find` (UTF-8 com BOM, `;`, `\r\n`): `ListTable` com as colunas e as linhas na ordem, cada uma com o número da linha do arquivo (cabeçalho = 1) — `data-model.md: ListRow.line`, `ListTable.encoding`, `ListTable.delimiter`;
  - colunas opcionais ausentes viram `None` em cada `ListRow` — `data-model.md: ListRow.tipo`;
  - arquivo inexistente, vazio ou sem `termo`/`arquivo`/`pagina` → `ListFormatError` com as colunas que faltam e as encontradas;
  - `stat_listed`: arquivo existente → `PdfFile` com `relative_path` igual ao caminho completo ([R11](research.md#r11-caminhos-dos-pdfs-listados-no-relatório-e-no-resumo)); inexistente ou pasta → `None`; só na nuvem detectado pelos atributos (mesma função de `cloud.py`).
- [X] T008 Criar `src/spdf/discovery/listing.py` com `ListRow` (`data-model.md: ListRow.line`, `ListRow.termo`, `ListRow.arquivo`, `ListRow.pagina`, `ListRow.tipo`, `ListRow.similaridade`, `ListRow.via_ocr`, `ListRow.situacao`, `ListRow.modo`), `ListTable` (`data-model.md: ListTable.path`, `ListTable.encoding`, `ListTable.delimiter`, `ListTable.columns`, `ListTable.rows`), `ListFormatError`, `read_list(path)` e `stat_listed(path)` ([R2](research.md#r2-onde-a-lista-é-lida-produtor-no-discovery-regras-no-search), [R4](research.md#r4-cabeçalho-e-colunas)); exportar em `src/spdf/discovery/__init__.py`. Abrir a lista só para leitura e com `to_extended`. Faz passar T007; `lint-imports` verde (o `discovery` não importa o `matching`).
- [X] T009 [P] Testes em `tests/unit/extraction/test_listed_pages.py` ([R7](research.md#r7-ler-só-as-páginas-pedidas)):
  - `iter_listed_pages(pdf, pages=[2, 5])` informa o total de páginas e entrega só os grupos das páginas 2 e 5, em ordem; páginas além do fim não são entregues (o total permite ao chamador apontá-las);
  - com o motor de OCR falso e OCR ligado: o OCR só é chamado nas páginas pedidas que precisam dele; com `ocr_pages={5}`, a página 5 passa pelo OCR mesmo com texto suficiente; sem OCR ligado e com `ocr_pages={5}`, só a 5 passa pelo OCR;
  - `OcrContext.page_texts(..., always=True)` ignora o `needs_ocr` e continua usando o cache;
  - o PDF é fechado ao fim e se o gerador for fechado antes.
- [X] T010 Em `src/spdf/extraction/ocr/context.py`, `page_texts(page, page_number, layer_text, always=False)`. Em `src/spdf/extraction/pdf_text.py`, criar `iter_listed_pages(pdf_file, pages, ocr, ocr_pages)`; exportar em `src/spdf/extraction/__init__.py`. O `iter_page_groups` não muda. Faz passar T009.

**Checkpoint**: contratos, trava, coluna `modo`, leitor e leitura de páginas prontos; a suíte inteira continua verde.

---

## Phase 3: User Story 1 - Extrair só as páginas que ficaram na lista revisada (Priority: P1) 🎯 MVP

**Goal**: `spdf extract --from-csv LISTA -o SAÍDA` gera os PDFs só com as páginas listadas que contêm o termo, sem varrer pastas, com a mesma pasta, nomes, `aproximados\`, `--per-page`, `--dry-run` e relatório do `extract`.

**Independent Test**: lista do `find` sobre `sample_tree`, com 2 linhas apagadas: os PDFs gerados têm só as páginas restantes; sem apagar nada, as mesmas páginas do `extract` comum; só os PDFs listados são abertos.

### Tests for User Story 1 ⚠️

- [X] T011 [P] [US1] Testes do plano em `tests/unit/search/test_list_plan.py` (caminho feliz):
  - termo da primeira linha válida; modo da coluna `modo`, ou tolerante sem coluna e sem opção — `data-model.md: ListPlan.term`, `ListPlan.mode`, `ListPlan.mode_source`;
  - linhas agrupadas por PDF, em ordem de caminho; páginas em ordem — `data-model.md: ListPlan.files`, `ListedFile.pages`;
  - `ListPlan.folders` com a pasta de cada PDF, sem repetição; `ListPlan.needs_ocr` verdadeiro se alguma linha tiver `via_ocr=sim`; `ListPlan.rows` conta as linhas de dados — `data-model.md: ListPlan.folders`, `ListPlan.needs_ocr`, `ListPlan.rows`;
  - `tipo=aproximado`, `similaridade` e `via_ocr` da linha chegam ao `ListedPage` — `data-model.md: ListedPage.approximate`, `ListedPage.min_similarity`, `ListedPage.via_ocr`.
- [X] T012 [P] [US1] Testes do worker em `tests/unit/search/test_worker_listed.py` (caminho feliz):
  - `process_listed` lê só as páginas pedidas (motor falso e contagem de páginas lidas) e devolve os mesmos `Match` que o `process_file` daria para essas páginas (trecho, tipo, via OCR);
  - página pedida sem o termo não vira `Match`;
  - PDF com senha ou corrompido → `FileFailure`, como hoje.
- [X] T013 [P] [US1] Testes de integração em `tests/integration/test_extract_from_csv.py` (cenários 1 a 6 da US1):
  - `find --csv` e depois `extract --from-csv` sobre `sample_tree`: mesmos PDFs, nomes e páginas do `extract -t ... -i ...` (SC-001); `relatorio.csv` com as mesmas linhas encontradas e `arquivo_origem` com o caminho completo;
  - lista com 2 linhas `ok` apagadas: os PDFs não têm essas páginas;
  - `--dry-run` (nada criado) e `--per-page` (`-pNNN`);
  - `fuzzy_tree` com `find --fuzzy --csv`: aproximadas em `aproximados\`;
  - `--from-csv` com `-t`, `-i`, `-n`, `--include` ou `--exclude` → código 2, nada criado;
  - `-o` dentro da pasta de um PDF listado → código 2 com a mensagem do contrato;
  - a verificação final da gravação usa as pastas listadas: com a validação da CLI contornada (chamando `run_extract_list` direto com a saída dentro de uma pasta listada), a gravação é recusada e nada é criado;
  - PDF listado só na nuvem (atributos simulados como nos testes da 001): aviso de download; com `--skip-cloud`, não verificado e código 3;
  - a lista e as pastas listadas não mudam (hash antes e depois, SC-006);
  - em `tests/integration/test_interrupt.py`: Ctrl+C durante um `--from-csv` mantém o que foi extraído, marca os PDFs pendentes como "execução interrompida" e termina com código 3.

### Implementation for User Story 1

- [X] T014 [US1] Criar `src/spdf/search/list_plan.py` com `ListPlan` (`data-model.md: ListPlan.term`, `ListPlan.mode`, `ListPlan.mode_source`, `ListPlan.files`, `ListPlan.issues`, `ListPlan.rows`, `ListPlan.folders`, `ListPlan.needs_ocr`) e `ListUsageError` e `build_list_plan(table, *, exact, regex)` no caminho feliz ([R6](research.md#r6-modo-e-termo-da-lista)): linhas `ok`, termo, modo da coluna ou da opção, agrupamento por PDF com `stat_listed`, `folders`, `needs_ocr`. Faz passar T011.
- [X] T015 [US1] Em `src/spdf/search/worker.py`, criar `process_listed(listed_file, mode, target, ocr, ocr_auto, fuzzy_threshold)` sobre `iter_listed_pages` e o `_match_page` atual ([R8](research.md#r8-reconferência-por-página)), devolvendo `FileResult` com `pages_total` = páginas lidas. Faz passar T012.
- [X] T016 [US1] Criar `src/spdf/search/list_pipeline.py` com `run_extract_list(options, plan)` ([R1](research.md#r1-um-pipeline-próprio-com-outro-produtor)). A trava é `InputGuard(*plan.folders)` ([R10](research.md#r10-a-trava-da-entrada-com-várias-pastas)), a mesma passada ao `Exporter`, ao preparo do OCR e ao log; **nunca** `InputGuard(options.input_dir)`. Depois: log, aviso e `--skip-cloud` dos PDFs listados só na nuvem, preparo do OCR, processamento paralelo de `process_listed` (generalizar `run_files`/`process_all` em `src/spdf/search/pipeline_common.py` para receber a função e os itens, sem mudar o `extract` e o `find`), `Exporter`, `write_csv`, `dry_run_table` e resumo. Exportar `read_list`, `build_list_plan`, `run_extract_list` e os erros em `src/spdf/search/__init__.py`.
- [X] T017 [US1] Relatório e resumo, sem mudar o `extract` comum:
  - `src/spdf/report/csv_report.py`: `arquivo_origem` usa `relative_path` diretamente quando ele for absoluto ([R11](research.md#r11-caminhos-dos-pdfs-listados-no-relatório-e-no-resumo));
  - `src/spdf/report/console.py`: `RunAccumulator` com os campos da lista (`data-model.md: RunReport.list_path`, `RunReport.list_rows`, `RunReport.list_mode`, `RunReport.list_mode_source`, `RunReport.pages_requested`); no resumo, a linha `ℹ Lista: ... · N linhas · modo ... (...)` e "N páginas reconferidas" no lugar de "N páginas" quando houver lista ([contrato](contracts/cli-extract-from-csv.md#console)).
- [X] T018 [US1] Em `src/spdf/cli/app.py`, `--from-csv FILE` no `extract` ([contrato](contracts/cli-extract-from-csv.md)):
  - recusar `-t`, `-i`, `-n`, `--include`, `--exclude` junto (código 2, mensagens do contrato);
  - ler a lista e montar o plano (`ListFormatError`/`ListUsageError` → código 2) na ordem de validações do contrato;
  - `_prepare` recebe o termo e o modo da lista e usa `InputGuard(*plan.folders)` para a saída e o `--log`;
  - `ExtractOptions(from_csv=..., mode_source=...)` (`data-model.md: ExtractOptions.from_csv`, `ExtractOptions.mode_source`) e `run_extract_list`.

  Faz passar T013.

**Checkpoint**: o ciclo `find --csv` → revisar → `extract --from-csv` funciona com listas corretas (MVP).

---

## Phase 4: User Story 2 - Não extrair às cegas: reconferir as páginas (Priority: P1)

**Goal**: cada página é reconferida no modo da lista, com OCR forçado nas `via_ocr=sim` e busca aproximada nas `aproximado`; as que não conferem são puladas, aparecem no resumo e no relatório, e o código é 3. Modos diferentes ou contraditórios são recusados.

**Independent Test**: depois do `find --csv`, troca-se um PDF listado por outro sem o termo; a extração pula as páginas dele, avisa e termina com código 3.

### Tests for User Story 2 ⚠️

- [X] T019 [P] [US2] Testes do worker em `tests/unit/search/test_worker_listed.py`:
  - `UnconfirmedPage` com `NOT_FOUND` (página com texto, sem o termo) e `NO_TEXT` (página sem texto e sem OCR) — `data-model.md: UnconfirmedPage`;
  - `via_ocr=sim` sem `--ocr`: OCR só nessa página (motor falso); com `ocr_auto` falso, as demais não passam pelo OCR;
  - `aproximado` com `similaridade` 82 e limiar 85: confere com 82; sem `similaridade`, usa o limiar em vigor (`data-model.md: ListedPage.min_similarity`);
  - aproximada na lista que agora é exata → `Match` exato;
  - `--no-ocr` com `via_ocr=sim` → `OCR_OFF`; `--no-fuzzy` com `aproximado` → `FUZZY_OFF`;
  - termo curto ou só números: sem busca aproximada (regra da 003).
- [X] T020 [P] [US2] Testes do plano em `tests/unit/search/test_list_plan.py`:
  - `modo` com dois valores → `ListUsageError` com a contagem por modo;
  - `modo=regex` e `exact=True` → `ListUsageError` ("contradiz");
  - lista sem `modo`: `regex=True` → modo regex, `mode_source` `cli`; sem opção → tolerante, `default` (`data-model.md: ListPlan.mode_source`);
  - linhas com `modo` em branco usam o modo das demais;
  - regex inválida → `ListUsageError`.
- [X] T021 [P] [US2] Testes de relatório e resumo em `tests/unit/report/test_report_list.py`: linha `não confere com a lista: <motivo>` no `relatorio.csv` (depois das não verificadas); bloco `⚠ N páginas não conferem mais com a lista (não extraídas)` com arquivo, página, motivo e linhas, no máximo 10 itens; na linha `ℹ Lista: …`, o modo com a origem (`coluna modo`, `opção --regex`, `padrão`).
- [X] T022 [P] [US2] Testes de integração em `tests/integration/test_extract_from_csv.py` (cenários 1 a 7 da US2):
  - PDF listado trocado depois do `find` → páginas puladas, resumo, relatório, código 3 (SC-003); nenhuma pasta se todas deixarem de conferir;
  - `ocr_tree` + `find --ocr --csv` + `extract --from-csv` sem `--ocr`: páginas de OCR conferem; com `--no-ocr`, não conferem e o motivo cita a opção;
  - `find --regex --csv` + `extract --from-csv` sem `--regex`: confere; com `--exact`: código 2;
  - lista sem a coluna `modo` (apagada pelo teste): sem opção não confere; com `--regex` confere;
  - lista com `via_ocr=sim` e motor indisponível (motor configurado inexistente) → código 2 com a mensagem do contrato;
  - configuração permanente (009) com a lista: `fuzzy.enabled` gravado liga a busca aproximada nas linhas `exato` (uma página que agora só confere de forma aproximada vai para `aproximados\`); `--fuzzy-threshold` muda o limiar das linhas sem `similaridade`; `ocr.enabled` liga o OCR nas páginas sem `via_ocr`.

### Implementation for User Story 2

- [X] T023 [US2] Em `src/spdf/search/worker.py`, completar o `process_listed`: limiar por página (menor entre o em vigor e `ListedPage.min_similarity`), busca aproximada só onde a R8 manda, OCR forçado via `ocr_pages`, motivos `NOT_FOUND`, `NO_TEXT`, `OCR_OFF`, `FUZZY_OFF`; `FuzzyMatcher` com `maxsize=16`. Faz passar T019.
- [X] T024 [US2] Em `src/spdf/search/list_plan.py`, as regras de modo da [R6](research.md#r6-modo-e-termo-da-lista) e a validação da regex. Faz passar T020.
- [X] T025 [US2] Em `src/spdf/search/list_pipeline.py`: preparo do OCR quando `plan.needs_ocr` ou o OCR estiver ligado, salvo `--no-ocr` (`ocr_auto` = OCR ligado por opção/configuração); `--no-fuzzy`/`--no-ocr` repassados ao worker; `UnconfirmedPage` → `ListIssue` `UNCONFIRMED` com o caminho completo e as linhas.
- [X] T026 [US2] Em `src/spdf/report/csv_report.py` e `src/spdf/report/console.py`, as linhas de "não confere" e a origem do modo na linha `ℹ Lista: …` criada na T017 (`data-model.md: RunReport.list_issues`, `RunReport.list_mode`, `RunReport.list_mode_source`). Faz passar T021.
- [X] T027 [US2] Em `src/spdf/cli/app.py`: mensagens de modo (vários modos, contradição) e a checagem do motor de OCR quando a lista pede OCR, com a sugestão de `--no-ocr`. Faz passar T022.

**Checkpoint**: nenhuma página é extraída sem conferir; listas de qualquer modo funcionam.

---

## Phase 5: User Story 3 - Uma lista editada à mão não derruba a extração (Priority: P2)

**Goal**: a lista regravada pelo Excel em português é lida; linhas inválidas são puladas com o número da linha e o motivo; repetidas entram uma vez; linhas acrescentadas à mão funcionam; termos diferentes são recusados.

**Independent Test**: lista com arquivo inexistente, página 999 num PDF de 10 páginas, página `abc`, linha em branco e linha repetida: as boas são extraídas, as ruins aparecem no resumo com a linha, código 3.

### Tests for User Story 3 ⚠️

- [X] T028 [P] [US3] Testes do leitor em `tests/unit/discovery/test_listing.py` ([R3](research.md#r3-codificação-e-separador-da-lista), [R4](research.md#r4-cabeçalho-e-colunas)):
  - Windows-1252 com acentos nos caminhos; UTF-8 sem BOM; UTF-8 nunca lido como Windows-1252 — `data-model.md: ListTable.encoding`;
  - separador `,`; campos entre aspas com `;`, `,` e aspas dobradas — `data-model.md: ListTable.delimiter`;
  - colunas em outra ordem, extras, `Página` com acento e espaços;
  - linhas vazias e `;;;;;;;` ignoradas, sem mudar a numeração das demais.
- [X] T029 [P] [US3] Testes do plano em `tests/unit/search/test_list_plan.py` (tabela da [R5](research.md#r5-valores-aceitos-em-cada-linha)):
  - inválidas, com o número da linha e o motivo: termo vazio, arquivo vazio, inexistente ou pasta, página `abc`/`0`/`-1`/`2,5`, `tipo`/`via_ocr`/`modo` desconhecidos, `aproximado` com modo `exato` — `data-model.md: ListIssue.kind`, `ListIssue.lines`, `ListIssue.detail`;
  - `47,0` e `47.0` aceitos; `similaridade` estranha não invalida;
  - caminho relativo resolvido a partir da pasta da lista;
  - mesma página repetida (também com maiúsculas diferentes no caminho) entra uma vez, com as linhas juntas e a combinação mais permissiva; `ListIssue` `DUPLICATE` — `data-model.md: ListedPage.lines`;
  - termos diferentes → `ListUsageError` com cada termo e a contagem; `Maria José` e `maria  jose` iguais no modo tolerante; diferentes no modo exato;
  - linha acrescentada só com `termo`, `arquivo` e `pagina` → página exata, sem OCR forçado.
- [X] T030 [P] [US3] Teste do worker em `tests/unit/search/test_worker_listed.py`: página 999 num PDF de 10 páginas → `out_of_range` com o total (`data-model.md: FileResult`).
- [X] T031 [P] [US3] Testes de integração em `tests/integration/test_extract_from_csv.py` (cenários 1 a 10 da US3):
  - lista regravada em Windows-1252 com `;` e em UTF-8 com `,` (SC-004);
  - linhas inválidas variadas: as boas extraídas, resumo com "linha N: ...", linhas `linha N da lista inválida: ...` no relatório, código 3 (SC-005);
  - linha repetida informada no resumo, página uma vez no PDF;
  - termo de outra pessoa acrescentado → código 2 com a contagem, nada criado;
  - linha acrescentada à mão de uma página escaneada, OCR desligado → não confere, motivo `NO_TEXT`;
  - lista sem colunas obrigatórias → código 2.

### Implementation for User Story 3

- [X] T032 [US3] Em `src/spdf/discovery/listing.py`, as tolerâncias do leitor (codificação, separador, aspas, nomes de coluna, linhas vazias). Faz passar T028.
- [X] T033 [US3] Em `src/spdf/search/list_plan.py`, a validação por linha da R5, caminhos relativos, repetidas, linhas à mão e a regra do termo único (comparação com `matching.normalize` no modo tolerante); os problemas vão para `data-model.md: ListPlan.issues`. Faz passar T029.
- [X] T034 [US3] Em `src/spdf/search/worker.py` e `src/spdf/search/list_pipeline.py`, páginas além do fim → `ListIssue` `INVALID` ("página 999 não existe (o PDF tem 10 páginas)"). Faz passar T030.
- [X] T035 [US3] Em `src/spdf/report/csv_report.py` e `src/spdf/report/console.py`, as linhas de inválidas (relatório e resumo) e de repetidas (resumo); "Nenhuma página para extrair" quando a lista não tiver páginas; em `src/spdf/cli/app.py`, a mensagem de termos diferentes do contrato. Faz passar T031.

**Checkpoint**: listas editadas no Excel ou à mão funcionam, e cada problema aparece com a linha.

---

## Phase 6: User Story 4 - Aproveitar a lista de "só arquivos" (Priority: P3)

**Goal**: linhas com `pagina` vazia (`find --files-only`) fazem o termo ser buscado no PDF inteiro; linhas não verificadas do `find` são ignoradas e informadas.

**Independent Test**: lista do `find --files-only --csv` com 2 PDFs: são extraídas as páginas encontradas nesses 2 PDFs e só neles.

### Tests for User Story 4 ⚠️

- [X] T036 [P] [US4] Testes do plano em `tests/unit/search/test_list_plan.py`: `pagina` vazia → `ListedFile.whole` com as linhas, `aproximado` e `via_ocr` da linha; linhas com página do mesmo PDF viram repetidas; `situacao` diferente de `ok` → `ListIssue` `IGNORED`; lista só com ignoradas → nada a extrair, sem erro; no worker/pipeline, PDF inteiro lido sem falha e sem nenhuma página com o termo → `ListIssue` `UNCONFIRMED` com página vazia e motivo `NOT_IN_FILE` (`data-model.md: ListedFile.whole`, `ListedFile.whole_lines`, `ListedFile.whole_approximate`, `ListedFile.whole_via_ocr`, `ListedFile.whole_min_similarity`).
- [X] T037 [P] [US4] Testes de integração em `tests/integration/test_extract_from_csv.py`: `find --files-only --csv` + `extract --from-csv` dá as mesmas páginas do `extract` comum restrito a esses PDFs; lista com linhas não verificadas (PDF com senha do `sample_tree`): ignoradas, linha `ℹ ... não verificadas pelo find ignoradas` no resumo, código pelo resto da execução; lista só com o cabeçalho → código 1, nada criado; lista `--files-only` com um PDF trocado depois do `find` (sem o termo) → resumo e relatório "o termo não está mais no PDF", código 3.

### Implementation for User Story 4

- [X] T038 [US4] Em `src/spdf/search/list_plan.py`, as linhas de PDF inteiro e as ignoradas ([R9](research.md#r9-linha-de-só-arquivos-pagina-vazia)). Faz passar a parte do plano da T036.
- [X] T039 [US4] Em `src/spdf/search/list_pipeline.py` (e `worker.py`, se preciso), `ListedFile.whole` processado pelo `process_file` com a busca aproximada e o OCR da R9, e o caso sem o termo virando `UNCONFIRMED`/`NOT_IN_FILE` ([R9](research.md#r9-linha-de-só-arquivos-pagina-vazia)); em `src/spdf/report/console.py` e `src/spdf/report/csv_report.py`, a linha das ignoradas e a do PDF inteiro que não confere. Faz passar T036 e T037.

**Checkpoint**: todas as histórias funcionam.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T040 [P] Benchmark em `tests/benchmark/test_throughput.py`: lista de 1.000 páginas em PDFs de 500 páginas extraída em ≤ 1 min (SC-002), lendo só as páginas listadas.
- [X] T041 [P] Documentação:
  - `docs/CLI.md`: `--from-csv` na seção do `extract` (opções, regras, exemplo do ciclo `find` → revisar → `extract --from-csv`, como acrescentar uma linha à mão), coluna `modo` na seção do `find`, novas situações do `relatorio.csv`;
  - `specs/007-find/contracts/lista-csv.md`: coluna 8 `modo` ("desde 0.7.0");
  - `docs/ARQUITETURA.md`: §3 (o `discovery` também lê a lista), §6 (linha `extract --from-csv`), §9 (arquivos novos);
  - `README.md` e `docs/ROADMAP.md` (010 implementada).
- [X] T042 Versão `0.7.0` em `src/spdf/__init__.py` e entrada no `CHANGELOG.md` (Adicionado: `--from-csv`; Alterado: coluna `modo` na lista do `find`).
- [X] T043 Revisão dos Princípios I e III: buscar gravações (`open(`, `makedirs`, `mkdir`, `os.remove`, `check_write_target`) nos arquivos novos e alterados e confirmar que toda gravação passa pela trava com as pastas listadas, e que a lista só é aberta para leitura; registrar em `specs/010-extract-from-csv/checklists/validation.md`.
- [X] T044 Validação final em `specs/010-extract-from-csv/checklists/validation.md`: `pytest` inteiro, `lint-imports`, `compileall -W error` em `src`, `tests` e `scripts`, e os cenários L1 a L16 do [quickstart](quickstart.md), com o resultado de cada um.

---

## Phase 8: Ajustes dos casos reais (spec, Session 2026-12-07)

**Goal**: a página lida por OCR é reconferida com o mesmo motor que a leu no `find`; o resumo separa as aproximadas mesmo sem `--fuzzy`.

**Independent Test**: lista gerada com `find --ocr --ocr-engine rapidocr`; `extract --from-csv` sem opções reconfere com o `rapidocr` e todas as páginas conferem, com o motor padrão `windows`.

- [X] T045 [P] Testes:
  - `tests/unit/report/test_find_report.py` e `tests/unit/report/test_csv_report.py`: `via_ocr` com o nome do motor (`Match.ocr_engine`) ou `não` (FR-013b);
  - `tests/unit/search/test_list_plan.py`: `via_ocr` com o nome de um motor instalado chega ao `ListedPage.ocr_engine` (`data-model.md: ListedPage.ocr_engine`, `ListedFile.whole_ocr_engine`); `sim` ou motor desconhecido → linha inválida; `ListPlan.engines` com os motores da lista; repetidas ficam com o motor da primeira linha;
  - `tests/unit/search/test_worker_listed.py`: cada página forçada passa pelo motor da sua linha (dois motores falsos na mesma lista); `ListCheck.engine_override` vence a lista; motivo `ENGINE_CHANGED` com os dois motores; `Match.ocr_engine` preenchido;
  - `tests/unit/report/test_report_list.py`: exatas e aproximadas separadas no resumo quando houver aproximada, sem `--fuzzy` (FR-018);
  - `tests/integration/test_extract_from_csv.py`: `--ocr-engine` sem `--ocr` aceito com `--from-csv` (e recusado sem ela); motor da lista indisponível → código 2; `via_ocr=sim` → linha inválida.
- [X] T046 Contratos: `Match.ocr_engine`; `ListedPage.ocr_engine` e `ListedFile.whole_ocr_engine` no lugar de `via_ocr`/`whole_via_ocr`; `UnconfirmedPage.detail` e `UnconfirmedReason.ENGINE_CHANGED`, em `src/spdf/shared/contracts.py`.
- [X] T047 Worker e leitura: `iter_listed_pages` recebe um contexto de OCR por página forçada (`src/spdf/extraction/pdf_text.py`); `process_listed` e `process_file` preenchem `Match.ocr_engine` e usam o motor de cada linha (`src/spdf/search/worker.py`).
- [X] T048 Lista e pipeline: `src/spdf/search/list_plan.py` (valores de `via_ocr`, `ListPlan.engines`); `src/spdf/search/list_pipeline.py` (motores usados, `ListCheck.engine_override`, resumo com os motores); `src/spdf/search/config_admin.py` (`--ocr-engine` sem `--ocr` só com `--from-csv`); `src/spdf/cli/app.py` (checagem de cada motor usado).
- [X] T049 Relatórios: `via_ocr` com o motor em `src/spdf/report/find_csv.py` e `src/spdf/report/csv_report.py`; resumo com exatas e aproximadas separadas sempre que houver aproximada em `src/spdf/report/console.py`.
- [X] T050 Documentação: `docs/CLI.md`, `specs/007-find/contracts/lista-csv.md`, `specs/002-ocr-cache/contracts/relatorio-csv-ocr.md` (nota "desde 0.7.0"), os documentos da 010 (research R5/R8, data-model, contratos, quickstart) e o `CHANGELOG.md`.
- [X] T051 Validação: `pytest`, `lint-imports`, `compileall`, quickstart de novo e o caso real em `specs/010-extract-from-csv/checklists/validation.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 2)**: começa já; bloqueia todas as histórias.
- **US1 (Phase 3)**: depende da Fase 2.
- **US2 (Phase 4)**: depende da US1 (completa o `process_listed`, o pipeline e a CLI que a US1 cria).
- **US3 (Phase 5)**: depende da US1; independente da US2 (exceto o cenário `NO_TEXT`, que usa o motivo da US2).
- **US4 (Phase 6)**: depende da US1; independente da US2 e da US3.
- **Polish (Phase 7)**: depois das histórias desejadas.

### Within Each Phase

- Testes primeiro (devem falhar), depois a implementação na ordem: `shared` → `discovery`/`extraction` → `search` → `report` → `cli`.
- Tarefas no mesmo arquivo não são paralelas entre si (ex.: T014, T024, T033 e T038 em `list_plan.py`).

### Parallel Opportunities

- Fase 2: T001, T003, T005, T007 e T009 juntos; depois T002, T004, T006, T008 e T010 (arquivos diferentes).
- Em cada história, todos os testes marcados [P] juntos.
- Depois da US1: US3 e US4 podem andar em paralelo com a US2, tomando cuidado com os arquivos compartilhados (`list_plan.py`, `list_pipeline.py`, `console.py`).
- Fase 7: T040 e T041 juntos.

---

## Parallel Example: User Story 1

```bash
# Testes da US1 juntos:
Task: "T011 Testes do plano em tests/unit/search/test_list_plan.py"
Task: "T012 Testes do worker em tests/unit/search/test_worker_listed.py"
Task: "T013 Testes de integração em tests/integration/test_extract_from_csv.py"

# Depois, em sequência (dependem uns dos outros):
Task: "T014 list_plan.py" → "T015 worker.py" → "T016 list_pipeline.py" → "T017 report" → "T018 cli"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Fase 2 (base).
2. US1: listas do `find` sem problemas extraídas como o `extract` comum.
3. **Parar e validar**: cenários L1, L2, L4, L9 a L12 e L16 do quickstart.

### Incremental Delivery

1. Base + US1 → MVP.
2. US2 → reconferência completa (é P1: a etapa só é entregue com ela).
3. US3 → listas editadas no Excel e à mão.
4. US4 → listas do `--files-only`.
5. Polish → documentação, versão 0.7.0, validação.

---

## Notes

- **[P]** = arquivos diferentes, sem dependência pendente.
- Commits no padrão Conventional Commits, em inglês, por tarefa ou grupo lógico (ex.: `feat(search): extract pages listed in a find csv (010 US1)`).
- Nada de merge na `main` sem pedido do usuário.
