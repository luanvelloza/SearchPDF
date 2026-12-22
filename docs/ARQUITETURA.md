# SearchPDF — Arquitetura

> Documento vivo. Decisões individuais estão registradas em [`adr/`](adr/).
> Referência conceitual: *Fundamentos da Arquitetura de Software* (Richards & Ford).

---

## 1. Características arquiteturais

O livro recomenda escolher **poucas** características e priorizá-las. As do `spdf`:

| # | Característica | O que significa aqui | Como é garantida |
|---|---|---|---|
| 1 | **Integridade** | A entrada é intocável e nenhum resultado ou falha se perde em silêncio | Trava da entrada, teste de hash, código de saída `3`, relatório |
| 2 | **Desempenho** | ~10 mil PDFs / ~1 milhão de páginas numa máquina de escritório | Paralelismo por PDF, extração de texto rápida, benchmark |
| 3 | **Extensibilidade** | Novos motores de OCR, modos de busca e subcomandos sem mexer no que existe | Pipeline com filtros independentes, OCR plugável |

**O que explicitamente não é prioridade** (e por isso não justifica complexidade):

| Característica | Por quê |
|---|---|
| Escalabilidade | Um usuário, uma máquina, uma execução por vez |
| Disponibilidade | É um comando que roda e termina, não um serviço |
| Elasticidade, interoperabilidade | Sem rede, sem integrações |

---

## 2. Estilo: pipeline (pipes and filters)

O `spdf` é um **pipeline** implantado como **um único programa** (monolito). Os dados fluem numa direção só, passando por filtros independentes:

```
Descobrir PDFs  →  Extrair texto  →  Comparar termo  →  Exportar páginas / Relatar
  (produtor)       (transformador)      (testador)          (consumidores)
```

**Por que não monolito modular?** O monolito modular particiona **por domínio**, e faz sentido quando há vários domínios de negócio (ex.: Folha, Ponto, Férias). O `spdf` tem **um único domínio** (encontrar um termo em PDFs e extrair páginas), então a partição natural é **por etapa de processamento**, ou seja, um pipeline. Ver [ADR 0001](adr/0001-estilo-pipeline.md).

**Microkernel dentro da extração (desde a 0.3.0).** O filtro de extração contém um pequeno **microkernel**, o que torna a arquitetura **híbrida**, no sentido do livro:
- **o núcleo** decide quais páginas precisam de OCR, renderiza a página e guarda o texto em cache;
- **os plugins** (motores de OCR) só transformam uma imagem em texto. São descobertos por *entry points* (`spdf.ocr_engines`) e implementam a API pública de `spdf/shared/ocr.py`.

É o único lugar com variação real (Princípio VII): dois motores com dependências muito diferentes, mais motores de terceiros. Ver [ADR 0011](adr/0011-ocr-plugins-windows-padrao.md).

---

## 3. Filtros e módulos

| Módulo | Papel no pipeline | Responsabilidade | Entrada → Saída |
|---|---|---|---|
| `discovery` | Produtor | Varre pastas: recursão, include/exclude, links, arquivos só na nuvem. No `extract --from-csv` (010), lê a lista do `find` (`listing.py`: codificação, separador e colunas tolerantes) | opções de origem (`ExtractOptions`) → `PdfFile`s; lista → `ListTable` |
| `extraction` | Transformador | Texto de cada página; com OCR, o microkernel `extraction/ocr` (registro de motores, renderização, `OcrContext` e a regra `needs_ocr`, cache SQLite). Desde a 011, o `OcrCache` também responde às consultas do `spdf ocr`: páginas guardadas de um PDF (sem tocar o uso), uso por motor, média por página, apagar um motor e compactar | `PdfFile` → `PageText`s (camada e, quando preciso, OCR) |
| `matching` | Testador | Normalização (uma vez por página, `NormalizedText`), exato, regex e busca aproximada (`matching/fuzzy.py`, 003, [ADR 0013](adr/0013-algoritmo-da-busca-aproximada.md)). O worker roda exato antes de aproximado | `PageText` + modo e termo → `Match`es |
| `export` | Consumidor | Monta os PDFs novos, nomes, nunca sobrescreve | `Match`es → `ExportResult`s |
| `report` | Consumidor | Dividido em **dados** e **apresentação** (012). Dados: o acumulador do resumo (`accumulator.py`), o `relatorio.csv` (extract) e a lista CSV (find); os dois CSVs compartilham só o dialeto e a regra dos não verificados (`csv_common.py`). Apresentação no terminal: resumo e tabela (`console.py`), estimativa e resumo do `spdf ocr fill` (`fill_console.py`) e o `ConsoleListener` (`console_listener.py`), que traduz cada aviso de uma execução na chamada de sempre | resultados → `RunReport`; avisos → terminal |
| `search` | Pipes / orquestrador | Monta o pipeline de cada subcomando, conecta os filtros e paraleliza. Contém também as **regras de configuração** (`search/config_admin.py`): prioridade, OCR ligado ou não, validações do `spdf config`; e as **regras da lista** do `extract --from-csv` (`search/list_plan.py`): linhas válidas, termo e modo únicos, repetidas; e as do OCR (`search/ocr_admin.py`, `search/fill_pipeline.py`): motores aceitos no `ocr clear`, teto e amostra do `ocr fill` | — |
| `config` | Serviço (fora do pipeline) | Chaves declaradas, conversão e validação de valores, leitura tolerante e gravação atômica do `config.toml` (009, [ADR 0012](adr/0012-configuracao-permanente.md)) | `config.toml` → valores e avisos |
| `cli` | Entrada | Subcomandos e opções, códigos de saída. Cria o `ConsoleListener` e o passa aos pipelines (012). Só apresentação: as regras ficam no `search`, para que a janela use as mesmas funções | — |
| `gui` | Entrada | A janela **SearchPDF** (013, [ADR 0019](adr/0019-janela-pywebview.md)), opcional: segundo cliente do `search`, ao lado do `cli`. A `GuiApi` (`api.py`) é a ponte entre a tela (`web/`: HTML, CSS e JavaScript, sem build) e o `search`. Formulário → `SearchRequest` (`form.py`), uma execução por vez numa thread (`runs.py`), lista (`lists.py`), prévia das páginas num processo próprio (`pages.py`), dados da janela (`store.py`, `records.py`) e o que se pergunta ao Windows (`winsys.py`). Só o `app.py` importa o pywebview | — |
| `shared` | — | Contratos (os dados que passam pelos pipes), a **API pública de plugins de OCR** (`shared/ocr.py`), os **avisos de uma execução e o ouvinte** (`shared/events.py`, 012, [§7](#7-fluxo-de-execução-e-paralelismo)), formatação, a trava da entrada (`InputGuard`) a edição da instalação (`shared/edition.py`, [§11](#11-distribuição)), **onde ficam os dados** de cada forma (`shared/places.py`), a **proteção dos dados pessoais** (`shared/protection.py` e `shared/cipher.py`, [§12](#12-dados-pessoais-guardados)) e os endereços públicos (`shared/links.py`) | — |

Cada módulo é um pacote Python com uma **API pública** (o que o `__init__.py` exporta). Todo o resto é interno e não pode ser importado de fora.

---

## 4. Regras de dependência

```mermaid
flowchart TD
    cli --> search
    gui --> search
    search --> discovery
    search --> extraction
    search --> matching
    search --> export
    search --> report
    search --> config
    config --> shared
    discovery --> shared
    extraction --> shared
    matching --> shared
    export --> shared
    report --> shared
    cli --> shared
    gui --> shared
    search --> shared
```

Versão em texto (o preview padrão do VS Code não renderiza Mermaid sem extensão):

```
            cli     gui      ← NÃO se importam entre si
              └──┬──┘
               search  (orquestrador / pipes)
     ┌─────┬─────┼──────┬────────┬────────┐
discovery extraction matching export report  config   ← NÃO se importam entre si
     └─────┴─────┼──────┴────────┴────────┘
               shared  (contratos + InputGuard)
```

**Regras** (verificadas por teste, ver §8):
1. Filtros (`discovery`, `extraction`, `matching`, `export`, `report`) e o `config` **não importam uns aos outros**. Os filtros não sabem que a configuração existe: recebem valores prontos no `ExtractOptions`.
2. Só o `search` conhece todos os filtros e o `config`.
3. Só os dois clientes, `cli` e `gui`, conhecem o `search`, e um não importa o outro: o comando `spdf gui` só abre o programa da janela, em outro processo. Nenhum filtro importa `cli`, `gui` ou `search`. O `gui` importa só o `search` e o `shared`, e `webview`, `PIL` e `clr` só aparecem nele (013). Além do `search` e do `shared`, o `cli` importa só o `spdf.report.console_listener` (o terminal como ouvinte, 012).
4. `shared` não importa nenhum outro módulo do projeto.
5. O `search`, o `shared`, o `config` e os filtros **não dependem do terminal**: não importam `spdf.report.console`, `spdf.report.fill_console`, `spdf.report.console_listener` nem o `rich` (012). A janela roda os pipelines sem puxar o terminal.

---

## 5. Contratos (o que passa pelos pipes)

Objetos imutáveis (dataclasses `frozen`) definidos em `shared`:

| Contrato | Representa | Campos principais |
|---|---|---|
| `PdfFile` | Um PDF descoberto | caminho absoluto, caminho relativo à entrada, tamanho, data de modificação, estado (ok / só na nuvem) |
| `PageText` | O texto de uma página | `PdfFile`, número da página, texto (pode ser vazio), origem do texto (camada / OCR) |
| `Match` | Uma página que contém o termo | número da página, trecho encontrado; tipo (exato/aproximado) e similaridade a partir da 003 |
| `FileFailure` | Um arquivo que não pôde ser verificado | `PdfFile`, motivo |
| `ExportResult` | Um PDF gerado | arquivo de origem, páginas, caminho gerado |
| `RunReport` | O resultado da execução | contagens, matches, falhas, resultados de exportação, interrompido? |

Definição completa, campo a campo, da 001: [specs/001-extract-pages/data-model.md](../specs/001-extract-pages/data-model.md).

Os filtros conversam **só** por esses contratos. Isso é o que permite trocar ou acrescentar filtros sem efeito colateral.

---

## 6. Um pipeline por subcomando

Os mesmos filtros, compostos de formas diferentes:

| Subcomando | Pipeline | Etapa |
|---|---|---|
| `extract` | discovery → extraction → matching → **export + report** | 001 |
| `find` | discovery → extraction → matching → **report** | 007 |
| `extract --from-csv` | **lista** (discovery) → extraction **das páginas listadas** → matching → **export + report** | 010 |
| `ocr fill` | discovery → **levantamento** (extraction sem OCR) → teto → **amostra** → extraction **com OCR nas páginas que precisam** → *(texto guardado no cache)* → report | 011 |
| `index` | discovery → extraction → *(gravação no índice)* | 006 |

No `find --files-only`, a leitura de cada PDF **para na primeira página encontrada**. Quem decide parar é o "cano" entre a extração e a comparação (o worker), não o `matching`: o comparador só responde "esta página tem o termo?". Para isso, a extração entrega **uma página por vez** (`iter_page_groups`), e o worker fecha o leitor logo depois dela, sem ler nem passar pelo OCR a página seguinte.

O encanamento comum aos pipelines (log, descoberta, preparo do OCR, processamento paralelo, teto do cache, regras do fuzzy) fica em `search/pipeline_common.py`. Assim o `extract` e o `find` encontram exatamente as mesmas páginas.

No `extract --from-csv`, só o produtor e a tarefa do worker mudam: no lugar da varredura, a lista do `find` (`search/list_plan.py` agrupa as linhas por PDF); no worker, `process_listed` lê **só as páginas listadas** (`iter_listed_pages`) e reconfere o termo em cada uma, com o OCR forçado nas lidas por OCR na lista, **pelo mesmo motor** (`via_ocr` traz o nome do motor), e a busca aproximada nas `aproximado`. O exportador, o relatório e o resumo são os do `extract`. Como não há pasta de entrada, a trava (`InputGuard`) protege **a pasta de cada PDF listado**, da validação da CLI à última gravação.

No `spdf ocr fill`, não há `matching` nem `export`: o produto é o próprio cache do OCR. O levantamento usa a função `needs_ocr`, a mesma regra do `OcrContext`, sem carregar o motor; o preenchimento usa o leitor de páginas pedidas (`iter_listed_pages`) com um `OcrContext` forçado nessas páginas. Assim o texto guardado é exatamente o que o `extract --ocr` guardaria. A amostra de tempo é a primeira leva das mesmas tarefas ([ADR 0014](adr/0014-comando-ocr.md)).

Esta tabela é a demonstração concreta da escolha do estilo: **um modo novo não altera nenhum filtro existente**, só monta uma composição nova no `search`.

---

## 7. Fluxo de execução e paralelismo

```
cli: valida opções ──► InputGuard: recusa se saída ⊂ entrada (antes de tudo)
        │
search: discovery produz a lista de PdfFile (rápido, só metadados)
        │
        ├──► [processo worker 1] PdfFile → extraction → matching → Matches | FileFailure
        ├──► [processo worker 2] ...
        └──► [processo worker N] ...
        │
processo principal: recebe resultados conforme chegam ──► report (progresso)
        │
        ao final (ou após Ctrl+C), em ordem de caminho de origem:
        ├──► export  (grava PDFs: único ponto de escrita, passa pelo InputGuard)
        └──► report  (resumo, relatorio.csv)
```

Decisões:
- **Unidade de paralelismo = um PDF.** Cada worker abre um PDF, extrai e compara, e devolve só os `Match`es e falhas (dados pequenos).
- **Exportação no processo principal, no fim e em ordem.** Toda escrita passa por um único lugar, o que centraliza a trava da entrada e evita gravações concorrentes. Os resultados são exportados depois do processamento, em ordem de caminho de origem, para que a numeração ` (2)` dos nomes repetidos seja sempre a mesma. Exportar só as páginas encontradas é barato perto de ler 1 milhão de páginas.
- **Falha isolada.** Uma exceção num PDF vira um `FileFailure` e o lote continua (Princípio III).
- **Ctrl+C.** Vira um pedido de parada, o mesmo do botão de uma janela (ver abaixo). Com OCR, os PDFs em andamento param depois da página atual; o resultado do que terminou é gravado, e o resumo sai marcado como interrompido. No Windows, o console manda o Ctrl+C a todos os seus processos: os processos auxiliares nascem sem recebê-lo (`WorkerPool`, em `spdf.search.worker_pool`), para que nenhum morra dele enquanto ainda está abrindo; eles param pelo pedido de parada.

### Avisos, ouvinte e cancelamento (012, [ADR 0018](adr/0018-eventos-e-cancelamento.md))

Os pipelines não escrevem no terminal. Cada um recebe um **ouvinte** (`RunListener`: `notify(aviso)` e `ask(pergunta) -> bool`) e um **controle** (`RunControl`), e conta o que acontece por **avisos**, em ordem, na thread da execução:

```
run_started → [cloud_files_found → pergunta] → processing_started
  → (page_progress* → file_finished)* → [stopping] → processing_finished → run_finished
```

- **Quem ouve:** a CLI passa o `ConsoleListener` (`report`), que faz as mesmas chamadas de antes ao `ConsoleUI` / `FillConsole`; a saída fica idêntica. A janela passa o dela (abaixo). Sem ouvinte, nada é mostrado.
- **Andamento por página:** só com OCR. Os processos põem `(arquivo, página, lidas, total)` num `multiprocessing.Queue` (no máximo um a cada 0,25 s, mais o da última página); o laço principal espera com `wait(timeout=0.1)` e esvazia a fila a cada volta. Com um processo só, o andamento vai direto ao emissor.
- **Parar:** `control.cancel()`, de qualquer thread, ou o Ctrl+C. O laço principal liga o pedido a um `multiprocessing.Event` (entregue com a fila pelo `initargs` do pool), não manda tarefas novas e cancela as que não começaram. Com OCR, cada processo confere o pedido depois de cada página e devolve o PDF como interrompido, sem páginas encontradas (nenhum PDF parcial). As páginas já lidas ficam no cache do OCR, e a execução seguinte só lê o resto. Sem OCR, o arquivo atual termina.
- **Perguntas:** antes de baixar da nuvem e antes do OCR restante do `fill`. "Não" vale como `--skip-cloud` / `--dry-run`. A CLI responde "sim".
- **Ouvinte com erro:** para a execução como uma interrupção; o resultado é gravado e o pipeline levanta `ListenerError` (a CLI mostra a mensagem e sai com o código 3).
- **JSON:** todo aviso vai e volta pelo JSON (`event_to_json` / `event_from_json`), garantido por teste.

### A janela (013, [ADR 0019](adr/0019-janela-pywebview.md))

```
tela (web/, WebView2) ──start_run──► GuiApi ──► RunSession: thread ──► run_extract / run_find / run_fill…
        ▲                                             │ avisos (JSON), em lotes
        └───────────── next_events (espera longa) ◄───┘
```

- **Sem servidor e sem porta:** a tela abre por `file://` e fala com o Python pela ponte do pywebview. Formatos em [contracts/bridge.md](../specs/013-gui/contracts/bridge.md).
- **Uma execução por vez em cada janela**, numa thread; "Parar" é o `control.cancel()`. Várias janelas e a linha de comando funcionam ao mesmo tempo.
- **Erros são códigos:** a ponte devolve `{"error": {"code", "field", "params"}}`, e todo texto fica em `web/js/textos.js`, em português simples. Um teste confere que nenhum código fica sem texto.
- **Prévia das páginas:** o pypdfium2 não é thread-safe e a busca pode estar rodando, então um **processo próprio** desenha as páginas (`search/page_view.py`), uma por vez, e o pedido mais novo passa na frente. A imagem vai em memória; nada é gravado em disco.
- **Cache do OCR entre execuções:** cada execução da janela tem a sua thread, e a conexão do SQLite é de uma thread só. Ao terminar, a execução solta as conexões (`bind_local_run(None)`).
- **Abertura rápida:** a janela abre antes de carregar o `search`, que vem por trás. `SPDF_GUI_SMOKE=<arquivo>` abre escondida, grava os tempos e as opções do WebView2 e fecha.
- **WebView2 quieto (014, R9):** o pywebview 6.2.1 não oferece as opções, então o `app.py` troca o controle do WebView2 por uma classe derivada que cria o ambiente com `IsCustomCrashReportingEnabled` (sem relatórios de falha à Microsoft) e, antes da primeira página, desliga `IsReputationCheckingRequired` (SmartScreen), `IsGeneralAutofillEnabled` e `IsPasswordAutosaveEnabled`. Se a troca falhar, a janela abre como antes e o teste do executável reprova a versão.
- **Links públicos (014):** a tela pede `open_link("privacy" | "project")`; só o Python (`shared/links.py`) conhece os endereços, abertos no navegador por `os.startfile`. Nenhum endereço entra em `web/`.

---

## 8. Fitness functions (regras verificadas automaticamente)

| Regra | Como é verificada | Onde |
|---|---|---|
| Filtros não se importam entre si; camadas de dependência da §4 | Contratos do **import-linter** (`pyproject.toml`), rodados como teste | `tests/architecture/` |
| A entrada é intocável | Teste de integração: hash de todos os arquivos e listagem da árvore **antes e depois** de executar, em cenários normais, com falhas e com `--dry-run` | `tests/integration/` |
| Saída dentro da entrada é recusada | Testes com grafias variadas (`..`, maiúsculas, barra final) | `tests/integration/` |
| O `search` não depende do terminal (012) | Contrato `forbidden` do import-linter: `search`, `shared`, `config` e filtros não importam `report.console`, `report.fill_console`, `report.console_listener` nem `rich` | `tests/architecture/` |
| Os avisos só usam a biblioteca padrão e os contratos (012) | Teste com AST de `spdf/shared/events.py` | `tests/architecture/test_events_module.py` |
| `cli` e `gui` independentes; a janela só usa `search` e `shared`; as bibliotecas da janela só no `gui` (013) | Contratos do import-linter | `tests/architecture/` |
| Todo código de erro e todo motivo de falha tem texto na tela, sem falar do terminal (013) | Teste que lê os códigos do `gui` e do contrato da ponte | `tests/architecture/test_gui_texts.py` |
| A janela não busca nada na internet (013, Princípio II) | Teste que procura endereços nos arquivos de `web/`; na janela real, tudo o que a página pede é `file:`, `data:` ou `blob:` (014) | `tests/architecture/`, `tests/packaging/test_exe.py` |
| O programa não tem código de rede, e nenhum texto promete mais do que ele garante (014, FR-022) | Teste com AST de `src/spdf` (nenhuma biblioteca de rede) e busca da frase na janela, nos guias, no CHANGELOG e nos textos da Store | `tests/architecture/test_public_promises.py` |
| Nenhum documento real, planilha, banco de dados ou `.env` no repositório público (014, FR-028) | Teste com `git ls-files` e com o `.gitignore` | `tests/architecture/test_public_repository.py` |
| Nada legível no que o programa guarda (014, SC-002) | Busca do termo, das palavras das páginas, dos nomes dos PDFs e das pastas em UTF-8, UTF-16 e cp1252 em tudo o que é guardado (fora os registros), também na pasta do WebView2 da janela real | `tests/integration/test_nothing_readable.py`, `tests/packaging/test_exe.py` |
| WebView2 quieto (014) | A janela gerada informa as quatro opções; o processo do WebView2 tem `--edge-webview-disable-crash-reporting=1` | `tests/packaging/test_exe.py` |
| Manifesto do pacote da Store (014) | Um aplicativo, alias `spdf.exe` de console, só `runFullTrust`, `pt-BR`, imagens existentes | `tests/architecture/test_msix_manifest.py` |
| A janela e a CLI dão o mesmo resultado (013) | Mesmas opções, mesmos PDFs e mesmo relatório | `tests/integration/gui/test_same_as_cli.py` |
| Saída da CLI idêntica à 0.9.0 (012) | Teste de ouro: 31 casos gravados antes da refatoração; o resumo montado só com os avisos bate com o relatório | `tests/golden/` |
| Desempenho | Benchmark de páginas/segundo sobre um conjunto de PDFs sintéticos; acompanhado, não bloqueante | `tests/benchmark/` |

Uma funcionalidade só está pronta com as duas primeiras passando (Princípio VI).

---

## 9. Estrutura de pastas

```
searchPdf/
├── pyproject.toml           (projeto, dependências, script "spdf", contratos do import-linter)
├── uv.lock                  (versões exatas e hashes de todas as dependências)
├── src/
│   └── spdf/
│       ├── __main__.py
│       ├── cli/             (options.py: opções comuns; common.py: validações comuns; config_cmd.py: subcomando config; ocr_cmd.py: subcomando ocr; gui_cmd.py: abre a janela)
│       ├── gui/             (app: janela; api: ponte; form, runs, lists, pages, store, records, winsys)
│       │   └── web/         (index.html, css/, js/: a tela, sem build)
│       ├── search/          (requests: validação das opções; page_view: página desenhada; extract_pipeline, find_pipeline, list_pipeline, fill_pipeline, pipeline_common; config_admin.py: regras de configuração; list_plan.py: regras da lista; ocr_admin.py: situação e limpeza do OCR)
│       ├── config/          (keys, values, store, resolve, toml_writer)
│       ├── discovery/       (scanner; listing.py: leitura da lista do find)
│       ├── extraction/
│       │   └── ocr/         (microkernel: registry, render, context, cache; engines/windows, engines/rapidocr)
│       ├── matching/
│       ├── export/
│       ├── report/          (dados: accumulator, csv_report, find_csv; terminal: console, fill_console, console_listener)
│       └── shared/          (contracts, events: avisos e ouvinte; ocr: API dos motores; places: pastas dos dados; protection e cipher: proteção dos dados; links: endereços públicos)
├── tests/
│   ├── unit/                (um diretório por módulo)
│   ├── integration/         (PDFs de teste gerados nos fixtures)
│   ├── architecture/        (import-linter)
│   ├── ui/                  (a tela no Edge, com a busca de verdade; marcador ui)
│   ├── golden/              (saída da CLI gravada com a 0.9.0; ver 012)
│   ├── benchmark/
│   └── packaging/           (scripts do PATH; pacote do executável e pacote de teste da Store, marcador packaging)
├── scripts/                 (build_exe, build_msix, check_installed_app, update_deps, audit_deps, licenses, amostras)
├── packaging/               (windows/: freeze.py, instalar.cmd, remover.cmd, spdf-path.ps1, LEIA-ME.txt; msix/: manifesto e identidade da Store; icon/: ícones; exceções e licenças)
├── docs/                    (guias, ADRs e o site da política: _config.yml, index.md, privacidade.md)
└── specs/
```

---

## 10. Stack

| Necessidade | Escolha | Observação |
|---|---|---|
| Linguagem | Python 3.14 | Desenvolvimento em `.venv`, criado pelo uv a partir do `uv.lock` ([ADR 0017](adr/0017-dependencias-travadas.md)) |
| CLI | Typer | Subcomandos e `--help` automáticos |
| Saída no console | Rich | Progresso, tabelas, resumo |
| Ler texto e montar PDFs | pypdfium2 | PDFium (motor do Chrome); lê texto, copia páginas para documento novo e renderiza para OCR. Licença compatível com MIT ([ADR 0009](adr/0009-licenca-mit-e-pypdfium2.md)). Não é thread-safe: paralelismo só por processos |
| Busca aproximada (003) | RapidFuzz ≥ 3.14 (MIT) | Implementado em C++; dependência obrigatória, importada só com `--fuzzy` ([ADR 0013](adr/0013-algoritmo-da-busca-aproximada.md)) |
| OCR (002) | OCR do Windows (padrão) e RapidOCR (alternativa), como plugins opcionais | Extras `spdf[windows-ocr]` (~2 MB) e `spdf[rapidocr]` (~287 MB); Tesseract descartado ([ADR 0011](adr/0011-ocr-plugins-windows-padrao.md)) |
| Cache de OCR | SQLite (biblioteca padrão) | Modo WAL, teto de 1 GiB (configurável em `ocr.cache_max`), `ocr-texto.sqlite3` na pasta da forma de instalação (§11), criptografado (§12) |
| Proteção dos dados (014) | DPAPI e AES-256-GCM do Windows (CNG), por `ctypes` | Sem dependência nova ([ADR 0021](adr/0021-protecao-dos-dados-guardados.md)) |
| Pacote da Store (014) | `makeappx` e `makepri` do NuGet `Microsoft.Windows.SDK.BuildTools`, baixados com a impressão digital conferida | Só para gerar o pacote; não vão no programa ([ADR 0020](adr/0020-pacote-e-dados-na-store.md)) |
| Configuração (009) | `tomllib` (biblioteca padrão) + gravador TOML próprio | `config.toml`, sem dados pessoais; separado do cache, que tem dados pessoais ([ADR 0012](adr/0012-configuracao-permanente.md)) |
| Janela (013) | pywebview (BSD) + WebView2, pythonnet, Pillow | Extra opcional `spdf[gui]`; o WebView2 Runtime já vem no Windows 11 ([ADR 0019](adr/0019-janela-pywebview.md)) |
| Testes | pytest; Playwright com o Edge instalado para a tela | |
| Regras de arquitetura | import-linter | |

**Licença do projeto:** MIT. Toda dependência precisa ter licença compatível (constituição, "Restrições de Arquitetura e Tecnologia").

**Python:** desenvolvido e testado no 3.14 (`requires-python >= 3.14`). Todas as dependências, inclusive as de OCR, têm wheels para o 3.14. As versões ficam travadas no `uv.lock`, com hashes, e as faixas testadas no `pyproject.toml` ([ADR 0017](adr/0017-dependencias-travadas.md)).

---

## 11. Distribuição

Desde a 0.9.0 (etapa 005); a Store desde a 1.0.0 (014). Decisões nas ADRs
[0015](adr/0015-empacotamento-e-distribuicao.md), [0016](adr/0016-lugar-dos-dados-e-msix.md),
[0017](adr/0017-dependencias-travadas.md) e [0020](adr/0020-pacote-e-dados-na-store.md); guia em
[INSTALACAO.md](INSTALACAO.md).

**Formas de instalação:**

| Forma | Como | Motores de OCR |
|---|---|---|
| Pelo Python | `uv tool install` a partir de uma tag do GitHub; o uv instala o Python 3.14 se faltar | Os extras escolhidos (`windows-ocr`, `rapidocr`, `ocr`) e plugins de terceiros; a janela, com o extra `gui` |
| Executável | `spdf-X.Y.Z-windows-x64.zip`: pasta do cx_Freeze + `instalar.cmd`/`remover.cmd`; `spdf.exe` e `spdf-gui.exe` na mesma pasta, com o mesmo `lib\` | Só o `windows` |
| Microsoft Store (014) | MSIX gerado por `scripts/build_msix.py` a partir da mesma pasta do executável: `spdf-gui.exe` no menu Iniciar e `spdf.exe` como alias de console; só `runFullTrust` | Só o `windows` |
| Desenvolvimento | `uv sync --locked --all-extras` (`.venv`) | Todos |

**Edição:** o executável traz `spdf/shared/edition.json` (`{"name": "executável", "engines":
["windows"]}`; no pacote da Store, `"Microsoft Store"`), lido por `spdf.shared.current_edition()`. Sem o arquivo, a edição é `None` e
nada muda. Com ele:
- `discover_engines()` (microkernel do OCR) só vê os motores da edição;
- `spdf --version` diz `(executável)` ou `(Microsoft Store)`;
- o `spdf ocr` e a mensagem de motor desconhecido apontam o guia para os outros motores.

A edição fica no `shared`, sem importar nada do projeto; os testes a simulam com
`SPDF_EDITION_FILE`.

**Processos no executável:** `spdf.cli.main()` e `spdf.gui.main()` chamam
`multiprocessing.freeze_support()` antes de tudo, para os processos da busca e da prévia funcionarem
no `spdf.exe` e no `spdf-gui.exe`. Um teste de arquitetura confere.

**Pacote:** gerado só por `scripts/build_exe.py`, a partir do `uv.lock`, num ambiente novo
(`build/exe-env`):
1. cx_Freeze (`packaging/windows/freeze.py`);
2. `edition.json`;
3. licenças (`scripts/licenses.py --bundle`);
4. teste rápido do `spdf.exe` e da janela, que abre escondida;
5. `.zip` e `.sha256`.

O `instalar.cmd` copia o programa para `%LOCALAPPDATA%\Programs\spdf` e edita o PATH do usuário
(`packaging/windows/spdf-path.ps1`). Nada é descompactado no Temp.

**Pacote da Store:** gerado só por `scripts/build_msix.py`, a partir do programa do
`build_exe.py`:
1. o manifesto (`packaging/msix/AppxManifest.xml`) com a identidade (`identity.toml` da conta da
   Store, ou a de teste `SearchPDF.Teste`) e a versão `X.Y.Z.0`;
2. `edition.json` da Store e as imagens com o `resources.pri` (`makepri`);
3. o `.msix` (`makeappx`). O pacote de envio (`--store`) só sai de uma tag e é assinado pela Store;
   o de teste se instala a partir da pasta, no modo de desenvolvedor.

`scripts/check_installed_app.py` abre e fecha o app instalado pelos dois caminhos (menu Iniciar e
`spdf gui`), quantas vezes for pedido.

**Lugar dos dados:** um lugar só no código, `spdf.shared.places`, decide as três pastas, nesta
ordem:
1. as variáveis dos testes (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`, `SPDF_GUI_DIR`);
2. o app da Store (o `edition.json` diz "Microsoft Store" **e** o Windows informa a família do
   pacote): `%LOCALAPPDATA%\Packages\<família>\LocalState\spdf\`, apagada pelo Windows ao
   desinstalar;
3. as outras formas, que dividem as mesmas pastas: `%APPDATA%\spdf\config.toml` e
   `%LOCALAPPDATA%\spdf\` (texto do OCR e `janela\`).

A janela guarda em `janela\`: preferências (`janela.json`), histórico (`historico.dat`,
criptografado), registros técnicos (`erros\` e `logs\`, no máximo 10 de cada e por 30 dias) e os
dados do WebView2. Tudo pode ser apagado pela própria janela. Nada fica na pasta do programa.

---

## 12. Dados pessoais guardados

Desde a 1.0.0 (014, [ADR 0021](adr/0021-protecao-dos-dados-guardados.md)). Dois dados pessoais
ficam no computador: o texto lido das páginas escaneadas, com o PDF de onde veio, e o histórico da
janela. Os dois são protegidos com a conta do Windows, em todas as formas de instalação.

| Peça | O que faz |
|---|---|
| `shared/protection.py` | DPAPI (`CryptProtectData`) no escopo da conta, por `ctypes`: sem senha e sem chave para guardar. Outra conta ou outro computador não abrem; um dado alterado é recusado |
| `shared/cipher.py` | AES-256-GCM do Windows (CNG). A DPAPI custa ~0,3 ms por chamada, então protege só um segredo, e cada página é cifrada com uma chave tirada dele. O contexto (a chave da linha) entra na autenticação: um texto movido de linha é recusado |
| `extraction/ocr/cache.py` | `ocr-texto.sqlite3`: o segredo protegido numa tabela do próprio banco; o texto cifrado; o caminho do PDF e o par tamanho e data viram `HMAC-SHA256` com o segredo. Se o segredo não abrir, o banco é recriado vazio |
| `extraction/ocr/legacy.py` | Apaga o `ocr-cache.sqlite3` legível das versões até a 0.11.0 na primeira execução, com um aviso único |
| `gui/store.py` | `historico.dat`, protegido num bloco só; o `historico.json` antigo é convertido e apagado |

**Regras:**
- **Sem proteção, não grava:** se o Windows não conseguir proteger, nada é guardado; o que não abre
  conta como inexistente, e a busca lê de novo, sem mensagem técnica.
- **Por escolha:** guardar o texto lido depende de `ocr.keep_text` (`ask`, `yes`, `no`); a pergunta
  vem antes da primeira leitura, no terminal e na janela, e sem ninguém para responder não guarda. O
  `search` decide (`keep_text` nas opções); o `OcrContext` só não chama o `_store`.
- **Ficam legíveis:** as preferências, sem dado pessoal, e os registros, que existem para a pessoa
  ler. Os registros de erro nunca levam o texto das páginas.
