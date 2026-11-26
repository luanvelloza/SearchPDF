# Implementation Plan: OCR opcional com motores plugáveis e cache

**Branch**: `feat/002-ocr-cache` | **Date**: 2026-11-25 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-ocr-cache/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Adicionar `--ocr` ao `spdf extract`. As páginas sem texto ou com menos de 50 caracteres (e, com `--ocr-force`, as que são ≥ 80% imagem) são renderizadas e reconhecidas por um **motor de OCR plugável**. A página entra se o termo estiver no texto original ou no do OCR.

- **Motores:** são descobertos por entry points (`spdf.ocr_engines`). Há dois embutidos como extras opcionais: `windows` (**padrão**; ~2 MB, 0,2 s/página) e `rapidocr` (alternativa para escaneados difíceis; ~287 MB, 2,6 s/página).
- **Cache:** o texto reconhecido fica num SQLite no perfil local, com uma entrada por arquivo + página + motor, substituída quando o arquivo muda. Teto de 1 GiB, com descarte dos menos usados.
- **Arquitetura:** o estilo continua sendo pipeline; a etapa de extração passa a ter um **microkernel interno** para os motores (arquitetura híbrida, [ARQUITETURA](../../docs/ARQUITETURA.md)). Versão `0.3.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: núcleo sem mudança (pypdfium2, Typer, Rich). Extras novos: `rapidocr` (rapidocr 3.10 + onnxruntime 1.32) e `windows-ocr` (winrt-Windows.Media.Ocr e 4 pacotes winrt auxiliares) ([research R1, R2 e R11](research.md))

**Storage**: SQLite (biblioteca padrão) em `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3`, modo WAL, teto de 1 GiB ([R7](research.md#r7-cache))

**Testing**: pytest. Motor falso injetado nos testes unitários; os motores reais (windows na maioria e um teste com rapidocr) nos testes de integração; `SPDF_CACHE_DIR` isolado; integridade da entrada mantida ([R12](research.md#r12-estratégia-de-testes))

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**:
- SC-002: segunda passada ≥ 10× mais rápida na parte do OCR;
- SC-003: sem `--ocr`, ≤ 5% mais lento que a 0.2.0;
- medido: rapidocr ~2,6 s/página e windows ~0,2 s/página, por processo.

**Constraints**:
- processos com OCR limitados por motor (`max_workers`): sem limite no `windows`; 4 no `rapidocr` (~1,3 GB; SC-004);
- cache ≤ 1 GiB (SC-008);
- nada dentro da entrada (I);
- tudo local e offline: os modelos do rapidocr vêm no pacote (II).

**Scale/Scope**: até milhares de páginas escaneadas; 6 opções novas, 2 subcomandos novos e 1 contrato público (API de plugins v1)

Não há itens `NEEDS CLARIFICATION`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | O OCR só **lê** os PDFs (renderização em memória). O cache fica no perfil e `SPDF_CACHE_DIR` é validado pelo `InputGuard`. A fixture de integridade cobre todos os testes de OCR | ✅ | ✅ |
| **II. 100% local** | Os dois motores rodam offline: os modelos do rapidocr vêm no pacote e o motor do Windows é do sistema. Nenhum texto sai da máquina. O teste de aprovação só compartilha métricas | ✅ | ✅ |
| **III. Nada em silêncio** | Página com falha de OCR vira `OcrPageFailure` no resumo e no relatório, com código 3. Motor indisponível é recusado antes de começar, com instrução. Sem `--ocr`, o resumo sugere `--ocr` | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional e plugável** | Motores como extras opcionais, descobertos por entry points. Sem extra, o núcleo funciona como na 0.2.0. Nenhum programa externo | ✅ | ✅ |
| **V. Windows em primeiro lugar** | OCR nativo do Windows como alternativa, com instruções do idioma pt-BR; caminhos longos no cache (`normcase`, forma estendida) | ✅ | ✅ |
| **VI. Verificado por teste** | Integridade e import-linter mantidos. O pacote `extraction.ocr` fica dentro do filtro `extraction`, e o contrato do plugin em `shared` | ✅ | ✅ |
| **VII. Simplicidade incremental** | Dois motores com variação real justificam o microkernel. Tesseract, configuração permanente e índice ficam fora | ✅ | ✅ |
| **Licença MIT / dependências compatíveis** | Tudo permissivo, exceto `certifi` e `tqdm` (MPL-2.0), dependências **indiretas e não modificadas** do extra `rapidocr`: permitidas pela emenda 2.2.1. Ver a nota abaixo | ⚠️ → ✅ | ✅ |
| **Estilo arquitetural / ADR** | A mudança para "pipeline com microkernel na extração" exige um ADR novo (0011) e a atualização da ARQUITETURA. Está nas tarefas | ✅ | ✅ |
| **CLI em inglês / commits / SemVer** | Opções em inglês, `0.3.0`, CHANGELOG | ✅ | ✅ |

**Nota: MPL-2.0.**
- **O que a constituição diz:** "dependências copyleft (GPL, AGPL) NÃO PODEM", com MIT, BSD e Apache-2.0 como exemplos de compatíveis.
- **Por que não é violação:** a MPL-2.0 é um copyleft **fraco e por arquivo**. Ela só obriga a publicar modificações nos arquivos do próprio pacote, e usar `certifi` e `tqdm` sem modificação, como dependências, é compatível com distribuir o `spdf` sob MIT. Por isso o plano não trata o caso como violação.
- **Resolução:** com a aprovação do usuário, a constituição recebeu a **emenda 2.2.1 (PATCH)**: copyleft fraco por arquivo (ex.: MPL-2.0) é aceito em dependências indiretas e não modificadas; copyleft forte continua proibido.

**Resultado:** sem violações. *Complexity Tracking* abaixo registra o microkernel.

## Project Structure

### Documentation (this feature)

```text
specs/002-ocr-cache/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-ocr.md
│   ├── ocr-plugin-api.md
│   └── relatorio-csv-ocr.md
├── checklists/requirements.md
└── tasks.md                    # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml                      # extras rapidocr, windows-ocr, ocr; entry points spdf.ocr_engines
scripts/
├── make_sample.py                  # passa a incluir PDFs escaneados
└── ocr_approval.py                 # NOVO: teste de aprovação, só métricas

src/spdf/
├── shared/
│   ├── contracts.py                # campos novos (ExtractOptions, Match, FileResult, RunReport, ...)
│   └── ocr.py                      # NOVO: OCR_API_VERSION, PageImage, EngineStatus, OcrEngine, CacheStats
├── extraction/
│   ├── pdf_text.py                 # passa a produzir também o texto de OCR quando necessário
│   └── ocr/                        # NOVO: microkernel dentro do filtro de extração
│       ├── __init__.py             #   API: OcrContext, load_engine, engine_statuses, OcrCache
│       ├── context.py              #   OcrContext: decide se a página precisa de OCR, contadores, falhas
│       ├── registry.py             #   descoberta por entry points, versão da API, status
│       ├── render.py               #   página → PageImage; cobertura de imagem (--ocr-force)
│       ├── cache.py                #   SQLite: get/put/touch, teto e descarte, clear, stats
│       └── engines/
│           ├── rapidocr.py         #   RapidOcrEngine (imports pesados sob demanda)
│           └── windows.py          #   WindowsOcrEngine (winrt, pt-BR)
├── search/
│   ├── worker.py                   # OCR por página, cache, contadores, Match.via_ocr (o matching não muda)
│   ├── extract_pipeline.py         # limite de processos por motor (max_workers); teto do cache ao final
│   └── ocr_admin.py                # NOVO: ocr_status(), clear_ocr_cache(), validate_ocr()
├── report/
│   ├── console.py                  # linhas novas do resumo
│   └── csv_report.py               # coluna via_ocr; linhas de falha de OCR
└── cli/app.py                      # opções novas; subcomandos check-ocr e clear-cache

tests/
├── pdf_factory.py                  # make_scanned_pdf (texto → imagem → PDF)
├── unit/extraction/ocr/            # registry, render, cache, seleção de páginas
├── integration/test_extract_ocr.py # US1–US3 ponta a ponta (windows; 1 teste rapidocr)
└── benchmark/test_throughput.py    # + OCR e segunda passada

docs/ARQUITETURA.md, docs/CLI.md, docs/adr/0011-*.md, README.md, CHANGELOG.md, docs/ROADMAP.md
```

**Structure Decision**:
- **Motores dentro do filtro de extração:** o microkernel fica em `extraction/ocr/`, porque o OCR é uma forma de *obter texto*, o papel do filtro transformador.
- **Contrato do plugin em `shared`:** fica em `shared/ocr.py`, a camada mais baixa, para que terceiros dependam só dela.
- **Administração no orquestrador:** `check-ocr` e `clear-cache` passam pelo `search` (`ocr_admin.py`), mantendo o `cli` restrito a `search` e `shared`.
- **Camadas:** os contratos do import-linter não mudam.

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Microkernel (entry points) dentro da extração | Dois motores reais com dependências muito diferentes (287 MB × 2 MB) e o pedido explícito de plugins instaláveis à parte | Uma lista fixa no código obrigaria a instalar as dependências de todos os motores e impediria motores de terceiros |
| Cache em SQLite com teto e descarte | OCR é ~1.000× mais lento que ler a camada de texto; sem cache, cada busca refaria horas de trabalho (SC-002). O teto atende ao pedido do usuário (SC-008) | Arquivos soltos por PDF: fragmentado, sem atomicidade e difícil de limitar |
