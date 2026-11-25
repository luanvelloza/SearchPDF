---

description: "Task list for feature 001 — spdf extract"
---

# Tasks: Extrair páginas por termo (`spdf extract`)

**Input**: Design documents from `specs/001-extract-pages/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos**. A constituição (Princípio VI) exige o teste de integridade da entrada e o de regras de arquitetura, e o [research.md R14](research.md#r14-estratégia-de-testes) define a estratégia. Em cada história, os testes vêm antes da implementação e devem **falhar** antes dela.

**Organization**: tarefas agrupadas por história de usuário, para que cada uma possa ser implementada e testada de forma independente.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: história a que a tarefa pertence (US1, US2, US3)
- Citações como `data-model.md: ExtractOptions.target` apontam para a definição canônica do campo e de suas regras. Elas não são repetidas aqui

## Path Conventions

Projeto único: `src/spdf/` e `tests/` na raiz, conforme [plan.md § Project Structure](plan.md#project-structure).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Inicialização do projeto e estrutura básica

- [X] T001 Criar o esqueleto de pastas do [plan.md § Source Code](plan.md#source-code-repository-root):
  - `src/spdf/__init__.py` com `__version__ = "0.1.0"`;
  - `src/spdf/__main__.py`, ainda vazio;
  - um `__init__.py` vazio em cada subpacote: `src/spdf/{cli,search,discovery,extraction,matching,export,report,shared}/`;
  - as pastas `tests/unit/{discovery,extraction,matching,export,report,shared}/`, `tests/integration/`, `tests/architecture/`, `tests/benchmark/` e `scripts/`.
- [X] T002 Criar `pyproject.toml` conforme [research R1 e R15](research.md#r15-empacotamento-para-desenvolvimento):
  - build backend `hatchling`;
  - `dynamic = ["version"]` com `[tool.hatch.version] path = "src/spdf/__init__.py"`;
  - `requires-python = ">=3.12"` e `license = "MIT"`;
  - dependências `pypdfium2>=5.15`, `typer>=0.29`, `rich>=15`;
  - extra `dev`: `pytest>=9`, `import-linter>=2.17`, `reportlab>=5.1`;
  - `[project.scripts] spdf = "spdf.cli:main"`;
  - `[tool.pytest.ini_options]` com `testpaths = ["tests"]`, o marker `benchmark` e `addopts = "-m 'not benchmark'"`.
- [X] T003 Adicionar ao `pyproject.toml` os contratos do import-linter (`[tool.importlinter]`, `root_package = "spdf"`), conforme [ARQUITETURA §4](../../docs/ARQUITETURA.md#4-regras-de-dependência):
  - um contrato `layers`: `spdf.cli` > `spdf.search` > `spdf.discovery | spdf.extraction | spdf.matching | spdf.export | spdf.report` > `spdf.shared`;
  - um contrato `independence` entre `spdf.discovery`, `spdf.extraction`, `spdf.matching`, `spdf.export` e `spdf.report`.
- [X] T004 Criar o ambiente e instalar o projeto em modo editável:
  - `python -m venv .venv`;
  - `.venv\Scripts\python -m pip install -e ".[dev]"`;
  - confirmar que `.venv\Scripts\python -m pytest` roda (0 testes) e que `.venv\Scripts\lint-imports` executa os 2 contratos.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contratos de dados, trava da entrada, fábrica de PDFs de teste e CLI raiz. Todas as histórias dependem disso.

**⚠️ CRITICAL**: Nenhuma história pode começar antes desta fase estar completa.

- [X] T005 [P] Implementar `src/spdf/shared/contracts.py` com todas as dataclasses `frozen=True, slots=True` e enums do [data-model.md](data-model.md):
  - `ExtractOptions`, com todos os campos e os enums `MatchMode` e `Verbosity`;
  - `PdfFile`, `PageText` (com o enum `TextSource`, só `LAYER`) e `Match` (só `page_number` e `snippet`);
  - `FileFailure` e o enum `FailureReason`, com uma propriedade `label` que devolve o texto em português da tabela de `FailureReason`;
  - `FileResult`;
  - `ExportResult`;
  - `RunReport`, com um método `exit_code()` que implementa a "Derivação do código de saída" (`data-model.md: RunReport`).

  O módulo não importa nada do projeto. Exportar tudo em `src/spdf/shared/__init__.py`.
- [X] T006 [P] Implementar `src/spdf/shared/paths.py` conforme [research R3 e R6](research.md#r6-trava-da-entrada-comparação-de-caminhos):
  - `clean_user_path(raw: str) -> str`: remove espaços nas pontas e aspas finais;
  - `resolve(path) -> Path`: `Path.resolve(strict=False)`;
  - `to_extended(path) -> str`: prefixo `\\?\` para caminho absoluto, `\\?\UNC\` para UNC, sem duplicar se o prefixo já existir;
  - `is_within(child, parent) -> bool`: usa `os.path.normcase` e `os.path.commonpath`; vale `True` quando `child == parent`.
- [X] T007 Implementar `src/spdf/shared/guard.py` com a classe `InputGuard(input_dir)` e a exceção `GuardViolation`. Depende de T006.
  - `validate_output_dir(output_dir)`: recusa saída igual à entrada ou dentro dela (`data-model.md: ExtractOptions.output_dir`);
  - `validate_log_file(log_file)`: aplica a mesma regra ao log (`data-model.md: ExtractOptions.log_file`);
  - `check_write_target(path)`: verificação final antes de **cada** gravação (FR-007).

  A mensagem de `GuardViolation` reproduz o texto do [contrato](contracts/cli-extract.md#validação-antes-de-começar-código-2-nada-é-criado). Exportar em `src/spdf/shared/__init__.py`.
- [X] T008 [P] Criar `tests/pdf_factory.py`, usando reportlab:
  - `make_text_pdf(path, pages)`: cada página é uma lista de linhas; aceita acentos;
  - `make_blank_pdf(path, n)`: páginas só com desenho, sem texto;
  - `make_encrypted_pdf(path, password)`;
  - `make_corrupt_pdf(path)`: um PDF válido truncado nos primeiros 5.000 bytes;
  - `make_tree(root, spec: dict) -> dict`: monta árvores de pastas e devolve as páginas esperadas por arquivo.

  Usar `to_extended` (T006) para suportar caminhos com mais de 260 caracteres.
- [X] T009 Criar `tests/conftest.py` e `tests/integration/conftest.py`. Depende de T008.
  - **Fixture `sample_tree`:** uma árvore `RH\ano\mês\tipo` com:
    - "MARIA JOSÉ DA SILVA" em páginas conhecidas;
    - um caso com "Maria" no fim de uma linha e "José" no início da seguinte;
    - dois `folha.pdf` com o mesmo nome em pastas diferentes;
    - um PDF sem texto, um com senha e um corrompido;
    - uma pasta `backup`;
    - um caminho com mais de 260 caracteres.

    Ela devolve também as páginas esperadas.
  - **Fixture `run_spdf(*args, cwd)`:** executa `[sys.executable, "-m", "spdf", *args]` via `subprocess` e devolve código de saída, stdout e stderr.
  - **Fixture autouse `input_integrity`** (em `tests/integration/conftest.py`): grava o SHA-256 e a listagem completa (arquivos e pastas) da entrada antes de cada teste de integração e, no fim, verifica que tudo está idêntico e que nada foi criado (SC-001).
- [X] T010 [P] Testes unitários de `shared` em `tests/unit/shared/test_paths.py` e `tests/unit/shared/test_guard.py`:
  - `D:\RH"` vira `D:\RH`;
  - `..` é resolvido;
  - diferenças de maiúsculas e minúsculas são equivalentes;
  - `D:\RH2` **não** está dentro de `D:\RH`;
  - `to_extended` não duplica o prefixo;
  - uma junção criada com `_winapi.CreateJunction` que aponta para dentro da entrada é recusada;
  - `check_write_target` recusa destinos dentro da entrada.
- [X] T011 [P] Criar `tests/architecture/test_import_contracts.py`: executa `lint-imports` via `subprocess` e falha se o código de saída for diferente de 0, mostrando a saída.
- [X] T012 Implementar a CLI raiz em `src/spdf/cli/app.py`:
  - app Typer com `no_args_is_help=True`;
  - callback com `-V/--version`, que imprime `spdf <__version__>` e sai com 0.

  Em `src/spdf/cli/__init__.py`, expor `main()`, que chama o app. Em `src/spdf/__main__.py`, chamar `main()`. Ver o [contrato § Comando raiz](contracts/cli-extract.md#comando-raiz).
- [X] T013 Criar `tests/integration/test_root_cli.py`, cobrindo o [contrato § Comando raiz](contracts/cli-extract.md#comando-raiz):
  - `--version` e `-V` imprimem a versão;
  - `--help`, `-h` e a chamada sem argumentos saem com 0 e listam os subcomandos;
  - um subcomando inexistente sai com 2.

**Checkpoint**: `pytest` e `lint-imports` verdes. As histórias podem começar.

---

## Phase 3: User Story 1 — Extrair as páginas de um funcionário de todo o arquivo (Priority: P1) 🎯 MVP

**Goal**: `spdf extract -t TERMO [-i] [-o]` varre a entrada recursivamente, encontra as páginas com o termo (modo tolerante) e grava um PDF novo por PDF de origem (`<nome original>-<termo>.pdf`) diretamente numa pasta de execução única, fora da entrada. Nomes repetidos recebem ` (2)`, ` (3)` em ordem determinística. Mostra progresso e resumo, baixa arquivos do OneDrive com aviso (ou pula com `--skip-cloud`) e nunca toca na entrada.

**Independent Test**: em `sample_tree`, rodar `spdf extract -t "maria jose" -i <RH> -o <saida>` e verificar:
- a pasta `spdf_maria-jose_<data-hora>` contém, sem subpastas, os arquivos `<nome>-maria-jose.pdf` (com ` (2)` para nomes repetidos) e exatamente as páginas esperadas;
- o resumo informa os PDFs com falha e as páginas sem texto;
- o código de saída é `3`, por causa dos PDFs com senha e corrompido;
- a entrada está idêntica.

### Tests for User Story 1 ⚠️

> Escrever primeiro e garantir que **falham** antes da implementação.

- [X] T014 [P] [US1] `tests/unit/discovery/test_scanner.py`:
  - recursão em qualquer profundidade;
  - `.PDF` em maiúsculas é incluído;
  - arquivos que não são PDF são ignorados;
  - links simbólicos e junções não são seguidos;
  - `data-model.md: PdfFile.relative_path` e `PdfFile.size` corretos;
  - caminhos com mais de 260 caracteres funcionam.
- [X] T015 [P] [US1] `tests/unit/discovery/test_cloud.py`: com atributos simulados, `0x00400000`, `0x00040000` e `0x00001000` resultam em só na nuvem e `0x20` não (`data-model.md: PdfFile.cloud_only`).
- [X] T016 [P] [US1] `tests/unit/extraction/test_pdf_text.py`:
  - números de página em base 1 e texto com acentos preservados (`data-model.md: PageText.page_number`, `PageText.text`);
  - página sem texto devolve `""`;
  - PDF com senha resulta em `FailureReason.PASSWORD`; PDF corrompido, em `CORRUPT`; `OSError` num `PdfFile` só na nuvem, em `CLOUD_DOWNLOAD` (`data-model.md: FileFailure.reason`);
  - depois da leitura, o arquivo de origem pode ser renomeado, o que prova que os handles foram fechados.
- [X] T017 [P] [US1] `tests/unit/matching/test_normalize.py` e `tests/unit/matching/test_normalized_matcher.py`:
  - acentos, maiúsculas e minúsculas, espaços duplos, `\r\n` e espaço não separável são equivalentes;
  - o mapa de índices devolve o trecho como aparece no original;
  - o trecho tem os espaços colapsados e no máximo 120 caracteres (`data-model.md: Match.snippet`);
  - um termo repetido na mesma página gera um único `Match`.
- [X] T018 [P] [US1] `tests/unit/export/test_naming.py` e `tests/unit/export/test_writer.py`:
  - a pasta da execução segue a sanitização do [research R10](research.md#r10-exportação-e-nomes), com data-hora em minutos (`data-model.md: ExtractOptions.started_at`);
  - o nome do arquivo é `<nome original>-<termo>.pdf`; com `MatchMode.REGEX`, o termo vira `regex`; nomes com mais de 200 caracteres encurtam só a parte do nome original (`data-model.md: ExportResult.output_path`);
  - a pasta só é criada na primeira gravação, e todos os arquivos ficam diretamente nela, sem subpastas;
  - pastas e arquivos que já existem recebem sufixo ` (2)`, ` (3)`;
  - dois `FileResult` cujos nomes colidem são numerados pela ordem de `PdfFile.relative_path`, qualquer que seja a ordem em que foram entregues;
  - as páginas copiadas ficam na ordem original (`data-model.md: ExportResult.pages`);
  - nada é sobrescrito;
  - um destino dentro da entrada é recusado pela trava.
- [X] T019 [US1] `tests/integration/test_extract_basic.py`: cenários 1 a 7 e 9 da US1 da [spec](spec.md#user-story-1---extrair-as-páginas-de-um-funcionário-de-todo-o-arquivo-priority-p1), usando `sample_tree` e `run_spdf`:
  - pasta única, sem subpastas, com arquivos `<nome>-<termo>.pdf` contendo só as páginas esperadas;
  - os dois `folha.pdf` de pastas diferentes geram `folha-<termo>.pdf` e `folha-<termo> (2).pdf`, com a mesma numeração em duas execuções seguidas;
  - o nome quebrado em linha é encontrado;
  - sem `--output`, a saída vai para o diretório atual (`cwd` do subprocesso);
  - saída dentro da entrada é recusada nas três grafias do [quickstart Q2](quickstart.md#q2--saída-dentro-da-entrada-é-recusada-us1-cenário-4), com código 2 e nada criado;
  - termo inexistente sai com código 1 (numa árvore sem falhas) e não cria pasta;
  - a árvore com falhas sai com código 3 e o resumo cita os arquivos;
  - `-t` repetido sai com código 2;
  - `--skip-cloud` é aceito.

  O cenário 8 (OneDrive real) fica coberto por T015 e pelo quickstart Q8.

### Implementation for User Story 1

- [X] T020 [P] [US1] Implementar `src/spdf/discovery/cloud.py`: as constantes de atributo e `is_cloud_only(attributes: int) -> bool`, conforme o [research R5](research.md#r5-arquivos-só-na-nuvem-onedrive).
- [X] T021 [US1] Implementar `src/spdf/discovery/scanner.py` com `discover(input_dir, *, recursive=True) -> Iterator[PdfFile]`, conforme o [research R7](research.md#r7-descoberta-dos-pdfs). Depende de T020.
  - `os.scandir` iterativo, com pilha explícita, sobre `to_extended(input_dir)`;
  - entradas com `is_symlink()` ou `is_junction()` são ignoradas;
  - extensão `.pdf` em qualquer caixa;
  - preenche `data-model.md: PdfFile.path`, `PdfFile.relative_path` e `PdfFile.size` (via `DirEntry.stat()`) e `PdfFile.cloud_only` (via `is_cloud_only(st_file_attributes)`).

  Expor `discover` em `src/spdf/discovery/__init__.py`.
- [X] T022 [P] [US1] Implementar `src/spdf/extraction/pdf_text.py`. Expor as duas funções em `src/spdf/extraction/__init__.py`.
  - `iter_page_texts(pdf_file) -> Iterator[PageText]`:
    - abre com `open(to_extended(path), "rb")` e `pypdfium2.PdfDocument(fh)`;
    - para cada página, obtém `get_textpage().get_text_bounded()`;
    - fecha textpage, página e documento num `finally`;
    - preenche `data-model.md: PageText.page_number`, `PageText.text` e `PageText.source` (`LAYER`).
  - `classify_failure(exc, pdf_file) -> FileFailure`: segue a tabela do [research R4](research.md#r4-classificação-de-falhas-por-arquivo) e preenche `data-model.md: FileFailure.relative_path`, `FileFailure.reason` e `FileFailure.detail`.
- [X] T023 [P] [US1] Implementar `src/spdf/matching/normalize.py` conforme o [research R8](research.md#r8-comparação-do-termo):
  - `normalize_with_map(text) -> tuple[str, list[int]]`: NFKD, remoção das marcas combinantes, `casefold`, colapso de `\s+`, e o mapa do índice normalizado para o original;
  - `normalize(term) -> str`.
- [X] T024 [US1] Implementar `src/spdf/matching/matchers.py`. Depende de T023. Expor `build_matcher` e `Matcher` em `src/spdf/matching/__init__.py`.
  - um protocolo `Matcher` com `match_page(page: PageText) -> Match | None`;
  - `NormalizedMatcher`, que produz `data-model.md: Match.page_number` e `Match.snippet`;
  - `build_matcher(mode, target)`, que nesta fase só aceita `MatchMode.NORMALIZED`.
- [X] T025 [US1] Implementar `src/spdf/search/worker.py`. Depende de T022 e T024.
  - `init_worker()`: ignora SIGINT;
  - `process_file(pdf_file, mode, target) -> FileResult`, uma função de nível de módulo:
    - preenche `data-model.md: FileResult.pages_total` e `FileResult.pages_without_text` (página com `PageText.text.strip() == ""`);
    - devolve no máximo um `Match` por página, em `FileResult.matches`;
    - captura qualquer exceção como `FileResult.failure` via `classify_failure`, com `matches=()`.
- [X] T026 [P] [US1] Implementar `src/spdf/export/naming.py` conforme o [research R10](research.md#r10-exportação-e-nomes):
  - `sanitize_term(target, mode)`: troca de caracteres inválidos, espaços por `-`, corte em 40 caracteres; `regex` para `MatchMode.REGEX` (`data-model.md: ExtractOptions.mode`);
  - `run_dir_name(term, started_at)`: `spdf_<termo>_<AAAA-MM-DD_HHMM>` (`data-model.md: ExtractOptions.started_at`);
  - `output_file_name(relative_path, term, page=None)`: `<nome original sem extensão>-<termo>[-p<NNN>].pdf`, encurtando a parte do nome original para no máximo 200 caracteres no total (`data-model.md: ExportResult.output_path`);
  - `unique_path(path)`: sufixos no padrão do Windows, ` (2)`, ` (3)`.
- [X] T027 [US1] Implementar `src/spdf/export/writer.py` com a classe `Exporter(options, guard)`. Depende de T007 e T026. Expor `Exporter` em `src/spdf/export/__init__.py`.
  - `export_all(file_results) -> list[ExportResult]`: ordena os resultados por `data-model.md: PdfFile.relative_path` e chama `export` para cada um, em ordem. É isso que torna a numeração ` (2)` determinística (`data-model.md: ExportResult`).
  - `export(file_result) -> list[ExportResult]`:
    - cria a pasta da execução sob `data-model.md: ExtractOptions.output_dir` só na primeira chamada com matches, com sufixo se ela existir;
    - grava diretamente na pasta da execução, com o nome de `output_file_name`;
    - chama `guard.check_write_target` antes de cada gravação;
    - abre a origem com `rb` e cria um `PdfDocument.new()`;
    - copia as páginas em ordem com `import_pages`;
    - grava com `open(destino, "xb")`, tentando o próximo sufixo em `FileExistsError`;
    - fecha os documentos;
    - devolve `data-model.md: ExportResult.source`, `ExportResult.pages` e `ExportResult.output_path`.
  - `run_dir`: propriedade com a pasta criada, ou `None`.
- [X] T028 [P] [US1] Implementar `src/spdf/report/console.py`. Expor ambos em `src/spdf/report/__init__.py`.
  - `ConsoleUI(verbosity)`, usando Rich:
    - `cloud_warning(count, bytes, skip)`, com os dois textos do [contrato § Saídas no console](contracts/cli-extract.md#saídas-no-console);
    - `start(total)`, `advance(file_result)` e `finish()` para a barra de progresso;
    - `summary(run_report)`, com as linhas do resumo do contrato: até 10 falhas, a linha de interrompido e o caminho do resultado.
  - `RunAccumulator`: agrega os `FileResult` e `ExportResult` e produz um `RunReport` com todos os campos de `data-model.md: RunReport`, com matches ordenados por caminho relativo e página.
- [X] T029 [US1] Implementar `src/spdf/search/extract_pipeline.py` e expor `run_extract(options) -> RunReport` em `src/spdf/search/__init__.py`, conforme [ARQUITETURA §7](../../docs/ARQUITETURA.md#7-fluxo-de-execução-e-paralelismo) e o [research R9](research.md#r9-paralelismo-e-interrupção). Depende de T021, T025, T027 e T028.
  - criar `InputGuard`, `ConsoleUI(options.verbosity)`, `RunAccumulator` e `Exporter`;
  - montar a lista com `discover`;
  - calcular `data-model.md: RunReport.cloud_files` e `RunReport.cloud_bytes` e chamar `ui.cloud_warning`;
  - com `data-model.md: ExtractOptions.skip_cloud`, converter os arquivos só na nuvem em `FailureReason.CLOUD_SKIPPED`;
  - criar o `ProcessPoolExecutor(max_workers=options.workers, initializer=init_worker)` (`data-model.md: ExtractOptions.workers`), com no máximo `2 × workers` tarefas em voo;
  - no processo principal, para cada resultado que chega: `accumulator.add` e `ui.advance`, guardando o `FileResult`;
  - em `KeyboardInterrupt`: `shutdown(cancel_futures=True)`, os pendentes viram `FailureReason.INTERRUPTED` e `RunReport.interrupted=True`;
  - no `finally`: `exporter.export_all(resultados coletados)`, que exporta inclusive após interrupção; os `ExportResult` vão para o acumulador e então é chamado `ui.summary`;
  - devolver o `RunReport`.
- [X] T030 [US1] Implementar o subcomando `extract` em `src/spdf/cli/app.py`. Depende de T029.
  - **Opções:**
    - `-t/--target`, declarado como lista e validado para exatamente 1 item não vazio (`data-model.md: ExtractOptions.target`, [research R12](research.md#r12-interface-de-linha-de-comando));
    - `-i/--input` (`data-model.md: ExtractOptions.input_dir`);
    - `-o/--output` (`ExtractOptions.output_dir`);
    - `--skip-cloud` (`ExtractOptions.skip_cloud`);
    - `-w/--workers` (`ExtractOptions.workers`).
  - **Validação:**
    - limpar os caminhos com `clean_user_path`;
    - verificar que a entrada existe e é pasta;
    - chamar `InputGuard.validate_output_dir`.

    Cada erro vai para stderr, começa com `✖`, usa o texto do [contrato](contracts/cli-extract.md#validação-antes-de-começar-código-2-nada-é-criado) e sai com `typer.Exit(2)`.
  - **Execução:**
    - montar `ExtractOptions`, com `ExtractOptions.mode=NORMALIZED` e `ExtractOptions.started_at` igual a agora;
    - chamar `search.run_extract`;
    - sair com `RunReport.exit_code()`.

  O `cli` importa apenas `spdf.search` e `spdf.shared`.

**Checkpoint**: T014 a T019 verdes, `lint-imports` verde. **MVP utilizável**: o processo manual de abrir PDF por PDF já pode ser substituído.

---

## Phase 4: User Story 2 — Conferir antes e rastrear depois (Priority: P2)

**Goal**: `--dry-run` lista as ocorrências sem criar nada. O `relatorio.csv` registra cada página encontrada e cada arquivo não verificado. `--no-report`, `--quiet`, `--verbose` e `--log` controlam a saída.

**Independent Test**: em `sample_tree`, verificar que:
- `--dry-run` não cria nada e devolve o mesmo código da execução real;
- na execução real, o `relatorio.csv` abre no Excel com as colunas e os acentos corretos e contém as linhas `ok` e as `não verificado: …` esperadas.

### Tests for User Story 2 ⚠️

- [X] T031 [P] [US2] `tests/unit/report/test_csv_report.py`, cobrindo o [contrato do relatório](contracts/relatorio-csv.md):
  - formato: BOM UTF-8, separador `;`, fim de linha `\r\n`, cabeçalho;
  - ordem: linhas `ok` por arquivo e página, depois as de não verificado;
  - nas linhas de não verificado, as colunas de página, trecho e arquivo gerado ficam vazias;
  - um trecho com `;` ou aspas fica entre aspas;
  - `arquivo_gerado` é relativo à pasta da execução;
  - pendentes de uma execução interrompida aparecem como `INTERRUPTED`.
- [X] T032 [P] [US2] `tests/integration/test_extract_dryrun_report.py`: cenários 1 a 4 da US2 da [spec](spec.md#user-story-2---conferir-antes-e-rastrear-depois-priority-p2):
  - `--dry-run` não cria nenhum arquivo nem pasta e devolve o mesmo código que a execução real;
  - o relatório tem uma linha por página;
  - as falhas aparecem com o motivo;
  - `--no-report` não gera o CSV;
  - `--quiet` mostra só o resumo;
  - `--verbose` mostra uma linha por arquivo;
  - `--log` grava o arquivo fora da entrada;
  - `--log` dentro da entrada sai com código 2;
  - `--quiet` junto com `--verbose` sai com código 2.

### Implementation for User Story 2

- [X] T033 [P] [US2] Implementar `src/spdf/report/csv_report.py` com `write_csv(run_report, run_dir) -> Path`, conforme o [contrato do relatório](contracts/relatorio-csv.md) e o [research R11](research.md#r11-relatório-csv). Usar o módulo `csv` com `delimiter=";"`, `encoding="utf-8-sig"`, `newline=""` e gravação exclusiva `xb`. Expor em `src/spdf/report/__init__.py`.
- [X] T034 [US2] Estender `src/spdf/report/console.py` conforme `data-model.md: ExtractOptions.verbosity`:
  - `dry_run_table(run_report)`: uma tabela de arquivo de origem e páginas;
  - modo `QUIET`: sem barra de progresso;
  - modo `VERBOSE`: uma linha por arquivo processado ou que falhou.
- [X] T035 [US2] Estender `src/spdf/search/extract_pipeline.py`:
  - com `data-model.md: ExtractOptions.dry_run`, não instanciar o `Exporter` e chamar `ui.dry_run_table`, mantendo a mesma derivação do código de saída;
  - com `ExtractOptions.write_report` e uma pasta da execução criada, chamar `write_csv` no `finally`, inclusive após interrupção;
  - com `ExtractOptions.log_file`, configurar um `logging.FileHandler` e registrar um evento por arquivo processado e por falha.
- [X] T036 [US2] Estender o `extract` em `src/spdf/cli/app.py` com as opções `--dry-run` (`data-model.md: ExtractOptions.dry_run`), `--no-report` (`ExtractOptions.write_report`), `-q/--quiet` e `-v/--verbose` (`ExtractOptions.verbosity`; os dois juntos saem com código 2) e `--log` (`ExtractOptions.log_file`, validado com `InputGuard.validate_log_file` antes de começar).

**Checkpoint**: US1 e US2 verdes de forma independente.

---

## Phase 5: User Story 3 — Refinar a busca e o formato do resultado (Priority: P3)

**Goal**: `--no-recursive`, `--include`/`--exclude`, `--exact`, `--regex` e `--per-page`.

**Independent Test**: em `sample_tree`, cada opção produz o resultado descrito nos cenários 1 a 5 da US3, comparado com a execução padrão.

### Tests for User Story 3 ⚠️

- [X] T037 [P] [US3] `tests/unit/matching/test_exact_regex_matchers.py`:
  - `EXACT`: comparação literal; "Maria Jose" **não** encontra "MARIA JOSÉ", e um termo quebrado por linha não casa;
  - `REGEX`: busca sobre o texto original; o trecho é o `group(0)`; o padrão de CPF encontra as páginas com CPF;
  - regex inválida gera erro ao construir o matcher.
- [X] T038 [P] [US3] `tests/unit/discovery/test_filters.py`:
  - `--no-recursive` olha só o primeiro nível;
  - `--include` e `--exclude` são aplicados sobre o caminho relativo, podem ser repetidos e combinados, e ignoram maiúsculas e minúsculas;
  - `*2025*` casa com `2025\03-Marco\x.pdf`.
- [X] T039 [P] [US3] `tests/unit/export/test_naming_per_page.py`:
  - `--per-page` gera `<nome>-<termo>-p<NNN>.pdf`, um `ExportResult` por página;
  - dois arquivos de origem com o mesmo nome, ambos com `--per-page`, geram ` (2)` por página, em ordem determinística;
  - com `--regex`, os nomes usam `regex`.
- [X] T040 [US3] `tests/integration/test_extract_refinements.py`: cenários 1 a 5 da US3 da [spec](spec.md#user-story-3---refinar-a-busca-e-o-formato-do-resultado-priority-p3), mais as validações `--exact` com `--regex` (código 2), regex inválida (código 2), `-n` combinado com `--include` e `--flat` rejeitado como opção desconhecida (código 2).

### Implementation for User Story 3

- [X] T041 [P] [US3] Estender `src/spdf/matching/matchers.py`:
  - `ExactMatcher` e `RegexMatcher`, que produzem `data-model.md: Match.page_number` e `Match.snippet`;
  - `build_matcher` passa a escolher pelo `data-model.md: ExtractOptions.mode`;
  - o `RegexMatcher` compila o padrão no construtor e lança `ValueError` com a mensagem do `re`.
- [X] T042 [P] [US3] Estender `src/spdf/discovery/scanner.py`:
  - `recursive=False` olha só o primeiro nível (`data-model.md: ExtractOptions.recursive`);
  - filtros `include` e `exclude` com `fnmatch.fnmatch` sobre `PdfFile.relative_path` (`ExtractOptions.include`, `ExtractOptions.exclude`), conforme o [research R7](research.md#r7-descoberta-dos-pdfs).
- [X] T043 [P] [US3] Estender `src/spdf/export/writer.py`: com `data-model.md: ExtractOptions.per_page`, gerar um PDF e um `ExportResult` por página, com o nome de `output_file_name(..., page=N)`, mantendo a ordem determinística do `export_all` ([research R10](research.md#r10-exportação-e-nomes)).
- [X] T044 [US3] Estender o `extract` em `src/spdf/cli/app.py` com as opções:
  - `-n/--no-recursive` (`data-model.md: ExtractOptions.recursive`);
  - `--include` e `--exclude`, repetíveis (`ExtractOptions.include`, `ExtractOptions.exclude`);
  - `--exact` e `--regex` (`ExtractOptions.mode`): os dois juntos saem com código 2, e a regex é compilada antes de começar (inválida sai com código 2);
  - `--per-page` (`ExtractOptions.per_page`).

  Repassar `recursive`, `include` e `exclude` ao `discover` no `src/spdf/search/extract_pipeline.py`.

**Checkpoint**: todas as histórias funcionando de forma independente.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Desempenho, massa manual, documentação e validação final

- [X] T045 [P] Criar `tests/benchmark/test_throughput.py` com o marker `benchmark`: gera um PDF de 1.000 páginas com `tests/pdf_factory.py`, mede páginas/s em `process_file` com 1 processo e em `run_extract` com todos os núcleos, e imprime os resultados. Referência: [research R2](research.md#r2-biblioteca-de-pdf-api-e-desempenho-do-pypdfium2), cerca de 1.500 páginas/s por processo.
- [X] T046 [P] Criar `scripts/make_sample.py <destino>`, que gera a massa manual do [quickstart](quickstart.md#massa-de-teste-manual) reutilizando `tests/pdf_factory.py` e imprime as páginas esperadas por arquivo.
- [X] T047 [P] Atualizar a documentação:
  - `docs/CLI.md`: conferir com [contracts/cli-extract.md](contracts/cli-extract.md) e corrigir divergências nas mensagens, opções e códigos;
  - `docs/ROADMAP.md`: a 001 passa a "✅ Implementada";
  - `CHANGELOG.md`: nova seção `[0.1.0] - <data>`, com a lista do que foi adicionado.
- [X] T048 Rodar a suíte completa (`.venv\Scripts\python -m pytest` e `.venv\Scripts\lint-imports`) e corrigir as falhas até tudo ficar verde. Rodar também `pytest -m benchmark -s` e registrar o resultado.
- [X] T049 Executar os cenários Q1 a Q7, Q9 e Q10 do [quickstart.md](quickstart.md) sobre a massa do `scripts/make_sample.py`. Registrar o resultado de cada cenário (ok/falha e observações) em `specs/001-extract-pages/checklists/validation.md`. O Q8 (OneDrive real) fica marcado como **pendente de validação manual pelo usuário**.
- [X] T050 Revisão final do Princípio I, registrada em `specs/001-extract-pages/checklists/validation.md`: procurar em `src/` todas as chamadas que gravam no disco (`open(` em modo `w`, `x` ou `a`, `mkdir`, `save(`, `write_`, `FileHandler`) e confirmar que todas passam pelo `InputGuard` ou têm destino já validado.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Fase 1):** sem dependências. T001 → T002 → T003 → T004.
- **Foundational (Fase 2):** depende da Fase 1 e **bloqueia** todas as histórias.
- **US1 (Fase 3):** depende da Fase 2. É o MVP.
- **US2 (Fase 4):** depende da Fase 2 e estende arquivos da US1 (`console.py`, `extract_pipeline.py`, `app.py`). Na prática, faça depois da US1.
- **US3 (Fase 5):** depende da Fase 2 e estende arquivos da US1 (`matchers.py`, `scanner.py`, `naming.py`, `writer.py`, `app.py`). Pode ser feita antes ou depois da US2, mas sempre depois da US1.
- **Polish (Fase 6):** depende das histórias desejadas.

### User Story Dependencies

```
Setup ──► Foundational ──► US1 (MVP) ──┬──► US2 ──┐
                                       └──► US3 ──┴──► Polish
```

As histórias são **testáveis** de forma independente: cada uma tem seus próprios testes de integração e não depende do comportamento das outras. Mas a US2 e a US3 **editam arquivos criados na US1**, por isso a ordem recomendada é P1 → P2 → P3.

### Within Each User Story

- Os testes vêm primeiro e devem falhar.
- A ordem é `shared` → filtros (`discovery`, `extraction`, `matching`, `export`, `report`) → `search` → `cli`, que é a ordem do pipeline e das camadas do import-linter.
- O `lint-imports` deve continuar verde ao fim de cada tarefa.

### Parallel Opportunities

| Fase | Grupo paralelo |
|---|---|
| 2 | T005, T006 e T008. Depois: T010 e T011 |
| US1 (testes) | T014, T015, T016, T017 e T018 |
| US1 (filtros) | T020, T022, T023, T026 e T028 (módulos diferentes). Depois: T021, T024 e T027. Por fim: T025 → T029 → T030 |
| US2 | T031, T032 e T033 |
| US3 | T037, T038 e T039; T041, T042 e T043 |
| Polish | T045, T046 e T047 |

---

## Parallel Example: User Story 1

```text
# Testes da US1, todos juntos:
Task: "T014 tests/unit/discovery/test_scanner.py"
Task: "T015 tests/unit/discovery/test_cloud.py"
Task: "T016 tests/unit/extraction/test_pdf_text.py"
Task: "T017 tests/unit/matching/test_normalize.py + test_normalized_matcher.py"
Task: "T018 tests/unit/export/test_naming.py + test_writer.py"

# Filtros independentes da US1, todos juntos (cada um no seu módulo):
Task: "T020 src/spdf/discovery/cloud.py"
Task: "T022 src/spdf/extraction/pdf_text.py"
Task: "T023 src/spdf/matching/normalize.py"
Task: "T026 src/spdf/export/naming.py"
Task: "T028 src/spdf/report/console.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Fase 1 (Setup).
2. Fase 2 (Foundational): contratos, trava, fábrica de PDFs, testes de integridade e de arquitetura.
3. Fase 3 (US1).
4. **Parar e validar:** os testes verdes e o cenário Q1 do quickstart. A partir daqui já dá para usar no trabalho.

### Incremental Delivery

1. Setup e Foundational: a base está pronta.
2. US1: testar e usar (MVP).
3. US2: conferência (`--dry-run`) e rastreabilidade (`relatorio.csv`).
4. US3: refinamentos.
5. Polish: benchmark, documentação e validação.

Ao final, a versão `0.1.0` está pronta. A tag `v0.1.0` é criada **só a pedido do usuário**.

### Commits

Um commit por tarefa ou grupo lógico, no padrão do [CONTRIBUTING.md](../../CONTRIBUTING.md): Conventional Commits em inglês, com o módulo como escopo. Exemplos: `feat(matching): normalize accents and line breaks`, `test(integration): assert input integrity after extract`.

---

## Notes

- [P] significa arquivos diferentes, sem dependências pendentes.
- O rótulo [Story] liga cada tarefa à história da spec, para rastreabilidade.
- Em todo teste de integração, a fixture `input_integrity` (T009) é **obrigatória**: é a fitness function do Princípio I.
- Evitar: um filtro importar outro filtro; gravar fora do `export` ou do `report`; `except Exception` que engula uma falha sem gerar `FileFailure`.
