---

description: "Task list for feature 002 — OCR with pluggable engines and cache"
---

# Tasks: OCR opcional com motores plugáveis e cache

**Input**: Design documents from `specs/002-ocr-cache/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Testes primeiro em cada história, e eles devem falhar antes da implementação.
- Testes que dependem de um motor real são **pulados com motivo** quando o motor não estiver pronto na máquina.
- Todo teste de integração usa `SPDF_CACHE_DIR` numa pasta temporária e as fixtures de integridade da entrada (`sample_tree`/`clean_tree` ou equivalentes).

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: ExtractOptions.ocr` apontam para a definição canônica do campo.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1, US2, US3

---

## Phase 1: Setup

- [X] T001 Atualizar `pyproject.toml` conforme o [research R11](research.md#r11-empacotamento):
  - extras `windows-ocr` (os 5 pacotes `winrt-*`, com marcador `sys_platform == 'win32'`), `rapidocr` (`rapidocr>=3.10`, `onnxruntime>=1.32`) e `ocr` (os dois);
  - o extra `dev` passa a incluir `ocr` e `psutil` (BSD, para medir a memória no benchmark);
  - `[project.entry-points."spdf.ocr_engines"]` com `windows = "spdf.extraction.ocr.engines.windows:WindowsOcrEngine"` e `rapidocr = "spdf.extraction.ocr.engines.rapidocr:RapidOcrEngine"`.

  Reinstalar com `.venv\Scripts\python -m pip install -e ".[dev]"` e confirmar que `importlib.metadata.entry_points(group="spdf.ocr_engines")` lista os dois nomes.

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase.

- [X] T002 [P] Estender `src/spdf/shared/contracts.py` conforme o [data-model.md](data-model.md):
  - `ExtractOptions`: `ocr`, `ocr_engine`, `ocr_min_chars`, `ocr_dpi`, `ocr_force` e `use_cache` (`data-model.md: ExtractOptions.ocr`, `ExtractOptions.ocr_engine`, `ExtractOptions.ocr_min_chars`, `ExtractOptions.ocr_dpi`, `ExtractOptions.ocr_force`, `ExtractOptions.use_cache`);
  - `TextSource.OCR` (`data-model.md: PageText.source`);
  - `Match.via_ocr`, com padrão `False` (`data-model.md: Match.via_ocr`);
  - o dataclass novo `OcrPageFailure` (`data-model.md: OcrPageFailure.relative_path`, `.page_number`, `.detail`);
  - `FileResult.pages_ocr`, `.pages_ocr_cached` e `.ocr_failures` (`data-model.md: FileResult.pages_ocr`, `.pages_ocr_cached`, `.ocr_failures`);
  - `FailureReason.OCR_ERROR` (`data-model.md: FailureReason.OCR_ERROR`);
  - `RunReport.pages_ocr`, `.pages_ocr_cached`, `.ocr_failures` e `.ocr_engine` (`data-model.md: RunReport.pages_ocr`, `.pages_ocr_cached`, `.ocr_failures`, `.ocr_engine`).

  `RunReport.exit_code()` passa a retornar 3 também quando houver `ocr_failures`. Todos os campos novos têm padrão que mantém o comportamento da 0.2.0. Exportar tudo em `src/spdf/shared/__init__.py`.
- [X] T003 [P] Criar `src/spdf/shared/ocr.py` com o contrato público do plugin ([contracts/ocr-plugin-api.md](contracts/ocr-plugin-api.md)):
  - `OCR_API_VERSION = 1`;
  - `PageImage` (`data-model.md: PageImage.width`, `.height`, `.dpi`, `.rgba`);
  - `EngineStatus` (`data-model.md: EngineStatus.name`, `.ready`, `.reason`, `.is_default`, `.api_version`);
  - `CacheStats` (`data-model.md: CacheStats.path`, `.size_bytes`, `.pages`, `.limit_bytes`);
  - o protocolo `OcrEngine` (`data-model.md: OcrEngine.name`, `.api_version`, `.max_dimension`, `.max_workers`, `.check`, `.recognize`);
  - a constante `DEFAULT_ENGINE = "windows"`.

  Exportar em `src/spdf/shared/__init__.py`.
- [X] T004 [P] Criar os utilitários de teste:
  - em `tests/pdf_factory.py`:
    - `make_scanned_pdf(path, pages)`: texto → imagem a 300 dpi, degradada (rotação, desfoque, ruído) → PDF só com imagem;
    - `make_scanned_with_text_layer(path, lines, layer_text)`: página-imagem com uma camada de texto de ≥ 50 caracteres que **não** contém o nome;
  - `tests/fake_ocr.py`: `FakeEngine`, que implementa o protocolo `OcrEngine`, devolve textos pré-definidos por página, pode ser configurado para lançar exceção e conta as chamadas.
- [X] T005 Criar `tests/unit/extraction/ocr/__init__.py` e `tests/unit/extraction/ocr/test_registry.py`, com os entry points simulados (monkeypatch):
  - descoberta dos motores e marcação do padrão (`windows`);
  - nome desconhecido gera erro com a lista de disponíveis;
  - `api_version` diferente gera `EngineStatus` não pronto, com mensagem de versão;
  - exceção ao importar ou instanciar o motor gera `EngineStatus` "com erro", sem derrubar o programa;
  - um motor de terceiros aparece na lista.
- [X] T006 Implementar `src/spdf/extraction/ocr/registry.py`, conforme o [research R4](research.md#r4-mecanismo-de-plugins) e `data-model.md: EngineStatus`. Depende de T003.
  - `discover_engines() -> dict[str, EntryPoint]` (grupo `spdf.ocr_engines`);
  - `load_engine(name) -> OcrEngine`, que confere `api_version` e lança `ValueError` com a mensagem do [contrato](contracts/cli-ocr.md#validação-antes-de-começar-código-2-nada-é-criado);
  - `engine_statuses() -> list[EngineStatus]`.

  Criar `src/spdf/extraction/ocr/__init__.py` exportando a API.

**Checkpoint**: `pytest` e `lint-imports` verdes; T005 passa.

---

## Phase 3: User Story 1 — Encontrar o funcionário também nas páginas escaneadas (Priority: P1) 🎯 MVP

**Goal**: `spdf e -t TERMO --ocr`, com o motor padrão `windows`. O OCR roda só nas páginas sem texto, com menos de `--ocr-min-chars` caracteres ou, com `--ocr-force`, nas que são ≥ 80% imagem. A página entra se o termo estiver em qualquer um dos textos. O resumo e o relatório indicam o OCR. Ainda **sem cache** (US2).

**Independent Test**: com uma pasta de PDFs com texto e escaneados, comparar a execução com e sem `--ocr`: só com `--ocr` as páginas escaneadas entram, com `via_ocr=sim`; sem `--ocr`, o resultado é idêntico ao da 0.2.0 mais a sugestão de `--ocr`.

### Tests for User Story 1 ⚠️

- [X] T007 [P] [US1] `tests/unit/extraction/ocr/test_render.py`:
  - a `PageImage` tem as dimensões esperadas para o `--ocr-dpi` e `len(rgba) == w*h*4` (`data-model.md: PageImage.rgba`);
  - a escala é reduzida quando a página excederia `OcrEngine.max_dimension`;
  - uma página enorme (ex.: A0) com um motor sem `max_dimension` é limitada ao teto global de 10.000 px no maior lado (`data-model.md: PageImage.width`, `PageImage.height`);
  - a cobertura de imagem é ≥ 0,8 numa página escaneada e ≈ 0 numa página de texto.
- [X] T008 [P] [US1] `tests/unit/extraction/test_ocr_pages.py`, com o `FakeEngine`:
  - página sem texto passa pelo OCR;
  - página com menos de `ExtractOptions.ocr_min_chars` caracteres passa pelo OCR;
  - página com texto suficiente **não** passa;
  - com `ExtractOptions.ocr_force` e cobertura ≥ 0,8, passa;
  - os dois textos são entregues com `PageText.source` correto;
  - exceção do motor numa página gera `OcrPageFailure` e as demais páginas continuam.
- [X] T009 [P] [US1] `tests/unit/extraction/ocr/test_windows_engine.py` (pulado se o motor não estiver pronto):
  - reconhece "MARIA JOSÉ DA SILVA" numa página escaneada sintética;
  - `check()` devolve não pronto, com a instrução do idioma, quando nenhuma tag `pt-*` estiver disponível (lista de idiomas simulada).
- [X] T010 [P] [US1] `tests/unit/report/test_ocr_report.py`:
  - **CSV:** a coluna `via_ocr` vem em 6º lugar, com `sim`/`não`, e as linhas `não verificado: falha no OCR` trazem o número da página ([contracts/relatorio-csv-ocr.md](contracts/relatorio-csv-ocr.md));
  - **resumo:** mostra as linhas de OCR e a sugestão de `--ocr` quando houver páginas sem texto e o OCR estiver desligado ([contracts/cli-ocr.md](contracts/cli-ocr.md#saídas-no-console-acréscimos)).
- [X] T011 [US1] `tests/integration/test_extract_ocr.py`: cenários 1 a 7 da US1 da [spec](spec.md#user-story-1---encontrar-o-funcionário-também-nas-páginas-escaneadas-priority-p1), com o motor `windows` (pulado se não estiver pronto):
  - página escaneada encontrada, com `via_ocr=sim`;
  - sem `--ocr`, mesmas páginas, arquivos e código de saída da 0.2.0, com as adições compatíveis do FR-006: a sugestão de `--ocr` no resumo e a coluna `via_ocr` (toda `não`) ao fim do relatório, com as 5 colunas anteriores inalteradas;
  - página com texto não passa pelo OCR (contagem no resumo);
  - `--ocr-force` encontra o nome na página com camada de texto ruim;
  - `--ocr-force`, `--ocr-min-chars` e `--ocr-dpi` sem `--ocr` saem com código 2;
  - `--ocr-min-chars -1` e `--ocr-dpi 50` saem com código 2;
  - a integridade da entrada é preservada.

### Implementation for User Story 1

- [X] T012 [P] [US1] Implementar `src/spdf/extraction/ocr/render.py`, conforme o [research R5 e R6](research.md#r5-seleção-das-páginas-para-ocr):
  - `render_page(page, dpi, max_dimension) -> PageImage`: RGBA via `force_bitmap_format` BGRA com `rev_byteorder=True`, escala reduzida para que o maior lado fique ≤ min(10.000 px, `max_dimension`) (`data-model.md: PageImage.width`, `PageImage.height`, `PageImage.dpi`, `PageImage.rgba`);
  - `image_coverage(page) -> float`: soma de `get_bounds()` dos objetos-imagem, recortada à página e limitada a 1,0.
- [X] T013 [P] [US1] Implementar `src/spdf/extraction/ocr/engines/__init__.py` e `src/spdf/extraction/ocr/engines/windows.py`, conforme o [research R2](research.md#r2-ocr-do-windows-viabilidade). Os imports de `winrt` são feitos só dentro dos métodos.
  - `WindowsOcrEngine`: `name="windows"`, `api_version=1`, `max_dimension=10000`, `max_workers=None` (`data-model.md: OcrEngine.max_dimension`, `.max_workers`);
  - `check()`: diz se não está instalado (`pip install spdf[windows-ocr]`) ou se falta o idioma pt-BR, com a instrução de instalação e a alternativa `--ocr-engine rapidocr`;
  - `recognize()`: `SoftwareBitmap` RGBA8, executado com `asyncio.run`.
- [X] T014 [US1] Criar `src/spdf/extraction/ocr/context.py` com `OcrContext(engine, min_chars, dpi, force)`. Depende de T012.
  - mantém os contadores `pages_ocr` e `failures` (`data-model.md: FileResult.pages_ocr`, `OcrPageFailure`);
  - `page_texts(pdf_file, page, layer_text) -> list[PageText]`: decide se a página precisa de OCR (`data-model.md: ExtractOptions.ocr_min_chars`, `.ocr_force`) e devolve o texto da camada mais, se for o caso, o de OCR (`data-model.md: PageText.source`); exceções do motor viram `OcrPageFailure`.

  Estender `src/spdf/extraction/pdf_text.py` para que `iter_page_texts(pdf_file, ocr: OcrContext | None = None)` repasse cada página ao contexto quando houver um.
- [X] T015 [US1] Estender `src/spdf/search/worker.py`. Depende de T006, T013 e T014.
  - quando `data-model.md: ExtractOptions.ocr` está ligado, carregar o motor **uma vez por processo** (cache por nome) e criar o `OcrContext`;
  - comparar primeiro o texto da camada e depois o do OCR; quando o termo estiver só no do OCR, gerar o `Match` com `via_ocr=True` (`data-model.md: Match.via_ocr`);
  - preencher `FileResult.pages_ocr` e `FileResult.ocr_failures`.
- [X] T016 [US1] Criar `src/spdf/search/ocr_admin.py`. Expor em `src/spdf/search/__init__.py`.
  - `validate_ocr(options) -> int`: resolve o motor (`data-model.md: ExtractOptions.ocr_engine`, `None` = `DEFAULT_ENGINE`), confere que está instalado e pronto e lança `ValueError` com a mensagem do [contrato](contracts/cli-ocr.md#validação-antes-de-começar-código-2-nada-é-criado), **sem trocar de motor**;
  - devolve o número efetivo de processos, `min(workers, engine.max_workers)`, ou `workers` se o motor não declarar limite (`data-model.md: OcrEngine.max_workers`).
- [X] T017 [US1] Estender `src/spdf/search/extract_pipeline.py`:
  - usar o número de processos devolvido pelo `validate_ocr` quando o OCR estiver ligado;
  - repassar as configurações de OCR ao `process_file`;
  - acumular `RunReport.pages_ocr` e `RunReport.ocr_failures` e preencher `RunReport.ocr_engine` (`data-model.md: RunReport.pages_ocr`, `.ocr_failures`, `.ocr_engine`).
- [X] T018 [US1] Estender `src/spdf/report/console.py` e `src/spdf/report/csv_report.py`:
  - **resumo:** as linhas de OCR e de falhas de OCR, e a sugestão de `--ocr` ([contracts/cli-ocr.md](contracts/cli-ocr.md#saídas-no-console-acréscimos));
  - **`RunAccumulator`:** os campos novos;
  - **CSV:** a coluna `via_ocr` e as linhas de falha de OCR com `FailureReason.OCR_ERROR` ([contracts/relatorio-csv-ocr.md](contracts/relatorio-csv-ocr.md)).
- [X] T019 [US1] Estender o `extract` em `src/spdf/cli/app.py` com `--ocr`, `--ocr-min-chars`, `--ocr-dpi` e `--ocr-force` (`data-model.md: ExtractOptions.ocr`, `ExtractOptions.ocr_min_chars`, `ExtractOptions.ocr_dpi`, `ExtractOptions.ocr_force`).
  - validações do contrato: as opções de OCR exigem `--ocr`, e as faixas de valores são conferidas;
  - chamar `search.validate_ocr` antes de começar; um erro sai com código 2.

**Checkpoint**: T007 a T011 verdes, `lint-imports` verde. **MVP da 002**: o OCR já é utilizável.

---

## Phase 4: User Story 2 — Repetir buscas sem esperar o OCR de novo (Priority: P2)

**Goal**: o texto do OCR é guardado e reaproveitado:
- uma entrada por arquivo + página + motor, substituída quando o arquivo muda;
- teto de 1 GiB, com descarte dos menos usados;
- `--no-cache` e `spdf clear-cache`;
- o que já foi lido sobrevive a um Ctrl+C.

**Independent Test**: duas buscas seguidas com `--ocr` sobre a mesma pasta. Na segunda, o resumo indica as páginas reaproveitadas e a parte de OCR é muito mais rápida; o resultado é idêntico.

### Tests for User Story 2 ⚠️

- [X] T020 [P] [US2] `tests/unit/extraction/ocr/test_cache.py`, conforme `data-model.md: OcrCacheEntry`:
  - **validade e substituição:** a entrada é válida só se `size`, `mtime_ns` e `dpi` coincidirem; quando o arquivo muda, a entrada é substituída, e não acumulada;
  - **separação por motor:** textos de motores diferentes não se misturam;
  - **uso e descarte:** `last_used` é atualizado nos acertos; acima do teto (passado como parâmetro pequeno), as entradas de menor `last_used` são descartadas até que o **tamanho do arquivo** (banco + WAL), depois do `VACUUM`, fique em ≤ 90% do teto (SC-008);
  - **administração:** `clear()` devolve os bytes liberados e remove `-wal`/`-shm`; `stats()` preenche `CacheStats`;
  - **ambiente:** dois processos gravando ao mesmo tempo funcionam; `SPDF_CACHE_DIR` muda o local; caminhos com caixas diferentes são a mesma chave.
- [X] T021 [US2] `tests/integration/test_extract_ocr_cache.py`: cenários 1 a 6 da US2 da [spec](spec.md#user-story-2---repetir-buscas-sem-esperar-o-ocr-de-novo-priority-p2), com o motor `windows` (pulado se não estiver pronto):
  - a segunda execução reaproveita, e o resumo mostra "reaproveitadas do cache";
  - um arquivo alterado tem o OCR refeito;
  - `--no-cache` refaz o OCR;
  - `spdf clear-cache` informa os bytes liberados e deixa o cache vazio;
  - `--dry-run` também grava no cache;
  - com um `KeyboardInterrupt` simulado em processo (como em `test_interrupt.py`), as páginas lidas antes ficam guardadas;
  - `SPDF_CACHE_DIR` dentro da entrada é recusado com código 2.

### Implementation for User Story 2

- [X] T022 [US2] Implementar `src/spdf/extraction/ocr/cache.py` com a classe `OcrCache`, conforme o [research R7](research.md#r7-cache):
  - **local:** `SPDF_CACHE_DIR` ou `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3`;
  - **banco:** WAL, `busy_timeout` de 30 s, tabela `ocr_text` (`data-model.md: OcrCacheEntry.path`, `OcrCacheEntry.page`, `OcrCacheEntry.engine`, `OcrCacheEntry.size`, `OcrCacheEntry.mtime_ns`, `OcrCacheEntry.dpi`, `OcrCacheEntry.text`, `OcrCacheEntry.bytes`, `OcrCacheEntry.last_used`);
  - **operações:**
    - `get(pdf_file, page, engine, dpi)`;
    - `put(...)`, com commit por página e `INSERT OR REPLACE`;
    - `touch(keys)`;
    - `enforce_limit(limit_bytes=1 GiB)`: enquanto o tamanho do arquivo (banco + WAL) passar de 90% do teto, apaga as entradas de menor `last_used` (a soma de `bytes` estima quantas) e roda `wal_checkpoint(TRUNCATE)` e `VACUUM`;
    - `clear() -> int`;
    - `stats() -> CacheStats` (`data-model.md: CacheStats.path`, `.size_bytes`, `.pages`, `.limit_bytes`).

  Exportar em `src/spdf/extraction/ocr/__init__.py`.
- [X] T023 [US2] Integrar o cache ao `OcrContext` (`src/spdf/extraction/ocr/context.py`) e ao worker (`src/spdf/search/worker.py`):
  - **leitura:** consultar antes de reconhecer, a menos que `data-model.md: ExtractOptions.use_cache` seja `False`;
  - **gravação:** sempre gravar depois de reconhecer;
  - **uso:** atualizar o `last_used` dos acertos ao fim de cada arquivo;
  - **contagem:** preencher `FileResult.pages_ocr_cached` (`data-model.md: FileResult.pages_ocr_cached`).
- [X] T024 [US2] Estender `src/spdf/search/extract_pipeline.py`:
  - validar a pasta do cache com `InputGuard.check_write_target` antes de começar;
  - chamar `OcrCache.enforce_limit()` ao final, inclusive depois de uma interrupção;
  - acumular `RunReport.pages_ocr_cached` (`data-model.md: RunReport.pages_ocr_cached`).

  Em `src/spdf/search/ocr_admin.py`, acrescentar `clear_ocr_cache() -> int`.
- [X] T025 [US2] Em `src/spdf/cli/app.py`:
  - acrescentar `--no-cache` ao `extract` (`data-model.md: ExtractOptions.use_cache`), que exige `--ocr`;
  - criar o subcomando `clear-cache`, que chama `search.clear_ocr_cache()` e imprime "Texto guardado apagado: X liberados." ou "Nenhum texto guardado.", com código 0 ([contrato](contracts/cli-ocr.md#spdf-clear-cache)).

**Checkpoint**: US1 e US2 verdes.

---

## Phase 5: User Story 3 — Escolher e verificar o motor de OCR (Priority: P3)

**Goal**: `--ocr-engine` (incluindo o `rapidocr`), `spdf check-ocr` e mensagens claras para motor desconhecido, não instalado, não pronto ou incompatível. Motores de terceiros são descobertos.

**Independent Test**: `spdf check-ocr` lista `windows` (padrão) e `rapidocr` com os estados e o uso do cache; uma busca com `--ocr-engine rapidocr` funciona; motor inexistente ou opção sem `--ocr` saem com código 2.

### Tests for User Story 3 ⚠️

- [X] T026 [P] [US3] `tests/unit/extraction/ocr/test_rapidocr_engine.py` (pulado se não estiver instalado):
  - reconhece "MARIA JOSÉ DA SILVA" numa página escaneada sintética;
  - declara `max_workers == 4` (`data-model.md: OcrEngine.max_workers`);
  - `check()` sem o pacote instalado (import simulado) devolve a instrução `pip install spdf[rapidocr]`.
- [X] T027 [P] [US3] `tests/unit/search/test_ocr_admin.py`, com o registro simulado:
  - `validate_ocr` com nome desconhecido, motor não pronto ou `api_version` incompatível lança `ValueError` com as mensagens do contrato e **nunca** escolhe outro motor;
  - o número efetivo de processos respeita `max_workers`;
  - `ocr_status()` devolve os `EngineStatus` e o `CacheStats`.

  Criar `tests/unit/search/__init__.py`.
- [X] T028 [US3] `tests/integration/test_check_ocr.py`: cenários 1 a 6 da US3 da [spec](spec.md#user-story-3---escolher-e-verificar-o-motor-de-ocr-priority-p3):
  - a saída do `spdf check-ocr` segue o [contrato](contracts/cli-ocr.md#spdf-check-ocr): motores, padrão, linha do cache e aviso de dados pessoais; código 0 com o padrão pronto;
  - `--ocr --ocr-engine rapidocr` sobre um PDF escaneado de 1 página encontra o nome (pulado se o rapidocr não estiver instalado);
  - `--ocr-engine xyz` sai com código 2, listando os disponíveis;
  - `--ocr-engine` sem `--ocr` sai com código 2;
  - `check-ocr` e `clear-cache` não têm atalho: `spdf c` e `spdf cc` saem com código 2 (FR-023).

### Implementation for User Story 3

- [X] T029 [P] [US3] Implementar `src/spdf/extraction/ocr/engines/rapidocr.py`, conforme o [research R1](research.md#r1-rapidocr-instalação-licenças-desempenho). Os imports de `rapidocr` e `numpy` são feitos só dentro dos métodos.
  - `RapidOcrEngine`: `name="rapidocr"`, `api_version=1`, `max_dimension=None`, `max_workers=4` (`data-model.md: OcrEngine.max_workers`);
  - `check()`: diz se o pacote está instalado (`pip install spdf[rapidocr]`);
  - `recognize()`: converte o RGBA em um array RGB e junta as linhas de `res.txts`.
- [X] T030 [US3] Estender `src/spdf/search/ocr_admin.py`:
  - `ocr_status() -> tuple[list[EngineStatus], CacheStats | None]` (`data-model.md: EngineStatus`, `CacheStats`);
  - `validate_ocr` passa a tratar o nome explícito, o desconhecido e o incompatível, conforme o [contrato](contracts/cli-ocr.md#validação-antes-de-começar-código-2-nada-é-criado).
- [X] T031 [US3] Em `src/spdf/cli/app.py`:
  - acrescentar `--ocr-engine` ao `extract` (`data-model.md: ExtractOptions.ocr_engine`);
  - criar o subcomando `check-ocr`, que imprime os motores (✔/✖, motivo, padrão), o uso do cache em relação ao teto, o caminho do arquivo e o aviso de dados pessoais ([contrato](contracts/cli-ocr.md#spdf-check-ocr)); código 0 se o padrão estiver pronto, 1 caso contrário.

**Checkpoint**: todas as histórias verdes.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T032 [P] Criar `scripts/ocr_approval.py <pasta> <gabarito.csv>`, conforme o [research R13](research.md#r13-teste-de-aprovação-sc-001-sem-expor-dados) e o [quickstart](quickstart.md#teste-de-aprovação-no-escritório-com-dados-reais):
  - roda todos os motores prontos em cada página do gabarito;
  - imprime **só** a tabela de métricas: páginas, encontrados (%), acentos exatos (%), s/página e falhas;
  - não grava nada.
- [X] T033 [P] Criar `tests/test_ocr_approval_privacy.py`: roda o script sobre PDFs escaneados sintéticos e um gabarito, e verifica que a saída contém as métricas e **não** contém nenhum nome do gabarito nem texto das páginas (fitness function de LGPD).
- [X] T034 [P] Incluir na amostra (`tests/conftest.py`, `_sample_spec`) e em `scripts/make_sample.py` um PDF escaneado com o nome e uma página escaneada com camada de texto ruim, usando os utilitários do T004.
- [X] T035 [P] Estender `tests/benchmark/test_throughput.py` com:
  - páginas/s com OCR para cada motor pronto;
  - a razão entre a primeira e a segunda passada com cache (SC-002, meta ≥ 10×);
  - o tempo sem `--ocr`, comparado com a referência registrada na validação da 001 (~5.600 páginas/s com 14 processos, `specs/001-extract-pages/checklists/validation.md`), com o alerta se a queda passar de 5% (SC-003);
  - o **pico de memória** (soma dos processos, via `psutil`) de uma execução com `--ocr` para cada motor, registrado e comparado ao limite de 8 GB (SC-004).
- [X] T036 [P] Criar `docs/adr/0011-ocr-plugins-windows-padrao.md`, registrando:
  - o microkernel de motores dentro do filtro de extração (estilo híbrido);
  - o `windows` como padrão e o `rapidocr` como alternativa, sem troca automática;
  - o Tesseract descartado e o cache com teto.

  Marcar o [ADR 0003](../../docs/adr/0003-ocr-opcional-por-pagina.md) como "parcialmente substituído por 0011" (escolha do motor) e atualizar `docs/adr/README.md`.
- [X] T037 [P] Atualizar `docs/ARQUITETURA.md`:
  - §2: pipeline com microkernel na extração;
  - §3: `extraction/ocr`;
  - §5: `shared/ocr.py`;
  - §9: estrutura;
  - §10: stack e extras.
- [X] T038 [P] Atualizar a documentação de uso e a versão:
  - `docs/CLI.md`: seção de OCR conforme os contratos, com o padrão `windows`, os extras, `check-ocr`/`clear-cache` e o aviso de dados pessoais no cache;
  - `README.md`: instalação com extras, uso de `--ocr` e limitações atualizadas; selo de versão;
  - `docs/ROADMAP.md`: estado da 002;
  - `CHANGELOG.md`: `[0.3.0]`;
  - `src/spdf/__init__.py`: `__version__ = "0.3.0"`.
- [X] T039 Rodar `pytest`, `lint-imports` e `pytest -m benchmark -s` e executar os cenários O1 a O11 do [quickstart](quickstart.md). Também verificar a instalação **sem extras** num ambiente novo (`pip install -e .`):
  - `--ocr` sai com código 2 e diz `pip install spdf[windows-ocr]`;
  - sem `--ocr`, tudo funciona (FR-007).

  Registrar tudo em `specs/002-ocr-cache/checklists/validation.md`, com o teste de aprovação real marcado como **pendente, a cargo do usuário**.
- [X] T040 Auditoria dos Princípios I e II, registrada em `specs/002-ocr-cache/checklists/validation.md`:
  - toda gravação nova (cache) passa pelo `InputGuard` e fica fora da entrada;
  - nenhuma chamada de rede em `src/` (procurar por `requests`, `urllib`, `http`, `socket`);
  - os modelos do rapidocr são carregados do pacote, sem download.

---

## Phase 7: User Story 1 (ajuste) — Orientação automática do conteúdo

**Goal**: corrigir o OCR de páginas em pé com o formulário deitado (conteúdo girado 90° no sentido horário), causa do 0% real do windows (FR-002b, FR-002c, SC-009; [research R15](research.md#r15-orientação-do-conteúdo-ajuste-após-o-teste-de-aprovação-real)).

**Independent Test**: num PDF escaneado com o conteúdo girado no sentido horário, `--ocr` (auto) e `--ocr-rotate cw` encontram o nome com o motor windows; `--ocr-rotate none` não encontra.

### Tests ⚠️

- [ ] T041 [P] [US1] `tests/unit/extraction/ocr/test_orientation.py`:
  - a pontuação do léxico é alta para o texto certo e ≈ 0 para o lixo invertido (`leuop aseq opqes`);
  - o mapeamento das opções para o giro da imagem (`data-model.md: ExtractOptions.ocr_rotate`): `cw` → 270, `ccw` → 90, `180` → 180, `none` → 0;
  - com `auto`, a primeira tentativa é `cw`; a busca para na primeira orientação boa; sem nenhuma boa, fica a melhor;
  - a ordem se adapta: depois de várias páginas aceitas em `none`, `none` passa a ser tentada primeiro;
  - num lote homogêneo de 10 páginas (`FakeEngine` que só lê na orientação certa), há no máximo 12 chamadas ao motor (SC-009);
  - um modo fixo faz uma única tentativa.
- [ ] T042 [P] [US1] Em `tests/pdf_factory.py`, criar `make_rotated_scan_pdf(path, lines, direction="cw")`: um formulário em paisagem, girado dentro de uma folha A4 em pé, com o ruído dos escaneados.
- [ ] T043 [US1] `tests/integration/test_extract_ocr_rotation.py`, com o motor windows (pulado se não estiver pronto):
  - `--ocr` (auto) e `--ocr-rotate cw` encontram o nome no escaneado girado;
  - `--ocr-rotate none` não encontra;
  - `--ocr-rotate` sem `--ocr` e `--ocr-rotate xyz` saem com código 2;
  - o texto guardado com `none` não é reaproveitado com `auto` (`data-model.md: OcrCacheEntry.rotate`);
  - a integridade da entrada é preservada.

### Implementation

- [ ] T044 [P] [US1] Criar `src/spdf/extraction/ocr/orientation.py`:
  - o léxico do português;
  - `score_text(text) -> int`;
  - `MODES`: o mapa de opção para giro da imagem (`data-model.md: ExtractOptions.ocr_rotate`);
  - `OrientationChooser(mode)`, com `candidates()` na ordem adaptativa e `accept(rotation)`.
- [ ] T045 [US1] Integrar a orientação. Depende de T044.
  - `render_page(..., rotation=0)` em `src/spdf/extraction/ocr/render.py`;
  - `OcrSettings.rotate` e o laço de tentativas no `OcrContext` (`src/spdf/extraction/ocr/context.py`), com o escolhedor por processo;
  - no `src/spdf/extraction/ocr/cache.py`: a coluna `rotate` na validade (`data-model.md: OcrCacheEntry.rotate`) e `PRAGMA user_version = 2`, recriando um cache antigo.
- [ ] T046 [US1] Repassar a opção ao `OcrSettings` em `src/spdf/search/extract_pipeline.py` e criar `--ocr-rotate` em `src/spdf/cli/app.py` (`data-model.md: ExtractOptions.ocr_rotate`), com a validação de valores e a exigência de `--ocr`. Estender `src/spdf/shared/contracts.py` com `ExtractOptions.ocr_rotate`.

---

## Phase 8: Polish (ajuste)

- [ ] T047 [P] Atualizar `scripts/ocr_approval.py`:
  - a orientação automática, com a mesma rotina do núcleo;
  - as opções `--rotate`, `--dpi` e `--diagnostico` ([research R15](research.md#r15-orientação-do-conteúdo-ajuste-após-o-teste-de-aprovação-real)), sempre só com métricas.

  Estender `tests/test_ocr_approval_privacy.py` para cobrir o `--diagnostico`.
- [ ] T048 [P] Atualizar a documentação:
  - `docs/CLI.md` e `README.md`: o `--ocr-rotate`;
  - `CHANGELOG.md` (0.3.0);
  - o ADR 0011: uma nota sobre a orientação, como responsabilidade do núcleo.
- [ ] T049 Rodar `pytest`, `lint-imports` e o benchmark, e executar um cenário com escaneado girado. Registrar em `specs/002-ocr-cache/checklists/validation.md`, com o novo teste de aprovação real marcado como **pendente, a cargo do usuário**.

---

## Dependencies & Execution Order

```
Setup (T001) ──► Foundational (T002–T006) ──► US1 (T007–T019) ──┬──► US2 (T020–T025) ──┐
                                                                  └──► US3 (T026–T031) ──┴──► Polish (T032–T040)
```

- **US2 e US3** dependem da US1, porque estendem o `OcrContext`, o worker, o `ocr_admin` e a CLI criados nela. Entre si são independentes, mas tocam os mesmos arquivos (`ocr_admin.py`, `app.py`). A ordem recomendada é US2 → US3.
- **Dentro de cada história:** testes primeiro → `shared` → `extraction/ocr` → `search` → `report` → `cli`, a ordem das camadas do import-linter.

### Parallel Opportunities

| Fase | Grupo paralelo |
|---|---|
| Foundational | T002, T003 e T004 |
| US1 (testes) | T007, T008, T009 e T010 |
| US1 (impl.) | T012 e T013, depois T014 → T015 → T016 → T017 → T018 → T019 |
| US3 | T026, T027 e T029 |
| Polish | T032 a T038 |

## Parallel Example: User Story 1

```text
Task: "T007 tests/unit/extraction/ocr/test_render.py"
Task: "T008 tests/unit/extraction/test_ocr_pages.py"
Task: "T009 tests/unit/extraction/ocr/test_windows_engine.py"
Task: "T010 tests/unit/report/test_ocr_report.py"

Task: "T012 src/spdf/extraction/ocr/render.py"
Task: "T013 src/spdf/extraction/ocr/engines/windows.py"
```

## Implementation Strategy

1. **Setup e Foundational:** contratos, API de plugins e registro.
2. **US1:** OCR funcionando com o motor `windows`. **Validar** com uma busca real em escaneados.
3. **US2:** cache, que torna o uso diário viável.
4. **US3:** `rapidocr`, `--ocr-engine` e `check-ocr`.
5. **Polish:** o script do teste de aprovação vai para o usuário rodar no escritório, depois a documentação e a validação.

Ao final, a versão `0.3.0` está pronta na branch `feat/002-ocr-cache`. **O merge na `main` só acontece a pedido do usuário.**

## Notes

- Commits por tarefa ou grupo lógico, em Conventional Commits em inglês, com o módulo como escopo (ex.: `feat(extraction): add ocr engine registry`).
- Evitar: o `cli` importar `extraction`; trocar de motor automaticamente; qualquer gravação fora do `export`, do `report`, do log ou do cache.
