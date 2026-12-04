---

description: "Task list for feature 003 — fuzzy search (--fuzzy)"
---

# Tasks: Busca aproximada (`--fuzzy`)

**Input**: Design documents from `specs/003-fuzzy-search/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- Todo teste com pasta de entrada usa as fixtures de integridade (`sample_tree`, `fuzzy_tree`, `ocr_tree`).
- `SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` já ficam isolados pelas fixtures `autouse` da 009.
- Testes com motor de OCR real são pulados com motivo quando o motor não está pronto.

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: Match.kind` apontam para a definição canônica do campo; as mensagens exatas estão nos [contratos](contracts/).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 a US5

---

## Phase 1: Setup

- [ ] T001 Acrescentar `rapidfuzz>=3.14` às `dependencies` de `pyproject.toml` ([research R1](research.md#r1-biblioteca-de-similaridade)) e reinstalar com `.venv\Scripts\python -m pip install -e ".[dev]"`. Em `tests/architecture/test_core_dependencies.py`, acrescentar `"rapidfuzz"` a `CORE_DEPENDENCIES`. Rodar a suíte inteira (deve continuar verde).
- [ ] T002 [P] Criar a massa da busca aproximada:
  - em `tests/conftest.py`, a função `_fuzzy_spec()` e a fixture `fuzzy_tree`, com verificação de integridade na teardown, como a `sample_tree`. A massa tem PDFs **com texto** contendo:
    - "MARlA JOSE DA SlLVA";
    - "Mraia Jose da Silva";
    - "Maria José Silva" (sem conectivo);
    - "MariaJose da Silva" e "Ma ria Jose da Silva";
    - "MARIA JOSE DA SOUZA" (outra pessoa);
    - "Maria Josefa da Silva" seguida de "MARlA JOSE DA SlLVA" na mesma página (isca, [R4](research.md#r4-iscas-na-mesma-página));
    - um PDF com a página 1 exata ("MARIA JOSÉ DA SILVA") e a página 3 aproximada;
    - páginas com os CPFs `123.456.789-09` e `123.456.789-08`;
    - "MARlA JOSE 4471" e "MARIA JOSE 4472";
    - dois PDFs com o mesmo nome em pastas diferentes, ambos só com aproximadas;
  - em `scripts/make_sample.py`, a opção `--fuzzy`, que grava também essa massa;
  - no `specs/003-fuzzy-search/quickstart.md`, o comando de preparação com `--fuzzy`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase.

- [ ] T003 Estender `src/spdf/shared/contracts.py` conforme o [data-model.md](data-model.md) e exportar em `src/spdf/shared/__init__.py`:
  - o enum `MatchKind` com `EXACT = "exato"` e `APPROXIMATE = "aproximado"` (`data-model.md: MatchKind`);
  - `Match.kind`, com padrão `MatchKind.EXACT`, e `Match.similarity`, com padrão `100` (`data-model.md: Match.kind`, `Match.similarity`);
  - `ExportResult.approximate`, com padrão `False` (`data-model.md: ExportResult.approximate`);
  - `ExtractOptions.fuzzy`, `ExtractOptions.fuzzy_threshold`, `ExtractOptions.fuzzy_source` e `ExtractOptions.fuzzy_skipped` (`data-model.md: ExtractOptions.fuzzy`, `ExtractOptions.fuzzy_threshold`, `ExtractOptions.fuzzy_source`, `ExtractOptions.fuzzy_skipped`);
  - `RunReport.fuzzy`, `RunReport.fuzzy_from_config` e `RunReport.fuzzy_skipped` (`data-model.md: RunReport.fuzzy`, `RunReport.fuzzy_from_config`, `RunReport.fuzzy_skipped`).

  Todos os padrões reproduzem a 0.4.0. Rodar a suíte inteira.
- [ ] T004 Em `src/spdf/matching/normalize.py`, criar:
  - o dataclass congelado `NormalizedText` (`text`, `norm`, `index`), com o texto original, o normalizado e o mapa de índices já devolvido por `normalize_with_map`;
  - a função `normalized_words(norm) -> list[tuple[int, int, str]]`, com as palavras e suas posições.

  O `NormalizedMatcher` (em `src/spdf/matching/matchers.py`) passa a aceitar um `NormalizedText` já pronto (`match_normalized`), sem mudar o resultado de `match_page` ([R3](research.md#r3-onde-o-texto-normalizado-é-calculado)). Testes em `tests/unit/matching/test_normalize.py` para `normalized_words`.
- [ ] T005 Em `src/spdf/config/keys.py`, declarar as chaves da tabela [Chaves de configuração novas](data-model.md#chaves-de-configuração-novas-configkeyspy): `fuzzy.enabled` (`data-model.md: ConfigKey fuzzy.enabled` — `bool`, padrão `false`, `cli_option` `--fuzzy`) e `fuzzy.threshold` (`data-model.md: ConfigKey fuzzy.threshold` — `int_range` de 0 a 100, padrão 85, `cli_option` `--fuzzy-threshold`), com as descrições indicadas. Em `tests/unit/config/test_keys.py`, atualizar a lista esperada de nomes (8 chaves) e comparar os padrões com `ExtractOptions.fuzzy` e `ExtractOptions.fuzzy_threshold`.

**Checkpoint**: `pytest` e `lint-imports` verdes; `spdf config` lista as 8 chaves; nenhum comportamento de busca mudou.

---

## Phase 3: User Story 1 — Encontrar o funcionário mesmo com o nome mal lido (Priority: P1) 🎯 MVP

**Goal**: com `--fuzzy`, páginas com o nome lido com erro de letras entram como aproximadas em `aproximados\`, com `tipo` e `similaridade` no relatório e a recomendação de revisão no resumo.

**Independent Test**: em `fuzzy_tree`, `spdf e -t "maria jose da silva" --fuzzy` gera `aproximados\` com "MARlA JOSE DA SlLVA" e "Mraia Jose da Silva"; "Souza" e "Josefa" ficam de fora; sem `--fuzzy`, o resultado é o da 0.4.0.

### Testes

- [ ] T006 [P] [US1] `tests/unit/matching/test_fuzzy.py`, com os casos de letras da tabela do [R2](research.md#r2-algoritmo), parametrizados:
  - MARlA JOSE DA SlLVA, Mraia, "luiz carlos" / Luis Carlos → aproximados, com a similaridade esperada;
  - Souza → fora;
  - "jose" / Josefa → fora;
  - a isca na mesma página é superada pela nova tentativa ([R4](research.md#r4-iscas-na-mesma-página));
  - limiar exatamente igual à similaridade (aceita) e um ponto acima (recusa);
  - o `snippet` é o trecho **original** (com acentos e maiúsculas);
  - `kind=APPROXIMATE` em todo resultado;
  - palavras com dígito exigem igualdade desde já: "maria jose 4471" aceita "MARlA JOSE 4471" e recusa "MARIA JOSE 4472" (FR-004);
  - **SC-001:** um conjunto gerado de ~20 nomes com variações típicas de OCR (troca de 1 ou 2 letras, letras vizinhas invertidas, espaço inserido ou removido, conectivo ausente), que precisa ter ≥ 90% de acerto com o limiar 85. O conjunto também tem sobrenomes trocados, que precisam ficar 100% de fora.
- [ ] T007 [P] [US1] `tests/unit/search/test_worker_fuzzy.py`, chamando `process_file` com PDFs gerados pelo `tests/pdf_factory.py`:
  - exato na camada vence aproximado;
  - exato no texto do OCR (motor falso) vence aproximado na camada;
  - entre aproximados da camada e do OCR, fica o de maior similaridade, com o `via_ocr` correto;
  - sem limiar (`None`), nenhum aproximado.
- [ ] T008 [P] [US1] `tests/unit/export/test_writer_fuzzy.py`:
  - exatas na pasta da execução e aproximadas em `aproximados\`;
  - a subpasta só é criada quando há aproximada;
  - um mesmo PDF de origem gera os dois arquivos, com o mesmo nome;
  - numeração ` (2)` independente em cada pasta;
  - com `--per-page`, os PDFs de uma página vão para a pasta do tipo;
  - `ExportResult.approximate` correto;
  - toda gravação passa pelo `InputGuard`.
- [ ] T009 [P] [US1] `tests/unit/report/test_fuzzy_report.py`:
  - CSV com `tipo` e `similaridade` no fim, nas linhas `ok` e vazias nas de não verificado; `exato`/`100%` sem `--fuzzy`; `arquivo_gerado` com `aproximados\` nas aproximadas ([relatorio-csv-fuzzy.md](contracts/relatorio-csv-fuzzy.md));
  - resumo com `páginas exatas` e `⚠ N páginas aproximadas em M PDFs, revisar em aproximados\` (também em `QUIET`);
  - `✖ Nenhuma página exata` quando só há aproximadas;
  - sem a busca aproximada, as linhas da 0.4.0 inalteradas.
- [ ] T010 [P] [US1] `tests/integration/test_extract_fuzzy.py` com `fuzzy_tree`:
  - cenários 1 a 5 da US1;
  - código de saída 0 com só aproximadas;
  - sem `--fuzzy`, resultado e relatório iguais aos da 0.4.0, mais as colunas `exato`/`100%`;
  - `--fuzzy` com `--exact` e com `--regex` sai com 2.

### Implementação

- [ ] T011 [US1] Criar `src/spdf/matching/fuzzy.py` com o `FuzzyMatcher`, passos 1 a 6 do [R2](research.md#r2-algoritmo), **ainda tratando conectivos como palavras comuns** (a US3 os torna opcionais), mas **já com a regra de dígitos**: tolerância 0 para palavras com dígito (FR-004), para que a primeira entrega nunca aceite um número aproximado:
  - formas compactas sem espaços;
  - `partial_ratio_alignment` com `score_cutoff`;
  - extensão às bordas das palavras e `ratio`;
  - validação por palavra com `Levenshtein.opcodes` e `OSA.distance`;
  - até `MAX_ATTEMPTS` candidatos por página (`data-model.md: FuzzyMatcher.MAX_ATTEMPTS`), com a tolerância por palavra da tabela (`data-model.md: FuzzyMatcher.tolerância por palavra`).

  O `rapidfuzz` é importado dentro do construtor. Devolve `Match` com `Match.kind` = `MatchKind.APPROXIMATE` e `Match.similarity` (`data-model.md: Match.kind`, `Match.similarity`). Exportar `build_fuzzy_matcher(target, threshold)` em `src/spdf/matching/__init__.py`. Faz passar T006.
- [ ] T012 [US1] Em `src/spdf/search/worker.py`, `process_file` ganha `fuzzy_threshold: int | None`. Por página: exato na camada → exato no OCR → aproximado na camada → aproximado no OCR, ficando o de maior `Match.similarity` ([R9](research.md#r9-contratos-entre-os-módulos)). O texto normalizado é calculado uma vez e reaproveitado (T004). Em `src/spdf/search/extract_pipeline.py`, repassar `ExtractOptions.fuzzy_threshold` quando `ExtractOptions.fuzzy` (`data-model.md: ExtractOptions.fuzzy`, `ExtractOptions.fuzzy_threshold`) e preencher `RunReport.fuzzy` (`data-model.md: RunReport.fuzzy`) pelo `RunAccumulator`. Faz passar T007.
- [ ] T013 [US1] Em `src/spdf/export/writer.py`, dividir as páginas de cada `FileResult` por `Match.kind`:
  - exatas na pasta da execução;
  - aproximadas em `<pasta da execução>\aproximados\`, criada sob demanda com `check_write_target`, usando a mesma `candidates()` ([R6](research.md#r6-saída-pasta-aproximados-e-nomes));
  - preencher `ExportResult.approximate` (`data-model.md: ExportResult.approximate`);
  - para cada arquivo, as exatas antes das aproximadas.

  Faz passar T008.
- [ ] T014 [US1] Em `src/spdf/report/csv_report.py`, acrescentar `tipo` e `similaridade` ao fim de `COLUMNS` e preencher a partir de `Match.kind` e `Match.similarity` (`data-model.md: Match.kind`, `Match.similarity`). O `arquivo_gerado` passa a ser o caminho relativo à pasta da execução (com `aproximados\` quando `ExportResult.approximate`).
- [ ] T015 [US1] Em `src/spdf/report/console.py`:
  - `RunAccumulator` repassa `RunReport.fuzzy`;
  - `summary` mostra, com `RunReport.fuzzy`, a linha `páginas exatas` (ou `✖ Nenhuma página exata`) e a de aproximadas com revisão, conforme o [cli-fuzzy.md](contracts/cli-fuzzy.md#resumo-no-console-acréscimos); sem ela, as linhas da 0.4.0.

  Faz passar T009.
- [ ] T016 [US1] Em `src/spdf/search/config_admin.py`:
  - `ExtractRequest` ganha `fuzzy`, `exact` e `regex` (`data-model.md: ExtractRequest.fuzzy`, `ExtractRequest.exact`, `ExtractRequest.regex`);
  - `ExtractSettings` ganha `fuzzy`, `fuzzy_source` e `fuzzy_threshold` (`data-model.md: ExtractSettings.fuzzy`, `ExtractSettings.fuzzy_source`, `ExtractSettings.fuzzy_threshold`);
  - por ora, só `--fuzzy` digitado liga a busca, e `--fuzzy` com `--exact` ou `--regex` gera `ConfigUsageError` com as mensagens do contrato.
- [ ] T017 [US1] Em `src/spdf/cli/app.py`, criar `--fuzzy`, levar `exact` e `regex` ao `ExtractRequest` e preencher `ExtractOptions.fuzzy`, `ExtractOptions.fuzzy_threshold` e `ExtractOptions.fuzzy_source` com o `ExtractSettings`. Faz passar T010.

**Checkpoint**: US1 utilizável sozinha (cenários F1 a F4 do [quickstart](quickstart.md), menos os casos de conectivo e espaço).

---

## Phase 4: User Story 2 — Números nunca são aproximados (Priority: P1)

**Goal**: confirmar a regra de dígitos em todos os formatos (CPF, matrícula com letras); termos só numéricos ou muito curtos não recebem tolerância. Termos curtos com letras geram aviso; termos só com números, nenhum.

**Independent Test**: `-t "123.456.789-09" --fuzzy` só encontra o CPF igual, sem `aproximados\` e sem linha "não se aplica"; `-t "jo" --fuzzy` mostra a linha.

### Testes

- [ ] T018 [P] [US2] Em `tests/unit/matching/test_fuzzy.py`:
  - "A1234" recusa "A1235";
  - CPF com um dígito diferente é recusado;
  - `fuzzy_applicable` falso para `"jo"`, `"123.456.789-09"` e termos com menos de 3 letras;
  - `fuzzy_skip_reason` devolve `"short_term"` para `"jo"` e `None` para `"123.456.789-09"`.
- [ ] T019 [P] [US2] Em `tests/integration/test_extract_fuzzy.py`:
  - CPF com `--fuzzy` dá o mesmo resultado sem `--fuzzy`, sem `aproximados\` e sem a linha "não se aplica" (também com `fuzzy.enabled`);
  - `-t "jo" --fuzzy` mostra `ℹ Busca aproximada não se aplica a termos com menos de 3 letras`, também com `-q`.

### Implementação

- [ ] T020 [US2] Em `src/spdf/matching/fuzzy.py`, `fuzzy_applicable(target)` e `fuzzy_skip_reason(target)` com `MIN_LETTERS` (`data-model.md: FuzzyMatcher.MIN_LETTERS`), exportadas em `src/spdf/matching/__init__.py`. A tolerância 0 para dígitos já veio da T011.

  Faz passar T018.
- [ ] T021 [US2] Em `src/spdf/search/extract_pipeline.py`, quando `ExtractOptions.fuzzy` e `fuzzy_applicable` é falso, rodar sem busca aproximada e preencher `RunReport.fuzzy_skipped` com o `fuzzy_skip_reason` (`"short_term"` ou `None`), qualquer que seja a origem da busca aproximada (`data-model.md: RunReport.fuzzy_skipped`). Em `src/spdf/report/console.py`, a linha informativa do contrato só para `"short_term"`. Faz passar T019.

---

## Phase 5: User Story 3 — Tolerar espaços quebrados pelo OCR (Priority: P2)

**Goal**: "Ma ria", "MariaJose" e conectivo ausente ou trocado são encontrados como aproximados, com 100%.

**Independent Test**: em `fuzzy_tree`, com `--fuzzy`, "MariaJose da Silva", "Ma ria Jose da Silva" e "Maria José Silva" ficam em `aproximados\` com `similaridade=100%`; sem `--fuzzy`, "Maria  José" (espaço duplo) continua exato.

### Testes

- [ ] T022 [P] [US3] Em `tests/unit/matching/test_fuzzy.py`:
  - "MariaJose da Silva", "Ma ria Jose da Silva", "Maria José Silva" e "Maria José de Silva" → aproximados com `similarity == 100`;
  - termo só de conectivos (`"de da"`) não tem busca aproximada;
  - conectivos não contam na tolerância por palavra.
- [ ] T023 [P] [US3] Em `tests/integration/test_extract_fuzzy.py`: as três páginas de espaço/conectivo em `aproximados\`, com `100%` no relatório; sem `--fuzzy`, "Maria  José" continua exato (regressão da 001).

### Implementação

- [ ] T024 [US3] Em `src/spdf/matching/fuzzy.py`, tornar opcionais os conectivos de `CONNECTORS` (`data-model.md: FuzzyMatcher.CONNECTORS`): removidos das formas compactas do termo e da página, fora da validação por palavra, e termo só de conectivos sem busca aproximada (FR-003b). Faz passar T022 e T023.

---

## Phase 6: User Story 4 — Ajustar o rigor e deixar a busca aproximada sempre ligada (Priority: P2)

**Goal**: `--fuzzy-threshold`, `--no-fuzzy`, `fuzzy.enabled` e `fuzzy.threshold` seguem a tabela do [R8](research.md#r8-opções-e-configuração), com as linhas informativas no resumo.

**Independent Test**: com `fuzzy.enabled = true` e `fuzzy.threshold = 90`, uma busca sem opções usa a busca aproximada com 90 e mostra a linha da configuração; `--no-fuzzy` desliga; `--exact` desliga com aviso.

### Testes

- [ ] T025 [P] [US4] Em `tests/unit/search/test_config_admin.py`, o `effective_extract_settings` parametrizado com as linhas da tabela do R8:
  - ligado ou desligado e a origem (`cli`/`config`);
  - `ExtractSettings.fuzzy_skipped` = `exact`/`regex` quando a busca veio da configuração;
  - `ConfigUsageError` com as mensagens do [cli-fuzzy.md](contracts/cli-fuzzy.md#validação-antes-de-começar-código-2-nada-é-criado);
  - `fuzzy.threshold` gravado nunca dispara erro;
  - `--fuzzy-threshold` vence a chave.
- [ ] T026 [P] [US4] Em `tests/unit/report/test_fuzzy_report.py`, as linhas `ℹ Busca aproximada ligada pela configuração...` e `ℹ Busca aproximada desligada nesta busca: não combina com --exact`, também em `QUIET`.
- [ ] T027 [P] [US4] Em `tests/integration/test_extract_fuzzy.py` e `tests/integration/test_config_cli.py`:
  - `--fuzzy --fuzzy-threshold 99` só traz as aproximadas de 100%;
  - `fuzzy.enabled` com `-q` mostra a linha da configuração;
  - `--no-fuzzy` não traz aproximados;
  - `fuzzy.enabled` com `--exact` traz só exatos e mostra o aviso;
  - os erros de uso do contrato saem com 2;
  - `spdf config set fuzzy.threshold 150` sai com 2 e `set fuzzy.enabled sim` com 0.

### Implementação

- [ ] T028 [US4] Em `src/spdf/search/config_admin.py`, completar a tabela do R8 no `effective_extract_settings`:
  - `ExtractRequest.no_fuzzy` e `ExtractRequest.fuzzy_threshold` (`data-model.md: ExtractRequest.no_fuzzy`, `ExtractRequest.fuzzy_threshold`);
  - `fuzzy.enabled` e `fuzzy.threshold` pelo `resolve`;
  - `ExtractSettings.fuzzy_source` e `ExtractSettings.fuzzy_skipped` (`data-model.md: ExtractSettings.fuzzy_source`, `ExtractSettings.fuzzy_skipped`);
  - mensagens de uso e faixa 0–100.

  Faz passar T025.
- [ ] T029 [US4] Em `src/spdf/cli/app.py`, criar `--no-fuzzy` e `--fuzzy-threshold` e preencher `ExtractOptions.fuzzy_source` e `ExtractOptions.fuzzy_skipped` (`data-model.md: ExtractOptions.fuzzy_source`, `ExtractOptions.fuzzy_skipped`).
- [ ] T030 [US4] Em `src/spdf/search/extract_pipeline.py`, preencher `RunReport.fuzzy_from_config` e `RunReport.fuzzy_skipped` (`data-model.md: RunReport.fuzzy_from_config`, `RunReport.fuzzy_skipped`). Em `src/spdf/report/console.py`, as linhas informativas do contrato. Faz passar T026 e T027.

---

## Phase 7: User Story 5 — Ver o que foi aproximado sem gerar nada (Priority: P3)

**Goal**: `--dry-run --fuzzy` marca as páginas aproximadas com a porcentagem.

**Independent Test**: `--dry-run --fuzzy` mostra `(aprox. N%)` e não cria nada.

- [ ] T031 [P] [US5] Em `tests/unit/report/test_fuzzy_report.py`, a tabela do `dry_run_table` com `páginas 3, 5 (aprox. 89%)`, conforme o [contrato](contracts/cli-fuzzy.md#--dry-run).
- [ ] T032 [P] [US5] Em `tests/integration/test_extract_fuzzy.py`, `--dry-run --fuzzy` mostra a marcação e não cria a pasta de saída.
- [ ] T033 [US5] Em `src/spdf/report/console.py`, marcar no `dry_run_table` as páginas com `Match.kind` = `MatchKind.APPROXIMATE` usando `Match.similarity` (`data-model.md: Match.kind`, `Match.similarity`). Faz passar T031 e T032.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T034 [P] Criar `scripts/fuzzy_approval.py` conforme o [R10](research.md#r10-teste-de-aprovação-com-páginas-reais-sc-006):
  - mesma pasta e mesmo gabarito do `ocr_approval.py`;
  - conta exatos, aproximados (limiares 80, 85 e 90), não encontrados e falsos positivos;
  - só números.

  Criar `tests/test_fuzzy_approval_privacy.py`, no modelo do `tests/test_ocr_approval_privacy.py`: a saída não contém nomes nem trechos.
- [ ] T035 [P] Em `tests/benchmark/test_throughput.py`, acrescentar a medição com `--fuzzy` (SC-005) e manter a referência sem ele (SC-004).
- [ ] T036 [P] Criar `docs/adr/0013-algoritmo-da-busca-aproximada.md`, com a RapidFuzz como dependência obrigatória, as formas compactas, a validação por palavra, os conectivos opcionais e as 5 tentativas, complementando o ADR 0007. Pôr na lista de `docs/adr/README.md`.
- [ ] T037 [P] Atualizar a documentação (FR-020):
  - `docs/CLI.md`: opções, regras, exemplo de resultado e relatório na ordem real, chaves `fuzzy.*` na seção `spdf config`;
  - `docs/ARQUITETURA.md`: `matching/fuzzy.py`, campos novos de `Match`, stack com a versão da RapidFuzz;
  - `README.md`: opções, exemplo e roadmap;
  - `docs/ROADMAP.md`: 003 implementada (v0.5.0);
  - `CONTRIBUTING.md`: o exemplo `fuzzy.threshold` passa a apontar para a chave real.
- [ ] T038 Versão `0.5.0` em `src/spdf/__init__.py` e entrada em `CHANGELOG.md` (Added: `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold`, chaves, subpasta, colunas; Changed: dependência `rapidfuzz`).
- [ ] T039 Auditoria dos Princípios I e III: toda gravação do `Exporter` na subpasta passa pelo `InputGuard`, e nenhuma aproximada chega à pasta principal (busca nos testes e no código). Registrar em `specs/003-fuzzy-search/checklists/validation.md`.
- [ ] T040 Rodar `pytest`, `lint-imports` e `pytest -m benchmark -s`, e executar os cenários F1 a F14 do [quickstart.md](quickstart.md). Registrar em `specs/003-fuzzy-search/checklists/validation.md`, com o teste de aprovação real (SC-006) marcado como **pendente, a cargo do usuário**.

---

## Dependencies & Execution Order

```
Setup (T001–T002) ──► Foundational (T003–T005) ──► US1 (T006–T017) ──┬──► US2 (T018–T021)
                                                                     ├──► US3 (T022–T024)
                                                                     ├──► US4 (T025–T030)
                                                                     └──► US5 (T031–T033) ──► Polish (T034–T040)
```

- **US1** cria o `FuzzyMatcher`, a divisão no `Exporter`, as colunas e as linhas do resumo; as demais histórias dependem dela.
- **US2 e US3** estendem o `matching/fuzzy.py` e podem ser feitas em qualquer ordem, mas tocam o mesmo arquivo: US2 → US3.
- **US4** mexe em `config_admin.py`, `app.py`, `extract_pipeline.py` e `console.py`, e não depende de US2 e US3. **US5** só mexe no `console.py`.
- **Dentro de cada história:** testes primeiro, depois `shared` → `matching` → `search` → `export`/`report` → `cli`.

### Parallel Opportunities

| Fase | Grupo paralelo |
|---|---|
| Setup | T001 e T002 |
| US1 (testes) | T006, T007, T008, T009 e T010 |
| US1 (impl.) | T011; T013 e T014 em paralelo depois de T003; T012 → T015 → T016 → T017 |
| US2 / US3 / US4 / US5 (testes) | os testes de cada fase entre si |
| Polish | T034 a T037 |

## Parallel Example: User Story 1

```text
Task: "T006 tests/unit/matching/test_fuzzy.py"
Task: "T007 tests/unit/search/test_worker_fuzzy.py"
Task: "T008 tests/unit/export/test_writer_fuzzy.py"
Task: "T009 tests/unit/report/test_fuzzy_report.py"
Task: "T010 tests/integration/test_extract_fuzzy.py"

Task: "T013 src/spdf/export/writer.py"
Task: "T014 src/spdf/report/csv_report.py"
```

## Implementation Strategy

1. **Setup e Foundational:** dependência, massa de teste, contratos e chaves, sem mudança visível.
2. **US1 (MVP):** `--fuzzy` com letras trocadas, a pasta `aproximados\`, o relatório e o resumo. **Validar** com F1 a F4.
3. **US2:** números sempre exatos, a proteção mais importante; termos curtos.
4. **US3:** espaços e conectivos.
5. **US4:** limiar, `--no-fuzzy` e configuração.
6. **US5 e Polish:** `--dry-run`, o script de aprovação, ADR, documentação, `0.5.0` e validação. O teste de aprovação com páginas reais fica com o usuário, no escritório.

Ao final, a versão `0.5.0` está pronta na branch `feat/003-fuzzy-search`. **O merge na `main` só acontece a pedido do usuário.**

## Notes

- Commits por tarefa ou grupo lógico, em Conventional Commits em inglês, com o módulo como escopo (ex.: `feat(matching): add fuzzy matcher`).
- Evitar:
  - aproximada na pasta principal;
  - tolerância em palavra com dígito;
  - importar `rapidfuzz` sem a busca aproximada ligada;
  - o `cli` importar `matching`;
  - gravar fora da pasta da execução.
