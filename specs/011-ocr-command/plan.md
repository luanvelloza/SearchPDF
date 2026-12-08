# Implementation Plan: Comando `spdf ocr` (motores, cache e preenchimento do cache)

**Branch**: `feat/011-ocr-command` (a partir de `main` em `6f3fa56`) | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/011-ocr-command/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Os utilitários do OCR viram o comando `spdf ocr`, e o cache ganha duas capacidades novas.

- **`spdf ocr`** (era `check-ocr`): motores e uso do cache, agora com uma linha por motor
  ([R9](research.md#r9-spdf-ocr-uso-por-motor)).
- **`spdf ocr clear [--ocr-engine MOTOR]`** (era `clear-cache`): apaga tudo, como antes, ou só um
  motor, compactando o arquivo ([R10](research.md#r10-ocr-clear---ocr-engine),
  [R11](research.md#r11-ocr-clear-sem-opção)).
- **`spdf ocr fill`**: pipeline novo no `search`
  ([R1](research.md#r1-um-pipeline-próprio-para-o-fill)): levantamento sem OCR
  ([R2](research.md#r2-levantamento-sem-motor-e-sem-ocr)) → conferência do teto
  ([R5](research.md#r5-conferência-do-teto-90-do-teto)) → amostra de tempo
  ([R6](research.md#r6-amostra-de-tempo)) → preenchimento com o mesmo leitor e o mesmo
  `OcrContext` do `extract` ([R3](research.md#r3-o-preenchimento-usa-o-mesmo-leitor-do-extract)).
  O `--dry-run` para depois da amostra.
- **Nomes antigos saem** sem apelidos; o `--help` fica com `extract`, `find`, `config` e `ocr`
  ([R12](research.md#r12-cli)).
- **Versão:** `0.8.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: nenhuma nova (typer/Click, Rich, pypdfium2, `sqlite3` da biblioteca
padrão; motores pelos plugins de hoje)

**Storage**: o cache SQLite de hoje (`%LOCALAPPDATA%\spdf\ocr-cache.sqlite3`), **sem mudança de
esquema**: as consultas novas (por motor, páginas guardadas de um PDF) usam as colunas e a chave
que já existem

**Testing**: pytest. Unidade com o motor falso (`tests/fake_ocr.py`) contando chamadas;
integração com `python -m spdf` (cache preparado à mão para o `clear`; motor do Windows,
`needs_windows_ocr`, para o `fill`); benchmark do SC-002
([R15](research.md#r15-estratégia-de-testes))

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**: SC-002 (segundo `fill` ≤ 2 × `find` sem OCR, porque é só o levantamento);
SC-005a (amostra ≤ 1 min: no máximo 16 páginas, 2 por processo)

**Constraints**:
- o texto guardado pelo `fill` é exatamente o que o `extract`/`find` guardariam (FR-012);
- nada gravado fora do cache e do `--log` (Princípio I);
- nenhum OCR antes da conferência do teto; nenhum OCR além da amostra no `--dry-run`;
- `ocr clear` funciona com o cache aberto por outra execução (Windows não apaga arquivo aberto).

**Scale/Scope**: 1 grupo de comandos (3 subcomandos), 1 pipeline, 2 funções de worker, 5 métodos
novos e 2 alterados no cache, 2 comandos removidos, 1 ADR

Não há itens `NEEDS CLARIFICATION`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | O `fill` só abre os PDFs para leitura (o mesmo leitor do `extract`); grava só no cache, cuja pasta é conferida contra a entrada (`ocr_settings`), e no `--log`, validado como no `extract`. Teste de integridade (hash) no `fill` | ✅ | ✅ |
| **II. 100% local; cache apagável por comando** | Nada sai da máquina. O cache continua no perfil e apagável por comando (`spdf ocr clear`), agora também por motor e mesmo com o arquivo em uso | ✅ | ✅ |
| **III. Nada em silêncio** | PDFs não verificados e falhas de OCR no resumo (código 3); interrupção avisada; texto antigo que sai para caber o novo avisado antes; páginas deste `fill` descartadas no fim avisadas; compactação que não pôde ser feita avisada (código 1) | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | Nenhuma dependência nova. O `fill` é um comando de OCR: motor ausente → mensagem clara (a do `extract --ocr`). `spdf ocr` e `ocr clear` funcionam sem motor nenhum | ✅ | ✅ |
| **V. Windows em primeiro lugar** | OneDrive (aviso e `--skip-cloud`) e caminhos longos como no `extract`; arquivo aberto por outro processo no `ocr clear` (R11) | ✅ | ✅ |
| **VI. Verificado por teste** | Import-linter sem contrato novo: pipeline no `search`, cache no `extraction`, saída no `report`, contratos no `shared`. Integridade da entrada no `fill`. `FillOptions` × `ExtractOptions` conferido por teste | ✅ | ✅ |
| **VII. Simplicidade incremental** | Reaproveita descoberta, OCR, leitor de páginas pedidas (010), paralelismo e descarte. Sem mudança de esquema do cache; sem fila entre processos (progresso por PDF); amostra com o mesmo worker do preenchimento | ✅ | ✅ |
| **Licença MIT** | Nada novo | ✅ | ✅ |
| **Estilo arquitetural / ADR** | Mais um pipeline no `search` (ARQUITETURA §6). A reorganização da CLI é registrada na **ADR 0014**; as ADRs 0006, 0010, 0011 e 0012 ganham uma nota de atualização | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | `ocr`, `clear`, `fill`; `0.8.0`; CHANGELOG, `docs/CLI.md`, README, ARQUITETURA e ROADMAP na mesma entrega | ✅ | ✅ |

**Resultado:** sem violações. Não há *Complexity Tracking*.

## Project Structure

### Documentation (this feature)

```text
specs/011-ocr-command/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── cli-ocr.md         # spdf ocr, ocr clear, ocr fill: opções, mensagens, resumo, códigos
├── checklists/requirements.md
└── tasks.md               # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                     # 0.8.0
├── shared/
│   ├── contracts.py                # EngineUsage; CacheStats.engines; ClearResult; FillOptions;
│   │                               # SurveyResult, FillTask, FillFileResult, FillEstimate, FillReport
│   ├── ocr.py                      # docstrings: spdf ocr
│   └── formatting.py               # + format_duration
├── extraction/ocr/
│   ├── context.py                  # needs_ocr(page, text, settings) como função
│   └── cache.py                    # stored_pages, average_page_bytes, text_bytes, count_since,
│                                   # stats com motores, clear_engine, clear com arquivo em uso
├── search/
│   ├── fill_pipeline.py            # NOVO: run_fill, FillCapacityError, estimate_volume,
│   │                               # estimate_time, sample_tasks
│   ├── worker.py                   # + survey_file, fill_file
│   ├── ocr_admin.py                # ocr_status com motores; clear_ocr_cache(engine);
│   │                               # clearable_engine_names
│   ├── config_admin.py             # mensagem: spdf ocr clear
│   └── __init__.py                 # exporta run_fill e o que a CLI usa
├── report/
│   └── fill_console.py             # NOVO: estimativa, barra por página, resumo do fill
└── cli/
    ├── common.py                   # NOVO: validações comuns (saídas de app.py)
    ├── ocr_cmd.py                  # NOVO: ocr_app (status), clear, fill; opções recusadas
    ├── options.py                  # ajuda do --ocr-engine cita spdf ocr
    └── app.py                      # sem check-ocr/clear-cache; add_typer(ocr_app)

scripts/make_sample.py              # + --scanned N (pasta escaneados\, quickstart e benchmark)

tests/
├── unit/extraction/ocr/test_cache.py        # + motores, stored_pages, clear_engine, em uso
├── unit/extraction/test_ocr_pages.py        # needs_ocr como função
├── unit/search/test_ocr_admin.py            # status com motores, clear por motor, nomes
├── unit/search/test_worker_fill.py          # NOVO: survey_file, fill_file (motor falso)
├── unit/search/test_fill_pipeline.py        # NOVO: estimativas, teto, amostra, run_fill,
│                                            # --dry-run, Ctrl+C, segunda execução
├── unit/report/test_fill_console.py         # NOVO: linhas da estimativa e do resumo
├── unit/shared/test_formatting.py           # NOVO: format_duration
├── unit/shared/test_contracts_fill.py       # NOVO: FillOptions com os campos do ExtractOptions;
│                                            # FillReport.exit_code
├── integration/test_ocr_command.py          # NOVO (substitui test_check_ocr.py): ocr, clear,
│                                            # nomes antigos, opções recusadas no fill,
│                                            # fill com o motor do Windows
├── integration/test_root_cli.py             # --help com os quatro comandos
└── benchmark/test_throughput.py             # + fill sem nada a ler × find sem OCR

docs/CLI.md, docs/ARQUITETURA.md, docs/adr/0014-comando-ocr.md (NOVO; notas nas 0006, 0010,
0011, 0012), README.md, CHANGELOG.md, docs/ROADMAP.md
```

**Structure Decision**:
- **Pipeline no `search`, cache no `extraction`:** o `fill_pipeline.py` compõe filtros que já
  existem; as consultas novas ao SQLite ficam no `OcrCache`, o único que conhece o esquema (R2,
  R9, R10).
- **Um worker para a amostra e o preenchimento:** `fill_file` mede o tempo do OCR e devolve o
  que guardou; a amostra é só a primeira leva de tarefas (R6).
- **A regra de "precisa de OCR" é uma só:** a função `needs_ocr` é usada pelo `OcrContext` e pelo
  levantamento, para o `fill` ler exatamente as páginas que o `extract --ocr` leria (FR-012).
- **CLI fina:** `ocr_cmd.py` só monta opções, chama o `search` e mostra mensagens; as regras
  (teto, amostra, nomes aceitos no `clear`) ficam no `search`, para a futura interface gráfica.
- **Validações comuns num módulo só** (`cli/common.py`), para o `fill` não duplicar as do
  `extract` e do `find`.

## Complexity Tracking

Sem violações da constituição.
