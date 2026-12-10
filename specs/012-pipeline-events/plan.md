# Implementation Plan: Eventos e cancelamento nos pipelines

**Branch**: `feat/012-pipeline-events` (a partir de `main` em `2e670ef`) | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/012-pipeline-events/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Os quatro pipelines longos (`extract`, `find`, `extract --from-csv`, `ocr fill`) deixam de
escrever no terminal. Eles passam a mandar **avisos** a um **ouvinte**, aceitam um **pedido de
parada** e fazem duas **perguntas**. Para o usuário da linha de comando, nada muda além de um
Ctrl+C mais rápido com OCR.

- **Avisos e ouvinte:**
  - um módulo novo, `spdf/shared/events.py`, com os avisos (dataclasses), as perguntas, o
    protocolo do ouvinte, o `RunControl` e a conversão para JSON;
  - os pipelines recebem `listener` e `control` como parâmetros
  ([R1](research.md#r1-onde-ficam-os-avisos-e-o-ouvinte),
  [R2](research.md#r2-forma-dos-avisos-e-conversão-para-json),
  [R3](research.md#r3-quais-avisos-existem)).
- **Terminal como ouvinte:** um adaptador (`ConsoleListener`) traduz cada aviso nas chamadas de
  hoje ao `ConsoleUI`/`FillConsole`, que não mudam por dentro. O `RunAccumulator` sai do módulo
  do console ([R4](research.md#r4-o-terminal-como-ouvinte)).
- **Parar depois da página:**
  - o pedido chega aos processos por um `multiprocessing.Event`;
  - eles conferem o pedido antes de cada página com OCR;
  - o Ctrl+C vira o mesmo pedido;
  - o PDF parado no meio fica como interrompido, e o OCR já feito fica guardado
  ([R5](research.md#r5-pedido-de-cancelamento-runcontrol),
  [R6](research.md#r6-parar-depois-da-página-em-andamento),
  [R8](research.md#r8-o-aviso-parando)).
- **Andamento por página:** com OCR, por uma fila entre processos, limitado a 4 por segundo por
  processo ([R7](research.md#r7-andamento-por-página)).
- **Perguntas:** baixar da nuvem (4 comandos) e continuar o OCR (`fill`). "Não" vale como
  `--skip-cloud` / `--dry-run`; a CLI responde "sim"
  ([R9](research.md#r9-perguntas-de-confirmação)).
- **Erro no ouvinte:** vira uma interrupção, com a causa no log e numa mensagem
  ([R10](research.md#r10-erro-no-ouvinte)).
- **Provas:**
  - teste de ouro gravado da 0.9.0 **antes** do código
    ([R11](research.md#r11-saída-idêntica-teste-de-ouro));
  - contrato novo do import-linter ([R12](research.md#r12-regras-de-arquitetura));
  - benchmark ([R14](research.md#r14-desempenho)).
- **Governança:** ADR 0018; versão **0.10.0**
  ([R15](research.md#r15-versão-adr-e-documentação)).

## Technical Context

**Language/Version**: Python 3.14 (sem mudança).

**Primary Dependencies**: nenhuma nova. Só a biblioteca padrão: `dataclasses`, `typing`,
`json`, `threading`, `multiprocessing`, `concurrent.futures`. O Rich continua só na apresentação.

**Storage**: sem mudança. O cache do OCR já guarda por página; nenhum arquivo novo (FR-005).

**Testing**: pytest, como hoje, mais:
- teste de ouro (`tests/golden/`), com ≥ 30 casos gravados da 0.9.0;
- `RecordingListener` para a ordem dos avisos, o cancelamento, as perguntas e o erro no ouvinte;
- ida e volta pelo JSON de todos os tipos;
- contrato novo do import-linter;
- o benchmark existente, antes e depois.

**Target Platform**: Windows 10/11 x64 (processos criados por *spawn*).

**Project Type**: CLI, com uma interface interna (biblioteca) para a futura janela (013).

**Performance Goals**:
- SC-005a: com o motor do Windows, aviso "parando" em ≤ 1 s e fim em ≤ 5 s depois do pedido;
- SC-007: benchmark no máximo 5% mais lento que a 0.9.0.

**Constraints**:
- saída da CLI idêntica, byte a byte, em todos os modos (FR-006);
- nenhuma opção nova (FR-007);
- avisos entregues na thread da execução, em ordem (FR-003);
- nenhum processo sobrando, nem no cancelamento, nem no erro do ouvinte (FR-010, FR-017);
- entrada somente leitura em todas as situações (FR-019).

**Scale/Scope**:
- **Novos:** 2 módulos (`shared/events.py`, `report/console_listener.py`), mais 1 movido
  (`report/accumulator.py`);
- **Alterados:** 6 módulos do `search` (os 4 pipelines, `pipeline_common`, `worker`), mais
  `extraction/pdf_text.py` (parâmetro `on_total`), `report/__init__.py`, os comandos da CLI e
  `shared/contracts.py` (`FillReport.declined`);
- **Testes:** 31 casos de ouro e 9 arquivos de teste novos;
- **Documentação:** 1 ADR.

Não há itens `NEEDS CLARIFICATION`. O que só se confirma medindo (tempo para parar com o motor do
Windows, custo do andamento) está no quickstart (itens 5 a 7).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.3.0**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | Nada novo grava na entrada. O teste de hash da entrada roda também com cancelamento, "não" nas perguntas e ouvinte com erro (FR-019) | ✅ | ✅ |
| **II. 100% local; cache apagável** | Os avisos ficam no processo; nenhum arquivo novo; nada sai da máquina. O OCR guardado de um PDF parado no meio é o mesmo cache de hoje, apagável pelo `spdf ocr clear` | ✅ | ✅ |
| **III. Nada em silêncio** | PDF parado no meio aparece como **interrompido**, nunca "sem resultado", e sem PDF parcial (FR-010b). "Não" na nuvem lista os PDFs como pulados, igual ao `--skip-cloud`. Erro no ouvinte: código 3, log e mensagem | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | Nenhuma dependência nova; sem OCR, a conferência fica entre arquivos e não há andamento por página | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Objetos de sincronização passados pelo `initargs` (o jeito que funciona com *spawn*); Ctrl+C tratado só no processo principal, como hoje; pergunta da nuvem com a contagem e os bytes que o Princípio V exige mostrar | ✅ | ✅ |
| **VI. Verificado por teste** | Contrato novo do import-linter: `search`, `shared` e filtros não importam o terminal nem o Rich (FR-018). Teste de ouro como prova do FR-006. Teste de que `shared/events.py` só usa a biblioteca padrão | ✅ | ✅ |
| **VII. Simplicidade incremental** | A abstração (ouvinte) tem **variação real**: o terminal, o ouvinte dos testes e a janela da 013 (já planejada no roadmap). Sem barramento, sem threads extras, sem opção `--events json` (só o teste da conversão). O código que desenha no terminal não é reescrito | ✅ | ✅ |
| **Estilo: pipes and filters** | O pipeline continua o mesmo; muda só o destino da apresentação, que já era o último filtro (`report`). Registrado na ADR 0018 | ✅ | ✅ |
| **Licença MIT** | Nenhuma dependência nova | ✅ | ✅ |
| **ADR / ARQUITETURA** | ADR 0018; `docs/ARQUITETURA.md` com os avisos, o ouvinte e a regra nova de fitness function | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | Nenhuma opção nova; 0.10.0 (MINOR: o Ctrl+C muda de comportamento, de forma compatível); CHANGELOG, `docs/CLI.md` (Ctrl+C por página), ROADMAP | ✅ | ✅ |

**Resultado:** nenhuma violação; *Complexity Tracking* vazio.

**Reconferência depois do desenho:** o desenho da Fase 1 confirmou dois pontos:
- os avisos reaproveitam os registros de `contracts.py`, então não há uma segunda versão dos
  resultados;
- o Ctrl+C continua só no processo principal, então não há um tratamento novo de sinais nos
  processos.

Sem mudança na tabela.

## Project Structure

### Documentation (this feature)

```text
specs/012-pipeline-events/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── events.md           # avisos, perguntas, cancelamento, ordem, JSON: interface para a 013
│   └── cli-unchanged.md    # o que não muda na CLI, o Ctrl+C mais rápido e os casos de ouro
├── checklists/requirements.md
└── tasks.md                # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                     # 0.10.0
├── shared/
│   ├── events.py                   # NOVO: Event (13 tipos), Question (2), Phase, StopReason,
│   │                               # RunListener, NullListener, RunControl, ListenerError,
│   │                               # event_to_json / event_from_json
│   ├── contracts.py                # FillReport.declined
│   └── __init__.py                 # exporta os nomes de events
├── extraction/
│   └── pdf_text.py                 # iter_page_groups(..., on_total=None)
├── search/
│   ├── pipeline_common.py          # EventEmitter; files_to_process com a pergunta da nuvem;
│   │                               # run_tasks com Event/Queue, wait com timeout, Ctrl+C →
│   │                               # cancel; process_all emitindo avisos
│   ├── worker.py                   # init_worker(cancel_event, progress_queue); conferência e
│   │                               # andamento por página em process_file, process_listed,
│   │                               # fill_file
│   ├── extract_pipeline.py         # run_extract(options, listener=None, control=None)
│   ├── find_pipeline.py            # run_find(...)
│   ├── list_pipeline.py            # run_extract_list(...)
│   └── fill_pipeline.py            # run_fill(...); pergunta do OCR; avisos de estimativa
├── report/
│   ├── accumulator.py              # NOVO (movido de console.py): RunAccumulator
│   ├── console_listener.py         # NOVO: ConsoleListener (aviso → ConsoleUI/FillConsole)
│   ├── console.py                  # sem o RunAccumulator; o resto igual
│   └── __init__.py                 # não importa mais console nem fill_console
└── cli/
    ├── app.py                      # extract e find passam o ConsoleListener; ListenerError
    └── ocr_cmd.py                  # fill passa o ConsoleListener

pyproject.toml                      # contrato novo do import-linter (R12); versão via __init__

tests/
├── golden/                         # NOVO: casos e referência da 0.9.0 (R11)
│   ├── cases.py
│   ├── normalize.py                # pasta temporária, datas, tempos, nome da pasta de resultado
│   ├── record.py                   # grava a referência (uma vez, com a 0.9.0)
│   ├── expected/<caso>/{stdout,stderr,code,files,report.csv,find.csv,log}.txt
│   └── test_golden.py
├── listeners.py                    # NOVO: RecordingListener (respostas e cancelamento programados)
├── unit/shared/test_events_json.py         # NOVO: ida e volta de todos os tipos
├── unit/shared/test_run_control.py         # NOVO: primeiro pedido vale; seguro entre threads
├── unit/report/test_console_listener.py    # NOVO: cada aviso → a chamada certa
├── unit/search/test_event_emitter.py       # NOVO: erro do ouvinte, stopping uma vez, atrasados
├── integration/test_events_order.py        # NOVO: ordem do contrato nos 4 comandos; sem ouvinte
├── integration/test_cancel.py              # NOVO: parada por página, sem parcial, retomada, -w 1 e -w 2
├── integration/test_confirmations.py       # NOVO: "não" = --skip-cloud / --dry-run; sem pergunta
├── integration/test_listener_error.py      # NOVO: código 3, log, nada sobrando, entrada intacta
├── integration/test_interrupt.py           # sem mudança nas mensagens esperadas
├── architecture/test_import_contracts.py   # roda o lint-imports, agora com o contrato novo
├── architecture/test_events_module.py      # NOVO: events só com a biblioteca padrão
└── benchmark/test_throughput.py            # assinatura nova do process_file

docs/adr/0018-eventos-e-cancelamento.md (NOVO), docs/adr/README.md, docs/ARQUITETURA.md,
docs/CLI.md, CHANGELOG.md, docs/ROADMAP.md
```

**Structure Decision**:
- **Os tipos da interface ficam no `shared`:** a janela (013) importa `spdf.shared` e
  `spdf.search`, nunca a CLI nem o terminal. É o mesmo lugar dos motores de OCR (`shared/ocr.py`).
- **O terminal vira um adaptador, não uma reescrita:** `ConsoleUI` e `FillConsole` continuam
  desenhando como hoje. O `ConsoleListener` só decide qual método chamar para cada aviso. O
  risco da saída idêntica fica num módulo pequeno, coberto pelo teste de ouro.
- **O `report` se divide em dados e apresentação:** acumulador e CSV, que o `search` usa, contra
  terminal (`console`, `fill_console`, `console_listener`), que só a CLI usa. O
  `report/__init__.py` deixa de importar a apresentação, e o import-linter impede a volta.
- **A extração continua sem saber de avisos:** ela só ganha um parâmetro para informar o total de
  páginas. A conferência e o andamento ficam no `worker`, que já orquestra a leitura de cada PDF.
- **A ordem do trabalho:** primeiro o teste de ouro, gravado com o código da 0.9.0. Depois:
  1. a mudança mecânica (acumulador, avisos, adaptador), com o ouro passando;
  2. a parada por página;
  3. o andamento;
  4. as perguntas.

  Cada passo deixa a suíte verde.

## Complexity Tracking

Sem violações da constituição a justificar.
