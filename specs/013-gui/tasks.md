---

description: "Task list for feature 013 — window app (SearchPDF, spdf gui)"
---

# Tasks: Interface de janela (`spdf gui`)

**Input**: Design documents from `specs/013-gui/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/bridge.md](contracts/bridge.md), [contracts/ui.md](contracts/ui.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md), [ADR 0019](../../docs/adr/0019-janela-pywebview.md)

**Tests**: **incluídos** (constituição, Princípio VI; SC-003, SC-007, SC-008). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- **CLI idêntica:** o teste de ouro da 012 (`tests/golden`) passa **sem regravar** a referência ao fim de cada tarefa que toca `src/spdf/cli` ou `src/spdf/search` (SC-007).
- **Ponte sem janela:** a `GuiApi` não importa o pywebview. Os testes a chamam direto, com `tests/pdf_factory.py`, o motor falso (`tests/fake_ocr.py`) e `SPDF_GUI_DIR` / `SPDF_CONFIG_DIR` / `SPDF_CACHE_DIR` em pastas temporárias ([R17](research.md#r17-testes)).
- **Integridade:** todo teste com PDFs de origem usa as fixtures de integridade (`sample_tree`, `clean_tree`, `ocr_tree`), que conferem o hash da entrada no fim (Princípio I).
- **Tela de verdade:** `tests/ui/` (marcador `ui`, fora da suíte padrão), Playwright com o Edge instalado e a `GuiApi` real ligada por `page.expose_binding`.

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: SearchRequest.term` apontam para a definição canônica; os formatos da ponte estão em [contracts/bridge.md](contracts/bridge.md).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**:
  - **US1:** procurar e extrair as páginas de uma pessoa;
  - **US2:** acompanhar, parar e responder às perguntas;
  - **US3:** listar sem extrair, revisar e extrair as marcadas;
  - **US4:** ver a página encontrada;
  - **US5:** preparar pastas e cuidar das páginas escaneadas;
  - **US6:** ajustar as preferências.

---

## Phase 1: Setup (governança, dependências e esqueleto)

**Purpose**: a emenda, a ADR, as dependências travadas e o pacote `spdf.gui` vazio, com as regras de arquitetura valendo desde o início.

- [X] T001 Emenda da constituição 2.4.0 em `.specify/memory/constitution.md` (Interface: console e, opcionalmente, a janela; dados da janela no perfil local, no Princípio II). Feita em `e05c1ee`.
- [X] T002 ADR 0019 em `docs/adr/0019-janela-pywebview.md` e a linha no `docs/adr/README.md`, com a conferência das dependências novas (ADR 0017). Feita em `4bff843`.
- [X] T003 Dependências em `pyproject.toml` e `uv.lock` ([R13](research.md#r13-spdf-gui-e-o-programa-da-janela), [R17](research.md#r17-testes)):
  - **Extra `gui`:** `pywebview>=6.2.1,<7` e `pillow>=13,<14`.
  - **Programa:** `[project.gui-scripts] spdf-gui = "spdf.gui:main"`.
  - **Grupo `ui`:** `playwright>=1.65.2,<2` (traz o `greenlet` 3.5.6; os dois conferidos na ADR 0019). Entra no `default-groups = "all"` como os outros grupos (um ambiente só); nenhum navegador é baixado (`playwright install` não é usado: os testes usam o Edge instalado).
  - **Marcador `ui`** em `[tool.pytest.ini_options]` e `-m 'not benchmark and not packaging and not ui'` no `addopts`.
  - **Quarentena:** as versões da ADR 0019 (pywebview 6.2.1 e dependências, Pillow 13.0.0, Playwright 1.65.2, greenlet 3.5.6) já resolvem com o `exclude-newer` de hoje (conferido em 2026-12-14); o `exclude-newer` não muda. Uma versão diferente da ADR no `uv.lock` volta para a conferência antes do commit (ADR 0017).
  - `uv lock` e `uv sync --locked --all-extras`. O teste de arquitetura das faixas (`tests/architecture/test_core_dependencies.py`) continua verde.
- [X] T004 [P] Licenças das dependências novas:
  - **SDK do WebView2:** `LICENSE.txt` e `NOTICE.txt` do pacote NuGet `Microsoft.Web.WebView2` 1.0.3856.49 (DLLs idênticas às do pywebview, conferidas por SHA-256) em `packaging/third_party/webview2-sdk/`. `scripts/licenses.py` ganhou os componentes embutidos (`[embedded]`), que entram na lista e na pasta `licencas` quando o pacote que os traz vai com o spdf.
  - **`packaging/license-overrides.toml`:** a entrada `[embedded."Microsoft.Web.WebView2"]` com a origem, e `[packages.clr-loader]` (MIT, sem licença nos metadados).
  - **Conferência:** `uv run python scripts/licenses.py` passa e lista pywebview, pythonnet, clr-loader, cffi, pycparser, proxy-tools, bottle, typing-extensions e Pillow; `--tools` passa com o Playwright e o greenlet. `uv run python scripts/audit_deps.py` sem vulnerabilidade nova.
- [X] T005 Esqueleto do pacote `src/spdf/gui/` ([plan.md, Project Structure](plan.md#source-code-repository-root)):
  - `__init__.py` com `main()` provisório (só `multiprocessing.freeze_support()` e `return 0`) e `__main__.py` (`python -m spdf.gui`);
  - módulos vazios, com docstring do papel de cada um: `app.py`, `api.py`, `runs.py`, `form.py`, `pages.py`, `store.py`, `records.py`, `winsys.py`.
- [X] T006 [P] Tela de partida em `src/spdf/gui/web/`, copiada do protótipo aprovado ([contracts/ui.md §1](contracts/ui.md#1-do-protótipo-para-a-janela)):
  - `css/tokens.css`, `base.css`, `componentes.css`, `telas.css` e `js/icones.js`, `telas.js`, `acoes.js`, `app.js` como estão em `specs/013-gui/design/prototipo/`;
  - **saem:** `css/prototipo.css`, `js/painel.js`, `js/simulacao.js`, `js/dados.js` e a moldura do `index.html`;
  - **entram, vazios por enquanto:** `js/ponte.js` e `js/textos.js`;
  - `index.html` novo, só com a raiz do app, os scripts clássicos (sem módulos ES) e `<title>SearchPDF</title>`.
- [X] T007 [P] Contratos do import-linter em `pyproject.toml` e conferência em `tests/architecture/test_import_contracts.py` ([R18](research.md#r18-regras-de-arquitetura)):
  - **Camadas:** `spdf.cli | spdf.gui` no topo, depois `spdf.search`, os filtros e o `shared`;
  - **Independência:** `spdf.cli` e `spdf.gui` não se importam;
  - **`forbidden`:** nenhum módulo fora do `spdf.gui` importa `webview`, `PIL` ou `clr`; o `spdf.gui` não importa `spdf.report.console`, `spdf.report.fill_console`, `spdf.report.console_listener` nem `rich`;
  - `uv run lint-imports` mostra os contratos novos como `KEPT`.
- [X] T008 [P] Teste "nada de fora" em `tests/architecture/test_gui_web_offline.py` (FR-031, [R3](research.md#r3-carregar-a-tela-sem-rede)): nenhum arquivo de `src/spdf/gui/web/` cita `http://`, `https://` ou `//` em `src`, `href`, `url()`, `@import` ou `import`; nenhum `<script type="module">`.

**Checkpoint**: dependências travadas, licenças conferidas, `spdf.gui` existe e as regras de arquitetura valem. A CLI não mudou.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: o que todas as histórias usam: a montagem das opções no `search` (mesmo resultado que a CLI), a chave `run.workers`, os dados e registros da janela, a sessão de execução, a ponte básica, a janela aberta pelo `spdf gui` e o modo de verificação.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase. O teste de ouro continua verde, sem regravar.

### A montagem das opções vai para o `search` ([R6](research.md#r6-as-mesmas-opções-que-a-cli))

- [X] T009 [P] Testes em `tests/unit/search/test_requests.py`:
  - **Mesmas opções que a CLI:** para cada combinação dos casos do teste de ouro que passa por `_prepare` (extract, find, `--from-csv`), o `prepare_extract` / `prepare_find` de um `SearchRequest` equivalente devolve o mesmo `ExtractOptions` / `FindOptions` que o `_prepare` de hoje, campo a campo (fora a hora);
  - **Erros:** cada problema vira `SearchUsageError` com `data-model.md: SearchUsageError.field`, `SearchUsageError.code` e `SearchUsageError.message` (o texto exato de hoje da CLI): termo vazio (`term_empty`), pasta dos PDFs que não existe ou não é pasta, destino dentro da origem (`output_inside_input`), um arquivo no caminho do destino (`output_blocked`), regex inválida (`regex_invalid`), limiar fora de 0 a 100 (`threshold_range`), `--exact` com `--regex`, log dentro da entrada;
  - **Avisos da configuração** voltam no resultado (a CLI continua escrevendo-os na saída de erro).
- [X] T010 Implementar `src/spdf/search/requests.py` e exportar em `src/spdf/search/__init__.py`. Faz passar T009.
  - **`SearchRequest`**, com as regras de `data-model.md: SearchRequest.term`, `SearchRequest.mode`, `SearchRequest.input_dir`, `SearchRequest.output_dir`, `SearchRequest.recursive`, `SearchRequest.include`, `SearchRequest.exclude`, `SearchRequest.skip_cloud`, `SearchRequest.per_page`, `SearchRequest.write_report`, `SearchRequest.dry_run`, `SearchRequest.ocr`, `SearchRequest.ocr_engine`, `SearchRequest.ocr_dpi`, `SearchRequest.ocr_rotate`, `SearchRequest.ocr_min_chars`, `SearchRequest.ocr_force`, `SearchRequest.no_cache`, `SearchRequest.fuzzy`, `SearchRequest.fuzzy_threshold`, `SearchRequest.workers`, `SearchRequest.log_file`, `SearchRequest.quiet`, `SearchRequest.verbose` e `SearchRequest.from_list`;
  - **`prepare_extract` / `prepare_find`:** a lógica de hoje de `cli/app.py::_prepare` e de `cli/common.py` (`validated_input`, `validated_log`, `validated_workers`), na mesma ordem de conferência, sem `typer` nem `rich`. As funções de `cli/common.py` que só a CLI usa ficam lá, chamando as do `search`;
  - **`SearchUsageError(field, code, message)`** ([data-model.md](data-model.md#searchrequest-spdfsearchrequests-novo)).
- [X] T011 `src/spdf/cli/app.py::_prepare` passa a montar um `SearchRequest` e chamar `prepare_extract` / `prepare_find`; um `SearchUsageError` vira o `usage_error(message)` de hoje. **`uv run pytest tests/golden`** verde sem regravar; suíte inteira verde.

### Chave `run.workers` ([R10](research.md#r10-chave-runworkers))

- [X] T012 [P] Testes em `tests/unit/config/test_workers_key.py` e `tests/integration/test_config_cli.py`:
  - `spdf config set run.workers 2` / `get` / `reset`; `auto` é o padrão; `0`, `-1` e `dois` recusados com `✖ Valor inválido para run.workers: use auto ou um número inteiro a partir de 1.` e código 2 ([contracts/cli.md §3](contracts/cli.md#3-chave-runworkers));
  - **Valor efetivo:** `-w` digitado > `run.workers` > um por núcleo, em `prepare_extract`, `prepare_find`, `extract --from-csv` e no preparo do `ocr fill`;
  - `spdf config` mostra a linha nova com a origem.
- [X] T013 Implementar `data-model.md: run.workers.kind` (`ValueKind.WORKERS`: `auto` ou inteiro ≥ 1) em `src/spdf/config/values.py` e a chave (`data-model.md: run.workers.name`, `run.workers.default`, `run.workers.description`, `run.workers.cli_option`) em `src/spdf/config/keys.py`; a resolução em `src/spdf/search/requests.py` e em `src/spdf/search/fill_pipeline.py` (quando o `-w` não vem). Faz passar T012; ouro verde (com a chave em `auto`, a saída não muda).

### Dados e registros da janela ([R11](research.md#r11-os-dados-da-janela), [R12](research.md#r12-registros-técnicos-fr-028-fr-032-a-fr-034))

- [X] T014 [P] Testes em `tests/unit/gui/test_store.py`:
  - pasta em `%LOCALAPPDATA%\spdf\janela\`, ou `SPDF_GUI_DIR`;
  - `janela.json`: padrões de `data-model.md: WindowPrefs.tema`, `WindowPrefs.lembrar_termos`, `WindowPrefs.log_completo`, `WindowPrefs.apagar_webview`, com `data-model.md: WindowPrefs.versao` = 1;
  - `historico.json`: `data-model.md: History.pastas_pdf` e `History.pastas_destino` com até 10, mais recente primeiro, sem repetir (comparação sem maiúsculas, como `same_path`); `data-model.md: History.termos` com até 10 e só com `lembrar_termos`;
  - pasta que não existe mais volta com `available: false`;
  - arquivo ilegível ou de outra versão é ignorado e trocado ao gravar, sem exceção (FR-027);
  - gravação atômica (temporário na mesma pasta + troca);
  - **duas janelas:** dois `WindowStore` na mesma pasta gravando em seguida não corrompem os arquivos (vale a última gravação, sem exceção);
  - nada vai para o `config.toml`.
- [X] T015 Implementar `src/spdf/gui/store.py` (`WindowStore`: ler, gravar e apagar `janela.json` e `historico.json`, com `data-model.md: History.versao` = 1). Faz passar T014.
- [X] T016 [P] Testes em `tests/unit/gui/test_records.py`:
  - nome de `data-model.md: ErrorRecord.Nome` (`erro-AAAAMMDD-HHMMSS.txt`) e `LogRecord.Nome`, com versão, edição, Windows, operação e traceback;
  - **mesmo erro em seguida:** o último arquivo ganha "Aconteceu de novo em …" e a contagem, sem arquivo novo;
  - **limites:** 100 erros seguidos deixam no máximo 10 arquivos (SC-015); os de mais de 30 dias saem ao abrir;
  - espaço ocupado e "Apagar registros" (marca `apagar_webview`);
  - **falha ao gravar** (pasta sem permissão): devolve `None` para o link, sem exceção (FR-034);
  - **duas janelas:** dois `Records` na mesma pasta gravando e limpando ao mesmo tempo não levantam exceção (arquivo já apagado pela outra é ignorado).
- [X] T017 Implementar `src/spdf/gui/records.py` (`Records`: `error(operation, exc) -> Path | None`, `new_log() -> Path`, `prune()`, `usage()`, `clear()`), com `data-model.md: ErrorRecord.Limite` e `LogRecord.Limite` (10 arquivos, 30 dias). Faz passar T016.
- [X] T018 [P] Testes em `tests/unit/gui/test_winsys.py`, com o `winreg` e as chamadas do Windows trocados por dublês:
  - **WebView2 Runtime:** presente pela chave `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` em HKLM ou HKCU, com `pv` válido; ausente com a chave vazia ou `0.0.0.0` ([R2](research.md#r2-webview2-runtime));
  - **Documentos** pelo `SHGetKnownFolderPath(FOLDERID_Documents)`, com o destino da primeira vez `Documentos\SearchPDF` (não criado);
  - **tema** pelo `AppsUseLightTheme`; **tamanho de texto** pelo `TextScaleFactor` (100 a 225%, padrão 100).
- [X] T019 Implementar `src/spdf/gui/winsys.py` (`webview2_version()`, `documents_dir()`, `system_dark()`, `text_scale()`, `message_box(title, text)` com `MessageBoxW`, sem pywebview). Faz passar T018.

### Sessão de execução e ponte básica ([R4](research.md#r4-ponte-entre-a-tela-e-o-python), [R5](research.md#r5-a-execução-na-janela))

- [X] T020 [P] Testes em `tests/unit/gui/test_runs.py`, com um pipeline falso que emite avisos da 012 e pergunta:
  - `GuiListener.notify` enfileira com número de sequência; `next_events(run_id, after)` devolve na hora o que há ou espera até 0,25 s;
  - **lote enxuto:** de vários `page_progress` do mesmo PDF num lote, só vai o último; os outros avisos vão todos, na ordem; o JSON é o `event_to_json` da 012 com `seq`;
  - cada lote leva `data-model.md: RunSession.state` e `last`; `run_id` velho recebe lote vazio com o atual;
  - **uma execução por vez:** `start` com uma viva → `busy` (FR-015);
  - **estados** do diagrama de `data-model.md: RunState`, incluindo `refused` (erro conhecido antes do `run_started`, com o código) e `failed` (exceção inesperada, com `details_file` de `Records`);
  - **mensagens só da janela** de `data-model.md: GuiMessage` (`question`, `refused`, `failed`, `done`).
- [X] T021 Implementar `src/spdf/gui/runs.py` (`RunSession`, `GuiListener`, a fila com `threading.Condition`) com `data-model.md: RunSession.run_id`, `RunSession.kind`, `RunSession.state`, `RunSession.control`, `RunSession.messages` e `RunSession.result`. O `done` leva `output_dir` e `report_file`. Faz passar T020. (As perguntas e a parada são completadas na US2.)
- [X] T022 [P] Testes em `tests/unit/gui/test_form.py`: o formulário da tela vira o `SearchRequest` certo ([data-model.md: SearchForm](data-model.md#searchform-spdfguiform-novo)):
  - "Como comparar" → `mode`; "Incluir páginas escaneadas (OCR)" → `ocr=True/False`; "Busca aproximada" e o limiar → `fuzzy`, `fuzzy_threshold`;
  - opções de "Mais opções" iguais às preferências vão como `None`;
  - `workers=None` sempre; `log_file` vem da preferência "log completo" (um arquivo novo de `Records`), nunca do formulário.
- [X] T023 Implementar `src/spdf/gui/form.py` (`form_to_request(form, prefs, records)`). Faz passar T022.
- [X] T024 [P] Testes em `tests/unit/gui/test_api_basics.py` ([contracts/bridge.md §1 e §2](contracts/bridge.md#1-regras-gerais)):
  - `bootstrap()` responde sem importar `spdf.search` (conferido por `sys.modules`), com app, versão, edição, preferências da janela, sistema, padrões (`Documentos\SearchPDF` na primeira vez; depois a última pasta de destino) e histórico;
  - `ready()` começa a carregar o `search` por trás; uma chamada que precisa dele espera essa carga;
  - `options()` devolve as preferências efetivas e os motores instalados;
  - `validate(form)` devolve `{"ok": true}` ou o erro com `code` e `field` da tabela do contrato;
  - **envelope de erro:** um erro conhecido vira `{"error": {...}}`; uma exceção inesperada grava o detalhe e vira `code: "unexpected"` com `details_file`; nada de texto técnico.
- [X] T025 Implementar `src/spdf/gui/api.py` (`GuiApi`, com trava do estado, `bootstrap`, `ready`, `options`, `validate` e o decorador do envelope de erro). Sem importar `webview`. Faz passar T024.
- [X] T026 [P] Textos da tela em `src/spdf/gui/web/js/textos.js` e teste em `tests/architecture/test_gui_texts.py`:
  - todos os textos do protótipo saem de `telas.js` para `textos.js`;
  - **todo** `FailureReason`, todo código de erro da ponte e todo `SearchUsageError.code` tem texto (o teste lê os nomes do Python e as chaves de `textos.js`); o texto de `WRITE_ERROR` e o de "nenhum PDF" dizem o que fazer (SC-010);
  - nenhum texto menciona "terminal", "linha de comando", `spdf config` ou opções com `--` (FR-024, [contracts/ui.md §4](contracts/ui.md#4-regras-de-texto)).
  - *Feito:* códigos de erro, motivos, ajudas, etapas, abas e resumos especiais. Os demais textos de cada tela saem de `telas.js` quando a tela é ligada à ponte (US1 a US6).
- [X] T027 Ponte do lado da tela em `src/spdf/gui/web/js/ponte.js`: chamadas a `window.pywebview.api`, espera do `pywebviewready`, laço do `next_events` que desenha um lote por quadro (`requestAnimationFrame`), `window.searchpdf.onCloseRequested` e `window.searchpdf.onDrop` como ganchos. `app.js` passa a pedir o `bootstrap()` em vez de ler `dados.js`, aplicar o tema (`data-tema`) e a escala de texto, e chamar `ready()` depois do primeiro desenho.

### A janela e o comando ([R13](research.md#r13-spdf-gui-e-o-programa-da-janela), [R15](research.md#r15-abertura-rápida-sc-002), [R16](research.md#r16-integração-com-o-windows))

- [ ] T028 Implementar `src/spdf/gui/app.py`, o único módulo que importa `webview`:
  - `create_window("SearchPDF", url=file:///…/web/index.html, js_api=GuiApi, background_color=<do tema>, width/height 1024 × 680 limitados à área útil, min_size=(760, 480))`;
  - `webview.start(gui="edgechromium", http_server=False, private_mode=False, storage_path=<janela>\webview)`. Duas janelas abertas usam a mesma pasta `webview\` (o WebView2 aceita, com as mesmas opções);
  - com `WindowPrefs.apagar_webview`, apaga `webview\` antes de abrir e desliga a marca; se a pasta estiver em uso (outra janela aberta), não apaga nada, mantém a marca e abre normalmente;
  - os eventos `closing` e `drop` ficam como ganchos (completados na US2 e na US1).
- [ ] T029 `src/spdf/gui/__init__.py::main()` de verdade: `freeze_support()`; sem WebView2 Runtime, `message_box` com a explicação (o que falta, onde baixar da Microsoft, que a linha de comando continua) e `return 1`; `Records.prune()`; janela. Erro inesperado ao abrir: grava em `erros\`, caixa de mensagem com o caminho e `return 1` ([contracts/cli.md §2](contracts/cli.md#2-spdf-gui-programa-da-janela)).
- [ ] T030 [P] Modo de verificação (`SPDF_GUI_SMOKE=<arquivo>`): janela escondida; ao `ready()`, grava em JSON os tempos (início do processo, janela criada, tela pronta, `search` carregado) e fecha com 0. Teste em `tests/unit/gui/test_smoke_mode.py` com a janela trocada por um dublê.
- [ ] T031 [P] Testes do comando em `tests/integration/test_gui_cmd.py` ([contracts/cli.md §1](contracts/cli.md#1-spdf-gui)), com `subprocess.Popen` trocado por um dublê:
  - abre o programa desligado do terminal (`DETACHED_PROCESS`, sem herdar o console) e devolve 0;
  - ordem de procura: `spdf-gui.exe` ao lado do executável; `spdf-gui` da pasta de scripts; `pythonw.exe -m spdf.gui`;
  - sem o pacote `webview` (`importlib.util.find_spec` → `None`): `✖ A janela do SearchPDF não está instalada.` com o comando de instalar e código 2;
  - programa não encontrado: `✖ Não encontrei o programa da janela (spdf-gui).` e código 2;
  - argumento a mais: erro de uso do Typer; `spdf --help` lista "Abre a janela do SearchPDF".
- [ ] T032 Implementar `src/spdf/cli/gui_cmd.py` e registrar em `src/spdf/cli/__init__.py` (sem importar `spdf.gui`). Faz passar T031; ouro verde.
- [ ] T033 Medir a abertura: `uv run spdf-gui` com `SPDF_GUI_SMOKE` 5 vezes e anotar a mediana em `specs/013-gui/checklists/abertura.md` (data, máquina, pelo Python). Esperado próximo do spike (tela pronta ≈ 0,77 s); se passar de 1,5 s, investigar os imports do `main` antes de seguir.

**Checkpoint**: `spdf gui` abre a janela SearchPDF com a tela do protótipo ligada ao Python, sem porta e sem clarão; a CLI está idêntica (ouro verde) e tem `run.workers`.

---

## Phase 3: User Story 1 - Procurar e extrair as páginas de uma pessoa (Priority: P1) 🎯 MVP

**Goal**: preencher o nome e as pastas, extrair e ver o resumo e a pasta do resultado, igual à do `spdf extract`.

**Independent Test**: numa pasta de exemplo com PDFs de texto, extrair as páginas de um nome pela janela só com o teclado; a pasta gerada é igual à do `spdf extract` com as mesmas escolhas (`tests/integration/gui/test_same_as_cli.py`), e a entrada fica intacta.

### Tests for User Story 1 ⚠️

- [ ] T034 [US1] Conferir que o WebView2 entrega o caminho de uma **pasta** solta na janela (`pywebviewFullPath`), com um protótipo mínimo do evento `drop` em `src/spdf/gui/app.py`; anotar o resultado em `specs/013-gui/checklists/abertura.md`. Se não entregar, registrar a limitação na ADR 0019, tirar "arrastar a pasta" do FR-005 e voltar a spec para revisão antes de seguir ([R16](research.md#r16-integração-com-o-windows)).
- [ ] T035 [P] [US1] Testes em `tests/unit/gui/test_api_extract.py`:
  - `start_run("extract", {form})` → avisos → `done` com `output_dir` e `report_file`; o resumo sai do `RunReport` do `run_finished`;
  - erros do formulário iguais aos do `validate`, com `field`;
  - OCR pedido sem motor: `engine_missing` com o guia (Princípio IV);
  - o histórico ganha a pasta dos PDFs, a de destino e o termo **depois** do `run_started`, não antes (uma busca recusada não grava);
  - `open_path("folder" | "report" | "pdf", path)` chama `os.startfile` (dublê); caminho que sumiu → `missing`;
  - `choose_folder(field, start)` com a caixa do Windows trocada por um dublê;
  - uma busca com opções de "Mais opções" diferentes das preferências não muda o `config.toml` (hash igual antes e depois; US1, cenário 7).
- [ ] T036 [P] [US1] Testes em `tests/integration/gui/test_same_as_cli.py` (SC-003): para cada caso do teste de ouro que a janela consegue pedir (normalizado, exato, regex, aproximada, OCR com o motor falso, subpastas desligadas, filtros, uma página por arquivo, sem relatório), o `SearchRequest` montado pelo formulário e o montado pela CLI dão o mesmo `ExtractOptions` (fora a hora), e as duas pastas de resultado têm os mesmos PDFs, a mesma subpasta `aproximados\` e o mesmo relatório.
- [ ] T037 [P] [US1] Testes em `tests/integration/gui/test_input_untouched.py`: hash e listagem da árvore de entrada iguais antes e depois de extrair pela janela (com e sem OCR). As histórias seguintes acrescentam os seus fluxos neste arquivo.

### Implementation for User Story 1

- [ ] T038 [US1] `GuiApi.start_run("extract")`, `open_path`, `choose_folder` em `src/spdf/gui/api.py`: formulário → `form_to_request` → `prepare_extract` → `RunSession` com `run_extract`; gravação do histórico no `run_started`. Faz passar T035 a T037.
- [ ] T039 [US1] Soltar uma pasta em `src/spdf/gui/app.py`: o evento `drop` da área de soltar chama `window.searchpdf.onDrop({"field", "paths"})`; na tela, uma pasta preenche o campo; um arquivo ou várias pastas mostram o que é aceito.
- [ ] T040 [US1] Tela "Procurar" ligada à ponte em `src/spdf/gui/web/js/acoes.js` e `telas.js` ([contracts/ui.md §2](contracts/ui.md#2-telas-e-estados)):
  - campos preenchidos pelo `bootstrap()` (destino da primeira vez ou o último; última pasta dos PDFs);
  - sugestões do histórico ao digitar o termo e ao abrir as pastas (↓ / ↑, Enter, Esc), com as pastas indisponíveis marcadas e não escolhíveis;
  - `validate` ao sair de um campo e ao extrair: erro junto do campo, com o foco nele; nada começa (FR-007);
  - "Mais opções" fechado, com a etiqueta "N alteradas" quando alguma opção difere das preferências (`options()`);
  - ajudas "?" (OCR, "Como comparar", "Busca aproximada"), abertas por clique ou Enter e fechadas por Esc ou clique fora;
  - Enter em qualquer campo extrai.
- [ ] T041 [US1] Tela "Resumo" em `src/spdf/gui/web/js/telas.js` e `acoes.js` (FR-009, FR-010):
  - PDFs e páginas verificados; encontradas, exatas e aproximadas separadas, com a recomendação de revisar;
  - cada não verificado ou com falha, com o motivo (texto de `textos.js` por `FailureReason`);
  - nada encontrado: dito claramente, com quantos PDFs foram verificados;
  - com o OCR desligado e páginas sem texto: aviso em destaque e "Procurar de novo incluindo as escaneadas" (repete a busca com `ocr=true`);
  - uso do OCR: páginas lidas, motor e quantas vieram do texto guardado (FR-009);
  - **casos extremos com as regras da CLI, sem regra nova:** pasta sem nenhum PDF (zero verificados: "Nenhum PDF nesta pasta", com a dica das subpastas); pasta que some no meio (`READ_ERROR`); destino sem permissão ou disco cheio (`WRITE_ERROR`: o que foi gravado e "escolha outra pasta de destino");
  - "Abrir a pasta do resultado", "Abrir o relatório" e cada PDF gerado.
- [ ] T042 [US1] Erro inesperado na tela: mensagem simples com "Ver detalhes" (`open_path("details", …)`); sem `details_file`, a mensagem aparece sem o link (FR-028, FR-034).
- [ ] T043 [P] [US1] Testes da tela em `tests/ui/test_extract_keyboard.py` e `tests/ui/test_form_errors.py` (marcador `ui`; fixture em `tests/ui/conftest.py` que abre `web/index.html` no Edge com `channel="msedge"` e liga `window.pywebview.api` a uma `GuiApi` real por `page.expose_binding`): extrair só com o teclado, do termo ao resumo e "Abrir a pasta do resultado" (SC-011); erros do formulário junto do campo, com o foco nele. E `tests/ui/test_summary_failures.py`: extrair na `sample_tree` (com senha, corrompido, em branco, só na nuvem com "Pular") e numa pasta sem PDF; **todo** não verificado aparece no resumo com o motivo, igual à lista da CLI para a mesma pasta (SC-006).

**Checkpoint**: a US1 funciona sozinha: extrair pela janela dá a mesma pasta que a CLI, sem tocar na entrada.

---

## Phase 4: User Story 2 - Acompanhar, parar e responder às perguntas (Priority: P1)

**Goal**: andamento por etapa e por página, Parar com "Parando…" na hora, pergunta da nuvem e confirmação ao fechar a janela.

**Independent Test**: com PDFs escaneados e o motor falso, acompanhar o andamento por página, parar no meio e ver o resumo de execução interrompida; com arquivos só na nuvem, responder "Pular" e vê-los como não verificados.

### Tests for User Story 2 ⚠️

- [ ] T044 [P] [US2] Testes em `tests/integration/gui/test_run_session.py`:
  - **Parar:** `stop(run_id)` → `control.cancel(StopReason.CANCEL)`; com OCR (motor falso lento), a execução termina em até 5 s, o que terminou é gravado e os restantes aparecem como execução interrompida (SC-004); repetir `stop` não muda nada;
  - **nuvem:** `confirm_cloud_download` vira `question` com `question_id`, estado `waiting_answer`; `answer(id, false)` vale como `--skip-cloud` e os arquivos aparecem como não verificados; resposta a uma pergunta que não está mais pendente é ignorada;
  - **fechar:** `confirm_close()` com execução para, espera a thread e libera o fechamento; durante uma pergunta, a resposta é "não" e a execução para;
  - **andamento:** `processing_started`, `file_finished` e `page_progress` chegam na ordem, com o lote enxuto.

### Implementation for User Story 2

- [ ] T045 [US2] Perguntas e parada em `src/spdf/gui/runs.py` (`GuiListener.ask` com `data-model.md: RunSession.pending_question`; `stop`; `close_and_wait(timeout)`) e os métodos `answer`, `stop` e `confirm_close` em `src/spdf/gui/api.py`. Faz passar T044.
- [ ] T046 [US2] Fechar com execução em `src/spdf/gui/app.py`: o evento `closing` cancela o fechamento quando há execução e chama `window.searchpdf.onCloseRequested()`; depois do `confirm_close`, fecha a janela (FR-014).
- [ ] T047 [US2] Tela "Andamento" em `src/spdf/gui/web/js/telas.js` e `acoes.js` (FR-011, FR-012): etapa, PDFs feitos de quantos, página em leitura de cada PDF com OCR, tempo estimado; a estimativa é calculada na tela pelo ritmo dos `file_finished` e dos `page_progress` (os avisos da 012 não trazem estimativa; no terminal, ela vem do Rich) e só aparece depois de alguns itens; só os números e a barra mudam, uma vez por quadro; Parar (e Esc) mostra "Parando…" na hora, antes da resposta do Python (SC-004).
- [ ] T048 [US2] Diálogos em `src/spdf/gui/web/js/telas.js` e `acoes.js`: pergunta da nuvem ("Baixar e verificar", padrão / "Pular", com a quantidade e o tamanho); "Parar e fechar" / "Continuar a busca" ao fechar; Enter no botão padrão, Esc cancela.
- [ ] T049 [P] [US2] Testes da tela em `tests/ui/test_stop_and_cloud.py`, **só com o teclado** (SC-011): Esc no andamento mostra "Parando…" na hora e termina no resumo de execução interrompida; na pergunta da nuvem, Tab até "Pular" e Enter lista os não verificados, e Enter direto baixa; ao fechar com execução, Esc em "Continuar a busca" mantém a busca.

**Checkpoint**: US1 + US2 = o mínimo para entregar. Fazer aqui o teste da abertura com um colega (quickstart, item 9) antes de seguir.

---

## Phase 5: User Story 3 - Listar sem extrair, revisar e extrair as marcadas (Priority: P2)

**Goal**: "Revisar antes de extrair" mostra a lista, todas marcadas; desmarcar e extrair só as marcadas, salvar e abrir a lista do Excel, com a conferência ao abrir.

**Independent Test**: numa busca com aproximados de duas pessoas parecidas, revisar, desmarcar as da pessoa errada e extrair as marcadas; a pasta gerada é igual à do `spdf extract --from-csv` com uma lista só das marcadas. O mesmo resultado sai salvando a lista, editando e abrindo de volta.

### Tests for User Story 3 ⚠️

- [ ] T050 [P] [US3] Testes em `tests/unit/discovery/test_table_from_rows.py`: `table_from_rows(rows, list_dir)` dá as mesmas `ListRow` que o `read_list` de um CSV com as mesmas linhas ([R7](research.md#r7-revisar-salvar-e-extrair-as-marcadas)).
- [ ] T051 [P] [US3] Testes em `tests/unit/search/test_list_from_rows.py`: `plan_from_rows(...)` dá o mesmo `ListPlan` que `build_list_plan(read_list(csv))`; `save_find_list(report, ids, path)` grava pelo `write_find_csv` só as linhas pedidas, no formato do `find --csv`, e recusa um arquivo existente.
- [ ] T052 [P] [US3] Testes em `tests/integration/gui/test_lists.py`:
  - `start_run("review")` → `done` com `list_rows` no formato de `data-model.md: PageRow` (`PageRow.id`, `PageRow.path`, `PageRow.relative_path`, `PageRow.page`, `PageRow.kind`, `PageRow.similarity`, `PageRow.via_ocr`, `PageRow.snippet`, `PageRow.marked` = `true`);
  - `start_run("extract_marked", {run_id, ids, output_dir})` dá a mesma pasta de resultado que `spdf extract --from-csv` com uma lista só dessas linhas;
  - `save_list(run_id, ids)` (caixa "Salvar como" trocada por dublê) grava só as marcadas; arquivo existente → `exists`;
  - `start_run("check_list", {path})` com uma lista editada: as páginas que conferem voltam em `list_rows`; as linhas inválidas e as que não conferem mais vão no aviso; `ListFormatError` / `ListUsageError` → `list_unusable` com `params`;
  - nada é gravado em disco no caminho das marcadas.
- [ ] T053 [US3] Acrescentar a `tests/integration/gui/test_input_untouched.py`: revisar, extrair as marcadas e abrir uma lista deixam a entrada intacta.

### Implementation for User Story 3

- [ ] T054 [P] [US3] Implementar `table_from_rows` em `src/spdf/discovery/listing.py`. Faz passar T050.
- [ ] T055 [US3] Implementar `plan_from_rows` e `save_find_list` em `src/spdf/search/list_plan.py` (ao lado do `build_list_plan`) e exportar em `src/spdf/search/__init__.py`. Faz passar T051.
- [ ] T056 [US3] `start_run("review" | "extract_marked" | "check_list")`, `save_list` e `choose_list` em `src/spdf/gui/api.py`; as linhas da lista a partir de `data-model.md: RunSession.result`, guardado pela sessão. Faz passar T052 e T053.
- [ ] T057 [US3] Lista virtual em `src/spdf/gui/web/js/lista.js` (novo): só as linhas visíveis existem, altura fixa por linha; marcar e desmarcar (uma, todas, todos os aproximados), filtro dos aproximados, contagem, botão "Extrair N páginas" (indisponível com zero, com a explicação); ↑ / ↓, Home / End, Espaço (FR-016, FR-017, SC-005).
- [ ] T058 [US3] Tela "Lista" em `src/spdf/gui/web/js/telas.js` e `acoes.js`: "Revisar antes de extrair" ao lado de "Extrair páginas"; "Salvar lista…"; "Abrir uma lista salva…" com a conferência (andamento e Parar) e o aviso das linhas inválidas e das páginas que não conferem, antes de extrair; confirmação ao fechar uma lista com marcas mudadas, como no protótipo.
- [ ] T059 [P] [US3] Testes da tela em `tests/ui/test_review.py` e `tests/ui/test_list_5000.py`: revisar, desmarcar e extrair as marcadas (contagem e botão com o número); lista de 5.000 linhas: rolar, marcar e andar com as setas respondem em < 0,5 s (SC-005), também com uma busca rodando ao mesmo tempo (uma conferência de lista com o motor falso lento).

**Checkpoint**: US3 funciona com a lista sem a prévia; o resultado é o do `extract --from-csv`.

---

## Phase 6: User Story 4 - Ver a página encontrada (Priority: P2)

**Goal**: ver a página dentro da janela, com o termo destacado, zoom nítido, arrastar, "Ampliar" e "Abrir o PDF", sem tocar na entrada.

**Independent Test**: numa lista com aproximados, abrir uma página, aumentar o zoom, ampliar, andar com ← e → e voltar com Esc ao mesmo ponto da lista; a imagem aparece em até 2 s num PDF de centenas de páginas, e a entrada fica intacta.

### Tests for User Story 4 ⚠️

- [ ] T060 [P] [US4] Testes em `tests/unit/matching/test_locate.py`: `locate(mode, target, threshold, text)` devolve os trechos `(início, fim)` no texto original nos quatro modos (normalizado com acento e quebra de linha, exato, regex, aproximado), os mesmos que encontraram a página ([R9](research.md#r9-destaque-do-termo-na-página)).
- [ ] T061 [P] [US4] Testes em `tests/unit/extraction/test_render_view.py`: `render_view(path, page, width_px)` desenha só para leitura na largura pedida, com o lado maior limitado a 4.096 px; `char_boxes(textpage, spans)` devolve os retângulos em frações da página (0 a 1), já com a rotação (páginas giradas de 90°, 180° e 270°).
- [ ] T062 [P] [US4] Testes em `tests/integration/gui/test_page_view.py`:
  - `page_view` com destaque (`highlight_status: found`), sem destaque achado (`none`) e em página lida pelo OCR (`ocr`, sem retângulos);
  - arquivo que sumiu → `missing`; PDF com senha ou corrompido → `unreadable`;
  - `render_page` pela ponte com as regras de `data-model.md: PageViewRequest.path` (só PDFs de uma lista desta janela; outro → `not_listed`), `PageViewRequest.page` (≥ 1), `PageViewRequest.width_px` (200 a 4.096) e `PageViewRequest.request_id` (um pedido que ficou para trás → `stale`);
  - `data-model.md: PageViewRequest.highlight` com a regra da busca que achou a página, ou `null` (sem destaque);
  - a resposta com `data-model.md: PageViewResult.status`, `PageViewResult.image` (JPEG em `data:`), `PageViewResult.width`, `PageViewResult.height`, `PageViewResult.page_count`, `PageViewResult.highlights` e `PageViewResult.highlight_status`;
  - o processo de prévia é reaberto se cair (morto pelo teste) e fechado com a janela;
  - uma página A4 a ~1.600 px volta em menos de 2 s (SC-013).
- [ ] T063 [US4] Acrescentar a `tests/integration/gui/test_input_untouched.py`: ver páginas (com e sem destaque, várias larguras) deixa a entrada intacta e não grava imagem em disco.

### Implementation for User Story 4

- [ ] T064 [P] [US4] Implementar `locate` em `src/spdf/matching/` (a partir das posições que os comparadores de hoje já calculam) e exportar. Faz passar T060.
- [ ] T065 [P] [US4] Implementar `render_view` e `char_boxes` em `src/spdf/extraction/` (pypdfium2 só para leitura; `get_text_range`, `count_rects` / `get_rect`). Faz passar T061.
- [ ] T066 [US4] Implementar `src/spdf/search/page_view.py` (`page_view(path, page, width_px, highlight) -> PageView`: extração + comparação, sem gravar nada) e exportar em `src/spdf/search/__init__.py`.
- [ ] T067 [US4] Implementar `src/spdf/gui/pages.py` ([R8](research.md#r8-ver-a-página-processo-de-prévia-e-zoom)): processo de prévia (`multiprocessing`, *spawn*) aberto por trás depois do `ready()`, conversa por `Pipe`, só o pedido mais recente vale, reabertura se cair; JPEG qualidade 85 com o Pillow; o erro inesperado do processo vai para `Records`. E `render_page` em `src/spdf/gui/api.py`. Faz passar T062 e T063.
- [ ] T068 [US4] Vista da página em `src/spdf/gui/web/js/acoes.js`, `app.js` e `telas.js`: a `.pagina` desenhada do protótipo vira `<img>` com os destaques por cima (em frações); começa ajustada à largura e centrada no termo (topo, se `ocr` ou `none`); zoom de 25% a 400% pelos botões, + / − / 0 e Ctrl + roda (escala na hora, imagem nova 200 ms depois do último passo, na largura × `devicePixelRatio`); arrastar quando não cabe; "Abrir o PDF" (`open_path("pdf", origem)`); arquivo que sumiu explicado (FR-020, FR-021).
- [ ] T069 [US4] Página ampliada em `src/spdf/gui/web/js/telas.js` e `acoes.js`: "Ampliar", Enter na lista e duplo clique abrem a janela centrada com o mesmo zoom; Anterior / Próxima (← / →); "Extrair esta página" quando a lista permite marcar (vale para a lista); Esc ou clique fora volta à lista no mesmo ponto; foco preso no diálogo.
- [ ] T070 [US4] Ver a página também no **resumo** de uma extração (FR-020): as páginas encontradas do `RunReport` viram uma lista só de leitura (sem marcar), com a mesma vista.
- [ ] T071 [P] [US4] Testes da tela em `tests/ui/test_preview.py`: imagem e destaque, zoom com os botões e as teclas, ampliar, ← e →, Esc volta à lista no mesmo ponto; a imagem nova depois de um zoom e a página ampliada chegam em até 2 s (SC-013).

**Checkpoint**: US3 + US4 = a revisão na janela com a página ao lado.

---

## Phase 7: User Story 5 - Preparar pastas e cuidar das páginas escaneadas (Priority: P2)

**Goal**: "Páginas escaneadas": situação do OCR, preparar uma pasta (estimativa, pergunta, andamento, Parar) e apagar o texto guardado.

**Independent Test**: preparar uma pasta de escaneados com o motor falso, parar no meio, preparar de novo (só as que faltavam) e apagar o texto guardado; os números da janela são os do `spdf ocr` em cada passo.

### Tests for User Story 5 ⚠️

- [ ] T072 [P] [US5] Testes em `tests/unit/gui/test_api_ocr.py`:
  - `ocr_status()` devolve o mesmo que o `ocr_status` do `search` (motores, motor em uso, espaço por motor, limite);
  - `clear_ocr(engine)` e `clear_ocr(None)`; `CacheInUseError` → `cache_in_use`;
  - `start_run("fill", {...})`: estimativa, `confirm_ocr` como `question`; "Agora não" vale como `--dry-run` (`FillReport.declined`); Parar; preparar de novo lê só o que faltava;
  - `FillUsageError` / `FillCapacityError` → `refused` com o código.
- [ ] T073 [US5] Acrescentar a `tests/integration/gui/test_input_untouched.py`: preparar uma pasta deixa a entrada intacta.

### Implementation for User Story 5

- [ ] T074 [US5] `ocr_status`, `clear_ocr` e `start_run("fill")` em `src/spdf/gui/api.py` (o `fill` com `run.workers`). Faz passar T072 e T073.
- [ ] T075 [US5] Tela "Páginas escaneadas" em `src/spdf/gui/web/js/telas.js` e `acoes.js` (FR-022, FR-023): situação por motor; "Preparar uma pasta" com a escolha da pasta (`choose_folder("fill_dir")`), estimativa, pergunta "Continuar" / "Agora não", andamento e Parar; "Apagar" por motor ou todos, com confirmação; sem motor instalado, o guia só ao pedir o OCR.

**Checkpoint**: US5 funciona sozinha e bate com o `spdf ocr`.

---

## Phase 8: User Story 6 - Ajustar as preferências (Priority: P3)

**Goal**: as chaves do `spdf config` (com padrão e voltar ao padrão), "Usar vários processos", tema, histórico, log completo e registros.

**Independent Test**: ligar o OCR nas preferências e ver no `spdf config`; mudar "Usar vários processos" para 2 e ver `run.workers = 2`; `spdf config reset run.workers` aparece na janela ao reabrir as preferências.

### Tests for User Story 6 ⚠️

- [ ] T076 [P] [US6] Testes em `tests/unit/gui/test_api_settings.py`:
  - `settings()` igual ao `list_settings()` (valor, padrão, origem, descrição, avisos do arquivo);
  - `update_setting(name, value)` grava no mesmo `config.toml` e aparece na hora no `spdf config` (SC-009); valor inválido → `invalid_value` com `field = name` e `params.min/max/choices`; `reset_setting(name)`;
  - `run.workers` com `auto` e com um número;
  - arquivo de configuração com problema: `config_unreadable`, e a janela usa os padrões;
  - `window_prefs(changes)` grava `janela.json` (tema, lembrar termos, log completo); desligar "Lembrar os últimos termos" apaga na hora os termos guardados, e as pastas continuam (FR-027);
  - `clear_history()`, `records()` (espaço de `erros\` e `logs\`), `clear_records()` (marca `apagar_webview`);
  - com o log completo ligado, cada execução grava um `logs\log-*.txt` com o conteúdo do `--log` (FR-032).

### Implementation for User Story 6

- [ ] T077 [US6] `settings`, `update_setting`, `reset_setting`, `window_prefs`, `clear_history`, `records` e `clear_records` em `src/spdf/gui/api.py`. Faz passar T076.
- [ ] T078 [US6] Tela "Preferências" em `src/spdf/gui/web/js/telas.js` e `acoes.js` (FR-024, FR-027, FR-032 a FR-034): cada chave com explicação, padrão e "Voltar ao padrão"; valor inválido junto do campo; "Usar vários processos" com "Automático (N)" e um número; Aparência (Como o Windows, Claro, Escuro) aplicada na hora; histórico ("Apagar histórico", "Lembrar os últimos termos"); log completo; espaço dos registros e "Apagar registros"; aviso de configuração com problema.
- [ ] T079 [P] [US6] Testes da tela em `tests/ui/test_preferences.py`: valor inválido recusado junto do campo; voltar ao padrão; `run.workers`; tema aplicado na hora.

**Checkpoint**: todas as histórias funcionam sozinhas.

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: pacote, aparência em telas pequenas, documentação, versão e validação com colegas.

- [ ] T080 Pacote em `packaging/windows/` ([R14](research.md#r14-empacotamento)):
  - `spdf_gui_entry.py` (chama `spdf.gui.main`);
  - `freeze.py`: segundo `Executable("spdf_gui_entry.py", base="gui", target_name="spdf-gui", icon=packaging/icon/SearchPDF.ico)`; o `spdf.exe` também com o ícone; `packages` com `webview`, `clr_loader`, `pythonnet`; `include_files` com `src/spdf/gui/web` → `lib/spdf/gui/web` e o texto da licença do SDK do WebView2; `excludes` com `webview.platforms.cocoa`, `gtk`, `qt`, `android`, `cef` (o `tkinter` continua fora).
- [ ] T081 [P] `scripts/build_exe.py`: o teste rápido também abre `spdf-gui.exe` no modo de verificação e confere os tempos. Testes em `tests/packaging/test_exe.py` (marcador `packaging`): `spdf-gui.exe` existe com o ícone, abre no modo de verificação e grava os tempos; os arquivos de `web/` estão no pacote; a lista de licenças tem as dependências novas e o SDK do WebView2.
- [ ] T082 [P] `tests/architecture/test_packaging_rules.py`: `freeze_support()` é a primeira chamada também em `spdf.gui.main`.
- [ ] T083 [P] Testes da tela em `tests/ui/test_appearance.py`: tema escuro e janela de 911 × 480 sem cortes nem rolagem horizontal; `TextScaleFactor` de 150% aplicado (FR-030).
- [ ] T084 [P] `docs/ARQUITETURA.md`: o `gui` nas §3, §4, §8, §9 e §11 (segundo cliente, camadas, ponte, processo de prévia, dados da janela).
- [ ] T085 [P] `docs/CLI.md`: seção `spdf gui` e a chave `run.workers` (na tabela do `spdf config` e no `--workers`) ([contracts/cli.md](contracts/cli.md)).
- [ ] T086 [P] `docs/INSTALACAO.md` e `README.md`: o extra `gui`, o WebView2 Runtime, o `spdf-gui.exe` e como abrir a janela.
- [ ] T087 Versão 0.11.0 em `src/spdf/__init__.py` e `pyproject.toml`; `CHANGELOG.md` (janela SearchPDF, `spdf gui`, `run.workers`); `docs/ROADMAP.md` (013 entregue).
- [ ] T088 Rodar o [quickstart](quickstart.md), itens 1 a 8: `uv run pytest`, `uv run lint-imports`, ouro sem regravar, `uv run --group ui pytest -m ui`, os fluxos manuais (incluindo duas janelas e a linha de comando ao mesmo tempo, FR-015) e o pacote (anotar o tamanho do `.zip`).
- [ ] T089 Abertura num computador do escritório (quickstart, item 9): duas medições com `SPDF_GUI_SMOKE`, anotadas em `specs/013-gui/checklists/abertura.md` (SC-002).
- [ ] T090 Teste com 5 colegas (quickstart, item 10; SC-001, SC-012, SC-014), registrado em `specs/013-gui/checklists/validation.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1):** T001 e T002 feitas. T003 → T005; T006, T007 e T008 depois de T005 (o import-linter precisa do pacote `spdf.gui` e do `webview` instalado); T004 só depende de T003.
- **Foundational (Phase 2):** depende do Setup. Bloqueia todas as histórias.
  - T009 → T010 → T011 (ouro verde ao fim);
  - T012 → T013 (depois de T010, porque a resolução entra no `requests.py`);
  - T014 → T015; T016 → T017; T018 → T019; T020 → T021 (depois de T017); T022 → T023 (depois de T010 e T015); T024 → T025 (depois de T015, T019 e T021);
  - T026 e T027 depois de T006; T028 depois de T025 e T027; T029 depois de T019 e T028; T030 depois de T029; T031 → T032; T033 por último.
- **User Stories (Phase 3+):** todas dependem da Phase 2.
- **Polish (Phase 9):** depois das histórias que entram na entrega. T080 a T083 podem começar depois da US2.

### User Story Dependencies

- **US1 (P1):** só da Phase 2. T034 é a primeira tarefa.
- **US2 (P1):** usa a tela de andamento e o resumo da US1 (T041). Entrega junto com a US1.
- **US3 (P2):** usa o formulário da US1 e o andamento da US2 (a conferência da lista tem Parar).
- **US4 (P2):** precisa de uma lista (US3, ou o resumo da US1 para T070). Entrega junto com a US3.
- **US5 (P2):** usa as perguntas e o andamento da US2; independente da US3 e da US4.
- **US6 (P3):** independente das outras, fora a chave `run.workers` (Phase 2).

### Within Each User Story

- Testes primeiro, falhando; depois o `search` / filtros; depois a `GuiApi`; por último a tela e os testes `ui`.
- `tests/integration/gui/test_input_untouched.py` é o mesmo arquivo em T037, T053, T063 e T073: essas tarefas não rodam em paralelo entre si.
- `src/spdf/gui/api.py`, `web/js/telas.js` e `web/js/acoes.js` são tocados por várias histórias: dentro de uma história, as tarefas desses arquivos são em sequência.

### Parallel Opportunities

- Phase 1: T004 junto com T005; depois, T006, T007 e T008 juntas.
- Phase 2: os testes T009, T012, T014, T016, T018, T020, T022 e T024 juntos; as implementações de `store`, `records` e `winsys` (T015, T017, T019) juntas.
- US3: T050 e T051 juntos; T054 em paralelo com T055.
- US4: T060, T061 e T062 juntos; T064 e T065 juntos.
- Com a Phase 2 pronta, a US5 e a US6 podem andar em paralelo com a US3 e a US4.

---

## Parallel Example: Phase 2

```text
# Testes que não dependem uns dos outros:
Task: "Testes em tests/unit/search/test_requests.py"            (T009)
Task: "Testes em tests/unit/gui/test_store.py"                   (T014)
Task: "Testes em tests/unit/gui/test_records.py"                 (T016)
Task: "Testes em tests/unit/gui/test_winsys.py"                  (T018)

# Depois, as implementações de arquivos diferentes:
Task: "Implementar src/spdf/gui/store.py"                        (T015)
Task: "Implementar src/spdf/gui/records.py"                      (T017)
Task: "Implementar src/spdf/gui/winsys.py"                       (T019)
```

## Parallel Example: User Story 4

```text
Task: "Testes em tests/unit/matching/test_locate.py"             (T060)
Task: "Testes em tests/unit/extraction/test_render_view.py"      (T061)
Task: "Testes em tests/integration/gui/test_page_view.py"        (T062)

Task: "Implementar locate em src/spdf/matching/"                 (T064)
Task: "Implementar render_view e char_boxes em src/spdf/extraction/" (T065)
```

---

## Implementation Strategy

### MVP First (US1 + US2)

1. Phase 1 e Phase 2: a janela abre pelo `spdf gui`, medida (T033), e a CLI está idêntica.
2. US1 (começando por T034, o caminho da pasta solta) e US2.
3. **Parar e validar:** `test_same_as_cli`, `test_input_untouched`, testes `ui` do teclado e do Parar; a abertura num computador do escritório (quickstart, item 9).

### Incremental Delivery

1. Setup + Foundational → a janela abre, sem fluxo.
2. US1 + US2 → o mínimo para entregar (extrair, acompanhar, parar).
3. US3 + US4 juntas → a revisão na janela, com a página ao lado.
4. US5 → preparar pastas.
5. US6 → preferências.
6. Polish → pacote, documentação, 0.11.0 e o teste com 5 colegas.

Cada passo deixa a suíte e o ouro verdes.

---

## Notes

- [P] = arquivos diferentes, sem dependência de tarefa incompleta.
- Commits em Conventional Commits, em inglês, um por tarefa ou grupo lógico.
- Marcar cada tarefa feita com `[X]` neste arquivo.
- Nenhum texto da janela menciona o terminal; o nome do aplicativo é SearchPDF.
- O protótipo em `specs/013-gui/design/prototipo/` fica como registro do que os colegas aprovaram; mudanças na tela passam por [contracts/ui.md](contracts/ui.md).
