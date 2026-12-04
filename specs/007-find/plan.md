# Implementation Plan: Modo pesquisa (`spdf find`)

**Branch**: `feat/007-find` (a partir de `feat/003-fuzzy-search`) | **Date**: 2026-12-04 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-find/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Novo subcomando `spdf find` (atalho `f`). Ele percorre os PDFs e mostra uma **tabela com uma linha por página** em que o termo aparece, com o caminho completo e a página. Com a busca aproximada ligada, também tipo e similaridade; as aproximadas ficam destacadas, e as páginas lidas por OCR ganham uma marca. Nenhum PDF é gerado.

- **Opcionais:**
  - `--csv ARQUIVO` grava a lista num formato estável, que a etapa 010 vai consumir. O CSV nunca fica dentro da entrada e nunca sobrescreve um arquivo existente.
  - `--files-only` lista só os PDFs, parando cada um na primeira página encontrada.
- **Reaproveitamento:** a descoberta, o worker, o OCR, o fuzzy, a configuração e o acumulador são os mesmos do `extract`. O que é comum sai do `extract_pipeline` para um módulo compartilhado, e só o consumidor final é novo (ARQUITETURA §6).
- **Mudanças em código existente:**
  - **Leitor de páginas:** passa a agrupar os textos por página, para o "só arquivos" não ler nem passar pelo OCR a página seguinte.
  - **Linha de comando:** as declarações de opções vão para aliases compartilhados com o `extract`.
- **Versão:** `0.6.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: nenhuma nova. A tabela usa a **Rich** 15, que já está instalada ([R4](research.md#r4-tabela-no-console))

**Storage**: só o CSV pedido, em UTF-8 com BOM e `;`, gravado com criação exclusiva ([R6](research.md#r6-csv-da-lista))

**Testing**: pytest. Unidade para o agrupamento por página, o `first_only` (com o motor falso, contando chamadas), o CSV e a tabela; integração com `sample_tree` e `fuzzy_tree`; um teste de equivalência `find` × `extract --dry-run` (SC-001); benchmark do `--files-only` ([R9](research.md#r9-estratégia-de-testes))

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**:
- SC-002: 1 milhão de páginas em ≤ 30 min, o mesmo trabalho do `extract` sem gravar PDFs (~2,6 min sem OCR);
- SC-003: `--files-only` ≥ 3× mais rápido quando o termo está no início dos PDFs;
- tabela com 10.000 linhas desenhada em ~2,5 s.

**Constraints**:
- mesmas páginas do `extract` (SC-001);
- nada gravado além do CSV, do log e do cache (I);
- formato do CSV estável para a 010;
- saída legível sem cor quando redirecionada.

**Scale/Scope**: 1 subcomando, 2 opções próprias, 1 formato de arquivo, 1 refatoração de opções no CLI e 1 no pipeline

Não há itens `NEEDS CLARIFICATION`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | O `find` só lê. O CSV é validado antes de começar com a mesma regra do `--log` e de novo antes da gravação (`check_write_target`), com criação exclusiva. A fixture de integridade fica em todos os testes novos | ✅ | ✅ |
| **II. 100% local** | Nada sai da máquina. O CSV contém nomes e caminhos (dados pessoais) e fica onde o usuário pediu, fora da entrada, como os PDFs do `extract` | ✅ | ✅ |
| **III. Nada em silêncio** | Arquivos e páginas não verificados aparecem no resumo **e** no CSV (coluna `situacao`). As aproximadas são identificadas pela coluna Tipo e pela cor. Na interrupção, o resultado parcial é mostrado e gravado. Os códigos de saída são os mesmos | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | Nenhuma dependência nova. OCR e fuzzy seguem desligados por padrão, pela configuração | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Caminhos longos (`to_extended`); CSV para o Excel em português; links clicáveis no Windows Terminal | ✅ | ✅ |
| **VI. Verificado por teste** | O import-linter não muda: `find_pipeline` no `search`; tabela e CSV no `report`; `candidates` passa para o `shared`. Integridade da entrada e equivalência com o `extract` | ✅ | ✅ |
| **VII. Simplicidade incremental** | Reaproveita os filtros. As duas refatorações (opções do CLI e auxiliares do pipeline) evitam duplicar código hoje e não criam abstração nova. A 010 fica fora | ✅ | ✅ |
| **Licença MIT** | Nada novo | ✅ | ✅ |
| **Estilo arquitetural / ADR** | É o "pipeline por subcomando" já previsto (ARQUITETURA §6, ADR 0006). Não há decisão arquitetural nova; o formato da lista é um contrato documentado | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | `find`, `--csv`, `--files-only`; `0.6.0`, CHANGELOG, `docs/CLI.md`, README e ROADMAP | ✅ | ✅ |

**Resultado:** sem violações. Não há *Complexity Tracking*.

## Project Structure

### Documentation (this feature)

```text
specs/007-find/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-find.md            # opções, validação, console, códigos
│   └── lista-csv.md           # formato estável da lista (consumido pela 010)
├── checklists/requirements.md
└── tasks.md                   # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                     # 0.6.0
├── shared/
│   ├── contracts.py                # FindOptions; RunReport.files_only, .csv_path
│   ├── paths.py                    # + candidates() (movido de export/naming.py)
│   └── guard.py                    # + validate_file_target (CSV e log)
├── extraction/pdf_text.py          # + iter_page_groups; iter_page_texts vira envoltório
├── export/naming.py                # reexporta candidates do shared
├── search/
│   ├── pipeline_common.py          # NOVO: log, processamento paralelo, OCR, teto do cache, regras do fuzzy
│   ├── extract_pipeline.py         # usa pipeline_common (mesmo comportamento)
│   ├── find_pipeline.py            # NOVO: run_find
│   └── worker.py                   # por página (iter_page_groups); first_only
├── report/
│   ├── console.py                  # find_table, find_summary, contagem ao vivo no progresso
│   ├── csv_common.py               # NOVO: dialeto dos CSVs do spdf + lista de não verificados (R6a)
│   ├── csv_report.py               # usa csv_common (relatorio.csv inalterado)
│   └── find_csv.py                 # NOVO: write_find_csv
└── cli/
    ├── options.py                  # NOVO: aliases Annotated das opções comuns
    └── app.py                      # extract usa options.py; novo comando find

tests/
├── unit/extraction/test_page_groups.py
├── unit/search/test_worker_first_only.py
├── unit/report/test_find_report.py         # tabela e CSV
├── unit/shared/test_contracts_find.py      # campos em comum FindOptions × ExtractOptions
├── integration/test_find.py
└── benchmark/test_throughput.py            # + --files-only

docs/CLI.md, docs/ARQUITETURA.md, README.md, CHANGELOG.md, docs/ROADMAP.md
```

**Structure Decision**:
- **Pipeline próprio no `search`:** o `find` é um pipeline do orquestrador, como o `extract`. Ele reaproveita as mesmas funções, agora em `pipeline_common.py` ([R1](research.md#r1-pipeline-próprio-reaproveitando-os-filtros)).
- **Saída no `report`:** a tabela e o CSV ficam no consumidor `report`. Os dois CSVs compartilham só o dialeto e a regra dos não verificados (`csv_common.py`); cada um monta as suas colunas, porque são contratos diferentes ([R6a](research.md#r6a-o-que-o-csv-do-find-compartilha-com-o-relatoriocsv)). O `candidates()` desce para o `shared`, porque o `report` e o `export` são filtros independentes e os dois precisam da regra " (2)".
- **"Parar na primeira":** é implementado no worker, sobre o novo agrupamento por página da extração ([R3](research.md#r3-só-arquivos-sem-ler-a-página-seguinte)). O comparador não muda. A frase da ARQUITETURA §6 que atribuía isso ao `matching` é corrigida: quem controla a leitura é o "cano" entre a extração e a comparação.
- **Linha de comando sem duplicação:** as opções comuns vivem em `cli/options.py`, e o `extract` passa a usá-las sem mudar de comportamento ([R7](research.md#r7-linha-de-comando-sem-duplicar-o-extract)).
