# Implementation Plan: Extrair páginas por termo (`spdf extract`)

**Branch**: `001-extract-pages` *(sem branch git)* | **Date**: 2026-11-24 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-extract-pages/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Entregar o subcomando `spdf extract`. Ele varre recursivamente uma pasta de entrada **somente leitura**, extrai o texto de cada página dos PDFs (sem OCR), compara com um termo (modo tolerante, `--exact` ou `--regex`) e grava, numa pasta de resultado única e nova fora da entrada, um PDF novo por PDF de origem (`<nome original>-<termo>.pdf`) contendo só as páginas encontradas, mais um `relatorio.csv`.

A abordagem técnica segue o estilo **pipeline** ([ARQUITETURA](../../docs/ARQUITETURA.md)):
- `discovery` produz os PDFs;
- `extraction` e `matching` rodam em **processos paralelos**, um PDF por tarefa;
- `export` e `report` consomem os resultados no processo principal, que é o único ponto de escrita e passa pela trava da entrada.

A biblioteca de PDF é o **pypdfium2**, que a pesquisa mediu em ~1.500 páginas/s por processo no Python 3.14.

## Technical Context

**Language/Version**: Python 3.14 (desenvolvimento); `requires-python >= 3.12` ([R1](research.md#r1-versão-do-python-e-compatibilidade-das-dependências))

**Primary Dependencies**: pypdfium2 5.15 (PDF), Typer 0.29 (CLI), Rich 15 (console). Desenvolvimento: pytest 9, import-linter 2.17, reportlab 5.1 (geração de PDFs de teste). Todas com licença compatível com MIT.

**Storage**: Nenhum banco de dados. Lê PDFs da entrada; grava PDFs e `relatorio.csv` na pasta da execução; `--log` opcional

**Testing**: pytest (unidade por filtro, integração ponta a ponta com teste de integridade por hash), import-linter (regras de arquitetura), benchmark não bloqueante ([R14](research.md#r14-estratégia-de-testes))

**Target Platform**: Windows 10/11, pastas locais e sincronizadas pelo OneDrive

**Project Type**: CLI (pacote Python único, layout `src/`)

**Performance Goals**: cerca de 10 mil PDFs / 1 milhão de páginas com texto em ≤ 30 min (SC-005). A medição indica ~1.500 páginas/s por processo, ou seja, alguns minutos com todos os núcleos

**Constraints**:
- Zero escrita na entrada (Princípio I).
- Processamento 100% local (II).
- Caminhos > 260 caracteres (V).
- Memória limitada por janela de tarefas em voo (`2 × workers`).
- PDFium não é thread-safe, então o paralelismo é só por processos.

**Scale/Scope**: ~10 mil PDFs, 100+ páginas cada, árvores de várias profundidades; 1 subcomando, 17 opções

Não há itens `NEEDS CLARIFICATION`: todos foram resolvidos no [research.md](research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.0**.

| Princípio / Restrição | Como o plano atende | Pré | Pós-design |
|---|---|---|---|
| **I. Entrada Somente Leitura** | `InputGuard` recusa saída e log dentro da entrada antes de começar ([R6](research.md#r6-trava-da-entrada-comparação-de-caminhos)); PDFs abertos com `rb`; toda escrita no `export` do processo principal, com reverificação por destino e criação exclusiva `xb` ([R10](research.md#r10-exportação-e-nomes)). O download do OneDrive não altera conteúdo | ✅ | ✅ |
| **II. Processamento 100% Local** | Sem rede no código do `spdf`; sem cache na 001 | ✅ | ✅ |
| **III. Nada se Perde em Silêncio** | `FileFailure` com motivo para cada caso ([R4](research.md#r4-classificação-de-falhas-por-arquivo)); páginas sem texto contadas; código `3` para qualquer não verificado ou interrupção ([data-model](data-model.md#runreport)) | ✅ | ✅ |
| **IV. Núcleo Enxuto, OCR Opcional** | Sem OCR na 001; nenhum programa externo; só dependências via pip | ✅ | ✅ |
| **V. Windows em Primeiro Lugar** | Forma `\\?\` para caminhos longos (testado com 340 caracteres) ([R3](research.md#r3-abertura-de-arquivos-unicode-e-caminhos-longos)); limpeza de aspas finais; `normcase`; OneDrive baixado por padrão com aviso e `--skip-cloud` ([R5](research.md#r5-arquivos-só-na-nuvem-onedrive)) | ✅ | ✅ ⚠️ ver nota 1 |
| **VI. Verificado por Teste** | Teste de integridade por hash em todos os cenários de integração; contratos do import-linter em `tests/architecture/` | ✅ | ✅ |
| **VII. Simplicidade Incremental** | Sem índice e sem cache; ports & adapters ausentes na 001 (só virão com o OCR); `Match` sem os campos de 002/003 | ✅ | ✅ |
| **Licença MIT / dependências compatíveis** | Todas as licenças conferidas ([R1](research.md#r1-versão-do-python-e-compatibilidade-das-dependências)) | ✅ | ✅ |
| **Estilo pipeline / ADRs** | Estrutura de módulos idêntica à ARQUITETURA §3; sem decisões novas que exijam ADR | ✅ | ✅ |
| **CLI em inglês, subcomandos** | `spdf extract` + opções em inglês; nomes gerados em português | ✅ | ✅ |
| **Commits e versionamento** | Conventional Commits em inglês; versão única em `src/spdf/__init__.py`; a 001 entrega a `0.1.0` com tag e CHANGELOG ([R15](research.md#r15-empacotamento-para-desenvolvimento)) | ✅ | ✅ |

**Nota 1:** a detecção de arquivos só na nuvem pelos atributos não pôde ser verificada com um arquivo realmente na nuvem durante a pesquisa. Ela é coberta por testes unitários com atributos simulados e pela validação manual **Q8** do [quickstart](quickstart.md). Não é violação, mas é um risco a acompanhar.

**Resultado:** nenhuma violação. *Complexity Tracking* não se aplica.

## Project Structure

### Documentation (this feature)

```text
specs/001-extract-pages/
├── spec.md
├── plan.md                    # este arquivo
├── research.md                # Fase 0
├── data-model.md              # Fase 1
├── quickstart.md              # Fase 1
├── contracts/
│   ├── cli-extract.md         # contrato da interface de linha de comando
│   └── relatorio-csv.md       # contrato do relatório
├── checklists/
│   └── requirements.md
└── tasks.md                   # Fase 2 (/speckit-tasks, ainda não criado)
```

### Source Code (repository root)

```text
pyproject.toml                 # hatchling; script "spdf"; extras [dev]; contratos do import-linter
scripts/
└── make_sample.py             # gera a massa de teste manual (quickstart)

src/spdf/
├── __init__.py                # __version__
├── __main__.py                # python -m spdf
├── cli/                       # ENTRADA: Typer app, subcomando extract, validação, códigos de saída
│   ├── __init__.py            #   expõe: main()
│   └── app.py
├── search/                    # PIPES / ORQUESTRADOR: monta o pipeline do extract, pool de processos
│   ├── __init__.py            #   expõe: run_extract(options) -> RunReport
│   ├── extract_pipeline.py
│   └── worker.py              #   função de nível de módulo executada nos processos
├── discovery/                 # PRODUTOR
│   ├── __init__.py            #   expõe: discover(options) -> Iterator[PdfFile]
│   ├── scanner.py             #   scandir iterativo, include/exclude, links
│   └── cloud.py               #   atributos do OneDrive
├── extraction/                # TRANSFORMADOR
│   ├── __init__.py            #   expõe: iter_page_texts(pdf_file) -> Iterator[PageText]
│   └── pdf_text.py            #   pypdfium2 + classificação de falhas
├── matching/                  # TESTADOR
│   ├── __init__.py            #   expõe: build_matcher(mode, target) -> Matcher
│   ├── normalize.py           #   NFKD, acentos, casefold, espaços; mapa de índices
│   └── matchers.py            #   Normalized / Exact / Regex
├── export/                    # CONSUMIDOR: PDFs
│   ├── __init__.py            #   expõe: Exporter
│   ├── naming.py              #   pasta da execução, <nome>-<termo>.pdf, --per-page, sufixos " (N)"
│   └── writer.py              #   import_pages + gravação exclusiva
├── report/                    # CONSUMIDOR: console + CSV
│   ├── __init__.py            #   expõe: ConsoleUI, write_csv(), build_run_report()
│   ├── console.py             #   Rich: aviso de nuvem, progresso, tabela dry-run, resumo
│   └── csv_report.py
└── shared/                    # CONTRATOS + TRAVA (não importa nenhum outro módulo)
    ├── __init__.py
    ├── contracts.py           #   dataclasses do data-model
    ├── guard.py               #   InputGuard
    └── paths.py               #   limpeza de aspas, forma \\?\, contenção

tests/
├── conftest.py                # fixtures: gerador de PDFs (reportlab), árvore de amostra, snapshot de integridade
├── unit/
│   ├── discovery/
│   ├── extraction/
│   ├── matching/
│   ├── export/
│   ├── report/
│   └── shared/
├── integration/               # spdf extract ponta a ponta + integridade em todos os cenários
├── architecture/              # executa lint-imports
└── benchmark/                 # páginas/s (não bloqueante)
```

**Structure Decision**: pacote Python único em `src/spdf/`, com **um subpacote por filtro do pipeline**, exatamente como em [ARQUITETURA §3 e §9](../../docs/ARQUITETURA.md#9-estrutura-de-pastas). Cada `__init__.py` define a API pública do módulo.

Os contratos do import-linter no `pyproject.toml` impõem a [§4](../../docs/ARQUITETURA.md#4-regras-de-dependência):
- **layers:** `cli` → `search` → (`discovery` | `extraction` | `matching` | `export` | `report`) → `shared`;
- **independence** entre os cinco filtros.

O `cli` importa apenas `search` e `shared`. Ele valida as opções, chama `search.run_extract(options)` e converte o `RunReport` em código de saída; erros de uso são impressos pelo próprio Typer/Click. O consumidor de console (`report.ConsoleUI`) é montado pelo `search`, como qualquer outro filtro, a partir de `options.verbosity`. Assim o `cli` não conhece Rich nem os filtros.

## Complexity Tracking

Não se aplica: o Constitution Check não tem violações.
