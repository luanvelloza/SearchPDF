# Implementation Plan: Interface de janela (`spdf gui`)

**Branch**: `feat/013-gui` (a partir de `main` na 0.10.0) | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/013-gui/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Uma janela opcional, **SearchPDF**, para quem não usa o terminal: procurar e extrair, acompanhar e
parar, revisar a lista e extrair as marcadas, ver a página com zoom, preparar pastas com
escaneadas e ajustar as preferências. Ela é um segundo cliente do `search`, ao lado da CLI, com as
mesmas regras, a mesma configuração e o mesmo cache. O design já foi aprovado pelos colegas
(esboços e protótipo).

- **Tecnologia:**
  - **pywebview com o WebView2** (o motor do Edge, que vem no Windows);
  - a tela é a do protótipo (HTML, CSS e JS puros, sem build), carregada por `file://`, sem porta
    local;
  - no spike, a tela fica pronta em 0,73 s no executável
  ([R1](research.md#r1-tecnologia-da-janela), [R2](research.md#r2-webview2-runtime),
  [R3](research.md#r3-carregar-a-tela-sem-rede)).
- **Ponte:**
  - a tela chama a `GuiApi` (Python) pelo `js_api`;
  - os avisos da 012 chegam à tela por **espera longa** (`next_events`), em lotes, sem empurrar
    JavaScript;
  - os textos ficam na tela e o Python manda códigos
  ([R4](research.md#r4-ponte-entre-a-tela-e-o-python)).
- **Execução:**
  - uma `RunSession` por janela, com uma execução por vez numa thread;
  - um `GuiListener` responde às perguntas da nuvem e do OCR pela tela;
  - Parar e fechar a janela usam o `RunControl` da 012
  ([R5](research.md#r5-a-execução-na-janela)).
- **Mesmo resultado que a CLI:**
  - a montagem das opções sai de `cli/app.py` para `search/requests.py`
    (`SearchRequest` → `prepare_extract`/`prepare_find`), usada pelas duas interfaces;
  - o teste de ouro prova que a CLI não muda
  ([R6](research.md#r6-as-mesmas-opções-que-a-cli)).
- **Revisar e extrair as marcadas:**
  - `run_find` → lista; as marcadas viram uma lista do `find` **em memória** →
    `run_extract_list`;
  - "Salvar lista…" usa o mesmo `write_find_csv`;
  - "Abrir lista…" confere na hora com `run_extract_list` em simulação
  ([R7](research.md#r7-revisar-salvar-e-extrair-as-marcadas)).
- **Ver a página:**
  - um **processo de prévia** separado (o PDFium não aceita duas threads) desenha a página na
    largura da vista, refeita a cada zoom, em JPEG (Pillow);
  - o destaque usa a mesma regra da busca (`matching.locate`) e os retângulos do PDFium; as
    páginas lidas pelo OCR ficam sem destaque
  ([R8](research.md#r8-ver-a-página-processo-de-prévia-e-zoom),
  [R9](research.md#r9-destaque-do-termo-na-página)).
- **Dados da janela:** histórico, tema, registros e a pasta do WebView2 ficam em
  `%LOCALAPPDATA%\spdf\janela\`, apagáveis pela janela
  ([R11](research.md#r11-os-dados-da-janela), [R12](research.md#r12-registros-técnicos-fr-028-fr-032-a-fr-034)).
- **CLI:**
  - comando `spdf gui`, que abre o `spdf-gui` desligado do terminal;
  - chave nova **`run.workers`** (a spec dizia `workers`)
  ([R10](research.md#r10-chave-runworkers), [R13](research.md#r13-spdf-gui-e-o-programa-da-janela)).
- **Pacote:** `spdf-gui.exe` (sem console) na mesma pasta do `spdf.exe`, extra `gui` na
  instalação pelo Python ([R14](research.md#r14-empacotamento)).
- **Governança, antes do código:**
  - emenda da constituição **2.4.0** (a interface deixa de ser só de console);
  - **ADR 0019**;
  - versão **0.11.0**
  ([R19](research.md#r19-governança-versão-e-documentação)).

## Technical Context

**Language/Version**: Python 3.14 (sem mudança). Tela em HTML, CSS e JavaScript puros (scripts
clássicos, sem módulos ES, sem Node e sem etapa de build).

**Primary Dependencies**: extra novo `gui`:
- **pywebview** ≥ 6.2.1, < 7 (BSD-3-Clause). Traz pythonnet e clr-loader (MIT), cffi (MIT-0),
  pycparser (BSD-3-Clause), proxy-tools e bottle (MIT), typing-extensions (PSF-2.0) e as DLLs do
  SDK do WebView2 (licença da Microsoft de três cláusulas, no estilo BSD-3-Clause; ADR 0019).
- **Pillow** ≥ 13, < 14 (MIT-CMU), já no `uv.lock` pelo reportlab.

O grupo de desenvolvimento novo `ui` traz o Playwright (Apache-2.0), só para os testes da tela.
O núcleo continua sem dependência nova.

**Storage**:
- `config.toml` e cache do OCR: sem mudança, mais a chave `run.workers`;
- novo `%LOCALAPPDATA%\spdf\janela\`: `janela.json`, `historico.json`, `erros\`, `logs\`,
  `webview\` (R11).

**Testing**: pytest, como hoje, mais:
- testes da `GuiApi` sem janela, na suíte padrão;
- o mesmo resultado que a CLI (SC-003);
- a entrada intacta em todos os fluxos da janela;
- o teste de ouro sem regravar (SC-007);
- testes da tela com Playwright e o Edge (marcador `ui`);
- `spdf-gui.exe` no teste do pacote (marcador `packaging`);
- contratos novos do import-linter e o teste de nenhum endereço externo em `web/`.

**Target Platform**: Windows 10/11 x64, com o WebView2 Runtime (vem no Windows 11 e nas
atualizações do 10). Telas a partir de 1366 × 768 a 150%.

**Project Type**: CLI com uma aplicação de janela (desktop) como segundo cliente, no mesmo pacote.

**Performance Goals**:
- SC-002: tela pronta em ≤ 2 s (≤ 4 s na primeira abertura depois de ligar); spike: 0,73 s;
- SC-004: "Parando…" em ≤ 1 s, fim com OCR em ≤ 5 s (012);
- SC-005: a janela responde em < 0,5 s durante a busca, também com milhares de linhas na lista;
- SC-013: página (e novo zoom) em ≤ 2 s.

**Constraints**:
- CLI idêntica (FR-001);
- mesmo resultado que a CLI com as mesmas escolhas (FR-003, FR-008);
- entrada somente leitura em todos os fluxos, incluindo ver a página (FR-021);
- nada pela rede, nem porta local (FR-031);
- nenhum texto técnico na tela (FR-028);
- nenhum texto menciona o terminal;
- uma execução por janela (FR-015).

**Scale/Scope**:
- **Novos:**
  - pacote `spdf.gui`, com 10 módulos: `__init__`, `__main__`, `app`, `api`, `runs`, `form`,
    `pages`, `store`, `records`, `winsys`;
  - `spdf/gui/web/`: `index.html`, 4 CSS e 7 JS, a partir do protótipo;
  - `search/requests.py` e `search/page_view.py`;
  - `cli/gui_cmd.py`;
  - `packaging/windows/spdf_gui_entry.py`.
- **Alterados:**
  - `cli/app.py` (`_prepare` usa `search/requests.py`);
  - `config/keys.py` e `config/values.py` (`run.workers`, `ValueKind.WORKERS`);
  - `matching` (`locate`), `extraction` (`render_view`, `char_boxes`), `discovery`
    (`table_from_rows`);
  - `search/__init__.py`, o preparo do `fill` (`run.workers`);
  - `freeze.py`, `scripts/build_exe.py`, `pyproject.toml`.
- **Testes:** cerca de 15 arquivos novos (unit, integration, ui, architecture, packaging).
- **Documentação:**
  - emenda 2.4.0 e ADR 0019;
  - ARQUITETURA, CLI, INSTALACAO, README, CHANGELOG e ROADMAP.

Não há itens `NEEDS CLARIFICATION`. Dois pontos só se confirmam medindo ou testando, e estão no
quickstart:
- a abertura num computador do escritório (item 9);
- o caminho da pasta solta na janela (R16, primeira tarefa da US1).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.4.0** (emenda `e05c1ee`).

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | A janela usa o mesmo `prepare_extract` (com o `InputGuard`) e os mesmos pipelines; o destino dentro da origem é recusado junto do campo, também com o padrão `Documentos\SearchPDF` (caso extremo da spec). A prévia abre o PDF só para leitura e não grava nada, nem cache de imagem. Os dados da janela ficam no perfil. Teste de hash da entrada em todos os fluxos da janela | ✅ | ✅ |
| **II. 100% local; cache apagável** | Página por `file://`, sem servidor nem porta; dados só pela ponte, dentro do processo; nenhum recurso de fora (teste). Histórico (com nomes) no perfil **local**, separado da configuração, apagável; registros com limite e "Apagar registros"; pasta do WebView2 sem conteúdo de documento, apagável pela janela | ✅ | ✅ |
| **III. Nada em silêncio** | O resumo da janela vem do mesmo `RunReport` e mostra cada não verificado com o motivo; "Pular" na nuvem lista os PDFs como não verificados; execução interrompida marcada; páginas que não conferem e linhas inválidas avisadas antes de extrair; erro inesperado sempre com o arquivo de detalhes | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | A janela é um extra (`spdf[gui]`); sem ele, `spdf gui` explica como instalar, e o resto funciona. O OCR continua desligado por padrão; o motor que falta é explicado só quando pedido | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Caixas de pasta e de arquivo do Windows, `os.startfile`, pasta Documentos pelo Windows (acompanha o OneDrive), tema e tamanho de texto do sistema, caminhos longos e OneDrive pelas funções de sempre; a pergunta da nuvem mostra a quantidade e os bytes antes de baixar | ✅ | ✅ |
| **VI. Verificado por teste** | Contratos novos do import-linter (`gui` como segundo cliente; `webview`, `PIL` e `clr` só no `gui`); teste de hash da entrada nos fluxos da janela; teste de ouro sem regravar; mesmo resultado que a CLI; nenhum endereço externo em `web/` | ✅ | ✅ |
| **VII. Simplicidade incremental** | Variação real: um segundo cliente previsto no roadmap desde a 012. Sem framework na tela, sem build, sem servidor; o processo de prévia existe por uma razão medida (PDFium não aceita duas threads). Dependências novas só no extra `gui` | ✅ | ✅ |
| **Interface: aplicação de console** | A constituição 2.4.0 admite, como componente opcional, a janela (`spdf gui`, SearchPDF): segundo cliente do `search`, com as mesmas funções, configuração e cache, e o mesmo resultado que o console. O plano segue isso à risca (`search/requests.py`, pipelines da 012) | ✅ (após a emenda) | ✅ |
| **Estilo: pipes and filters** | O pipeline não muda; a janela é mais um cliente do `search`, como a CLI. A prévia é uma composição nova no `search` (`page_view`: extração + comparação), sem um filtro importar outro | ✅ | ✅ |
| **Licença MIT** | pywebview e suas dependências: BSD, MIT, MIT-0, PSF; Pillow: MIT-CMU; DLLs do SDK do WebView2: licença da Microsoft de três cláusulas, no estilo BSD-3-Clause (conferida na ADR 0019; texto na pasta `licencas`). Nenhum copyleft. Playwright (Apache-2.0) só nos testes | ✅ | ✅ |
| **Dependências travadas** | Versões pelo `uv.lock` com hashes, dentro da quarentena; nome, autor, origem e licença conferidos na ADR 0019 (regra da ADR 0017) | ✅ | ✅ |
| **ADR / ARQUITETURA** | ADR 0019 (`docs/adr/0019-janela-pywebview.md`) antes do código; `docs/ARQUITETURA.md` com o `gui` nas §3, §4, §8, §9 e §11 | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | Comando `gui` e chave `run.workers` em inglês; textos da janela em português; 0.11.0 (MINOR); CHANGELOG, `docs/CLI.md`, `docs/INSTALACAO.md`, ROADMAP | ✅ | ✅ |

**Resultado:** a única restrição em conflito (a interface) foi resolvida pela emenda 2.4.0,
prevista pela spec e pelo roadmap. Nenhuma violação de princípio.

**Reconferência depois do desenho:** o desenho da Fase 1 confirmou três pontos:
- a janela não tem regra de busca própria: tudo passa por `search/requests.py` e pelos pipelines
  da 012;
- nada da janela grava na entrada nem fora do perfil e do destino;
- o processo de prévia lê só para leitura e não guarda imagem.

Sem mudança na tabela.

## Project Structure

### Documentation (this feature)

```text
specs/013-gui/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── bridge.md            # ponte tela ↔ Python: métodos, lotes de avisos, erros, prévia
│   ├── ui.md                # do protótipo para a janela, telas, teclado, textos, testes da tela
│   └── cli.md               # spdf gui, spdf-gui, run.workers e o que não muda
├── design/                  # esboços e protótipo aprovados (referência visual)
├── checklists/requirements.md
└── tasks.md                 # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                     # 0.11.0
├── gui/                            # NOVO: segundo cliente (só importa search e shared)
│   ├── __init__.py                 # main(): freeze_support, WebView2, janela; imports leves
│   ├── __main__.py                 # python -m spdf.gui
│   ├── app.py                      # único módulo que importa webview: janela, closing, drop
│   ├── api.py                      # GuiApi: os métodos da ponte (sem webview)
│   ├── runs.py                     # RunSession, GuiListener, lotes, perguntas, parar
│   ├── form.py                     # SearchForm → SearchRequest; códigos de erro por campo
│   ├── pages.py                    # processo de prévia (Pipe), JPEG com Pillow, pedidos stale
│   ├── store.py                    # janela.json e historico.json (atômico, tolerante)
│   ├── records.py                  # erros e logs: gravar, repetidos, 10 arquivos, 30 dias
│   ├── winsys.py                   # WebView2, Documentos, tema, tamanho de texto, MessageBox
│   └── web/                        # do protótipo: index.html, css/ (4), js/ (icones, textos,
│                                   # ponte, app, telas, acoes, lista)
├── search/
│   ├── requests.py                 # NOVO: SearchRequest, prepare_extract/find, SearchUsageError
│   ├── page_view.py                # NOVO: page_view() para o processo de prévia
│   ├── fill_pipeline.py            # run.workers quando -w não vem
│   └── __init__.py                 # exporta requests, page_view, plan_from_rows, save_find_list
├── matching/                       # locate(): trechos no texto original (todos os modos)
├── extraction/                     # render_view(), char_boxes(): só leitura
├── discovery/listing.py            # table_from_rows()
├── config/
│   ├── keys.py                     # run.workers
│   └── values.py                   # ValueKind.WORKERS
└── cli/
    ├── app.py                      # _prepare monta SearchRequest e chama prepare_*
    ├── gui_cmd.py                  # NOVO: spdf gui (localiza e abre spdf-gui; não importa gui)
    └── __init__.py                 # registra o comando gui

packaging/windows/
├── spdf_gui_entry.py               # NOVO: entrada do spdf-gui.exe
└── freeze.py                       # segundo Executable (base gui), ícones, web/, excludes

pyproject.toml                      # extra gui, [project.gui-scripts], grupo ui, marcador ui,
                                    # contratos novos do import-linter
scripts/build_exe.py                # teste rápido da janela (SPDF_GUI_SMOKE)
packaging/license-overrides.toml    # SDK do WebView2 (texto da licença na pasta licencas)

tests/
├── unit/gui/                       # test_api_*.py, test_runs.py, test_form.py, test_store.py,
│                                   # test_records.py, test_winsys.py, test_smoke_mode.py
├── unit/search/test_requests.py    # SearchRequest → options; códigos e mensagens
├── unit/matching/test_locate.py    # trechos nos 4 modos
├── unit/config/test_workers_key.py # run.workers: valores, -w por cima
├── integration/gui/                # test_run_session.py, test_same_as_cli.py,
│                                   # test_input_untouched.py, test_page_view.py, test_lists.py
├── integration/test_gui_cmd.py     # spdf gui
├── ui/                             # NOVO (marcador ui): Playwright + Edge + GuiApi real
├── architecture/
│   ├── test_import_contracts.py    # contratos novos
│   ├── test_gui_web_offline.py     # NOVO: nenhum endereço externo em web/
│   ├── test_gui_texts.py           # NOVO: todo código e FailureReason tem texto
│   └── test_packaging_rules.py     # freeze_support também no spdf.gui.main
├── golden/                         # sem regravar
└── packaging/                      # spdf-gui.exe no pacote e no modo de verificação

docs/adr/0019-janela-pywebview.md (NOVO), docs/adr/README.md, docs/ARQUITETURA.md, docs/CLI.md,
docs/INSTALACAO.md, README.md, CHANGELOG.md, docs/ROADMAP.md, .specify/memory/constitution.md
```

**Structure Decision**:
- **`spdf.gui` ao lado de `spdf.cli`:**
  - os dois só importam `search` e `shared`;
  - nenhum importa o outro;
  - o comando `spdf gui` só localiza e abre o programa da janela, sem importar `spdf.gui`.
- **O pywebview fica num módulo só (`gui/app.py`):** o resto do `gui` é testável sem janela, e
  a `GuiApi` é chamada direto nos testes e pelo Playwright.
- **A lógica comum desce para o `search`:**
  - a montagem das opções (`requests.py`);
  - a prévia (`page_view.py`), que compõe extração e comparação como os outros pipelines;
  - a lista em memória (`plan_from_rows`, `save_find_list`).

  O `gui` só guarda o que é da janela: histórico, tema, registros, sessão e ponte.
- **A tela vem do protótipo:** tokens, componentes e telas mudam de pasta, não de forma. Saem a
  simulação e os dados fictícios; entram a ponte, os textos e a lista virtual.
- **A ordem do trabalho:**
  1. emenda 2.4.0 (feita), ADR 0019 (feita) e a dependência travada;
  2. `search/requests.py` com o teste de ouro passando, e `run.workers`;
  3. o esqueleto da janela (abrir, tela do protótipo, ponte, modo de verificação), medido;
  4. US1 e US2 (o mínimo para entregar), com o teste com colegas da abertura;
  5. US3 e US4 juntas (lista, prévia, zoom), depois US5;
  6. US6, pacote, documentação e o teste com 5 colegas.

  Cada passo deixa a suíte verde.

## Complexity Tracking

| Violação | Por que é necessária | Alternativa mais simples recusada porque |
|---|---|---|
| ~~Restrição "Interface: aplicação de console com subcomandos" (constituição 2.3.0)~~ **Resolvida pela emenda 2.4.0 (`e05c1ee`)** | A spec (Clarifications de 2026-12-07) e o roadmap pedem uma janela para quem não usa o terminal | Não fazer a janela deixaria de fora o público da 013. A emenda veio antes do código, e a linha deixou de ser violação |
| Processo de prévia separado (mais um processo, além dos auxiliares da 012) | O pypdfium2 não é thread-safe (ADR 0009); com `-w 1` e na exportação, a execução usa o PDFium no processo da janela ao mesmo tempo que a prévia | Uma trava global exigiria tocar todo uso do PDFium dentro dos pipelines; desenhar na thread da chamada arriscaria derrubar a janela no meio de uma busca |
