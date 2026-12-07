# Implementation Plan: Extrair a partir da lista do `find` (`spdf extract --from-csv`)

**Branch**: `feat/010-extract-from-csv` (a partir de `main` em `bbb0643`) | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/010-extract-from-csv/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

O `spdf extract` ganha `--from-csv LISTA`. Em vez de varrer pastas, ele lê a lista do
`spdf find --csv` (possivelmente editada no Excel ou à mão), **reconfere** cada página listada e
gera os PDFs só com as que conferem, com as mesmas regras de nomes, `aproximados\`, relatório e
códigos de saída do `extract`.

- **Pipeline próprio** no `search` ([R1](research.md#r1-um-pipeline-próprio-com-outro-produtor)):
  lista → extração só das páginas pedidas → comparação → exportação + relatório. Exportação,
  relatório, OCR, cache e paralelismo são os de hoje.
- **Leitura em duas camadas** ([R2](research.md#r2-onde-a-lista-é-lida-produtor-no-discovery-regras-no-search)):
  o `discovery` lê o arquivo (UTF-8 ou Windows-1252, `;` ou `,`, colunas pelo nome); o `search`
  aplica as regras (modo e termo únicos, linhas inválidas, repetidas, "só arquivos").
- **Reconferência por página** ([R8](research.md#r8-reconferência-por-página)): no modo da lista;
  aproximada nas linhas `aproximado` (limiar = o menor entre o em vigor e o da linha); OCR forçado
  nas linhas com motor em `via_ocr`, com esse motor. Página que não confere não é extraída (código 3), com o motivo.
- **Mudança na 007** ([R12](research.md#r12-coluna-modo-na-lista-do-find)): a lista do `find`
  ganha a coluna `modo` no fim.
- **Trava com várias pastas** ([R10](research.md#r10-a-trava-da-entrada-com-várias-pastas)): a
  saída não pode ficar dentro da pasta de nenhum PDF listado.
- **Versão:** `0.7.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: nenhuma nova. A lista é lida com o `csv` da biblioteca padrão
([R3](research.md#r3-codificação-e-separador-da-lista))

**Storage**: nenhum novo. Lê a lista; grava o que o `extract` já grava (pasta da execução,
`relatorio.csv`, log, cache do OCR)

**Testing**: pytest. Unidade para o leitor, as regras da lista, o worker de páginas pedidas (motor
de OCR falso contando chamadas) e a trava; integração com `sample_tree` e `fuzzy_tree` (ida e
volta `find` → `extract --from-csv`); benchmark do SC-002 ([R14](research.md#r14-estratégia-de-testes))

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**: SC-002, 1.000 páginas listadas em ≤ 1 min, só as páginas pedidas são
abertas ([R7](research.md#r7-ler-só-as-páginas-pedidas))

**Constraints**:
- mesmas páginas do `extract` comum para a lista sem edição (SC-001);
- nada gravado nas pastas dos PDFs listados nem na lista (I);
- lista regravada pelo Excel em português lida sem ajuste (SC-004);
- listas da 0.6.0 (sem `modo`) aceitas.

**Scale/Scope**: 1 opção nova, 1 coluna nova na lista do `find`, 1 pipeline, 1 leitor, 1
generalização da trava

Não há itens `NEEDS CLARIFICATION`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | Sem `-i`, a "entrada" são as pastas dos PDFs listados: o `InputGuard` passa a proteger várias pastas, e a saída, o log e cada gravação são conferidos contra todas (R10). A lista é aberta só para leitura. A fixture de integridade cobre as pastas e a lista | ✅ | ✅ |
| **II. 100% local** | Nada sai da máquina. A lista contém nomes e caminhos; ela é só lida | ✅ | ✅ |
| **III. Nada em silêncio** | Linhas inválidas, páginas que não conferem, repetidas e ignoradas aparecem no resumo (com o número da linha); as que afetam o resultado também no `relatorio.csv` e no código 3. Nunca extrai às cegas | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | Nenhuma dependência nova. O OCR só roda nas páginas que a lista diz terem sido lidas por OCR, ou se o usuário ligar; motor ausente gera mensagem clara só nesse caso | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Lista do Excel em português (Windows-1252, `;`), caminhos longos (`to_extended`), maiúsculas ignoradas na comparação de caminhos, OneDrive (aviso, `--skip-cloud`) | ✅ | ✅ |
| **VI. Verificado por teste** | Import-linter sem contrato novo: leitor no `discovery`, regras no `search`, contratos no `shared` (o `discovery` não importa o `matching`). Integridade e equivalência com o `extract` | ✅ | ✅ |
| **VII. Simplicidade incremental** | Reaproveita exportação, relatório, OCR e paralelismo. Mudanças pequenas e locais: um leitor de páginas pedidas, um parâmetro no OCR, várias pastas na trava. Nada de índice ou abstração nova | ✅ | ✅ |
| **Licença MIT** | Nada novo | ✅ | ✅ |
| **Estilo arquitetural / ADR** | É mais uma composição de filtros no `search` (ARQUITETURA §6), sem decisão arquitetural nova. A §3 (o `discovery` também lê a lista) e a §6 (nova linha na tabela) são atualizadas | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | `--from-csv`; `0.7.0`, CHANGELOG, `docs/CLI.md`, README, ROADMAP e o contrato da lista da 007 | ✅ | ✅ |

**Resultado:** sem violações. Não há *Complexity Tracking*.

## Project Structure

### Documentation (this feature)

```text
specs/010-extract-from-csv/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-extract-from-csv.md   # opções, validações, mensagens, relatório, resumo, códigos
│   └── lista-csv-leitura.md      # coluna modo no find; o que o leitor aceita; linha à mão
├── checklists/requirements.md
└── tasks.md                      # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                     # 0.7.0
├── shared/
│   ├── contracts.py                # MatchMode.list_name; ListedPage, ListedFile, ListIssue(Kind),
│   │                               # UnconfirmedReason/Page; FileResult.unconfirmed/out_of_range;
│   │                               # ExtractOptions.from_csv/mode_source; RunReport.list_*; exit_code
│   └── guard.py                    # InputGuard com várias pastas protegidas
├── discovery/
│   └── listing.py                  # NOVO: read_list (codificação, separador, cabeçalho), stat_listed
├── extraction/
│   ├── pdf_text.py                 # + iter_listed_pages (só as páginas pedidas, total de páginas)
│   └── ocr/context.py              # page_texts(..., always=False)
├── search/
│   ├── list_plan.py                # NOVO: build_list_plan (regras R5, R6, R9), ListUsageError
│   ├── list_pipeline.py            # NOVO: run_extract_list
│   ├── worker.py                   # + process_listed; cache de FuzzyMatcher maior
│   └── __init__.py                 # exporta read/plan/run para a CLI
├── report/
│   ├── find_csv.py                 # coluna modo
│   ├── csv_report.py               # linhas de não confere / inválidas; caminho absoluto direto
│   └── console.py                  # bloco "Lista" no resumo; contagem de reconferidas
└── cli/app.py                      # --from-csv no extract; incompatibilidades; _prepare com a lista

tests/
├── unit/discovery/test_listing.py
├── unit/search/test_list_plan.py
├── unit/search/test_worker_listed.py
├── unit/shared/test_contracts_list.py
├── unit/shared/test_guard_many.py
├── unit/extraction/test_listed_pages.py
├── unit/report/test_find_report.py         # + coluna modo
├── unit/report/test_report_list.py         # relatório e resumo com a lista
├── integration/test_extract_from_csv.py
├── integration/test_find.py                # cabeçalho com 8 colunas
├── integration/test_interrupt.py           # + Ctrl+C com --from-csv
└── benchmark/test_throughput.py            # + from_csv

docs/CLI.md, docs/ARQUITETURA.md, README.md, CHANGELOG.md, docs/ROADMAP.md,
specs/007-find/contracts/lista-csv.md
```

**Structure Decision**:
- **Produtor no `discovery`, regras no `search`:** o `discovery` sabe de onde vêm os PDFs (pastas
  ou lista) e do OneDrive; as regras que precisam comparar termos (`matching.normalize`) ficam no
  `search`, o único que conhece todos os filtros (R2).
- **Pipeline separado, consumidores iguais:** `list_pipeline.py` monta a composição nova; o
  `Exporter`, o `write_csv` e o resumo recebem o mesmo `RunReport`, acrescido dos campos da lista
  (R1, R13).
- **Parar o OCR onde ninguém pediu:** a extração lê só as páginas pedidas (`iter_listed_pages`) e
  o OCR forçado é um parâmetro por página, sem mudar a regra do `extract` (R7).
- **A trava é a das pastas listadas, do começo ao fim:** a CLI valida a saída e o log com
  `InputGuard(*plan.folders)`, e o pipeline usa **a mesma** trava no `Exporter`, no preparo do
  OCR e no log. Nunca `InputGuard(options.input_dir)`, que com `--from-csv` é só a pasta da lista
  (R10, Princípio I).
- **Caminho completo como `relative_path`:** os PDFs listados não têm pasta de entrada comum; usar
  o caminho completo mantém ordenação, ` (2)` e nomes sem mudança (R11).

## Complexity Tracking

Sem violações da constituição.
