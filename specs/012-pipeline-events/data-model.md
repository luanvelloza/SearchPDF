# Data Model: Eventos e cancelamento nos pipelines (012)

Entidades novas e alteradas. Os tipos são os do Python; a forma em JSON está no
[contrato](contracts/events.md). Decisões em [research.md](research.md).

## Visão geral

```text
quem chama (CLI / janela / teste)
   │  options, listener, control
   ▼
run_extract / run_find / run_extract_list / run_fill        (spdf.search)
   │                                                          ▲
   │ EventEmitter ── notify(event) / ask(question) ──► RunListener  (spdf.shared.events)
   │                                                          │
   │ RunControl ◄── cancel(reason) ── botão / Ctrl+C / erro no ouvinte
   │      │
   │      └─ multiprocessing.Event ─► processos (conferem antes de cada página com OCR)
   │                                      │
   └◄── multiprocessing.Queue ◄── andamento por página (lidas, total)
```

## RunListener (protocolo, `spdf.shared.events`)

Quem recebe os avisos de uma execução.

| Método | Retorno | Regra |
|---|---|---|
| `notify(event: Event)` | `None` | Chamado na thread da execução, um aviso de cada vez, na ordem (FR-003) |
| `ask(question: Question)` | `bool` | Bloqueia a execução até a resposta; `True` = continuar como hoje |

Implementações:

| Classe | Onde | Comportamento |
|---|---|---|
| `NullListener` | `shared/events.py` | Ignora os avisos; responde `True` |
| `ConsoleListener` | `report/console_listener.py` | Traduz cada aviso em chamadas ao `ConsoleUI`/`FillConsole` (R4); responde `True` sem escrever nada |
| `RecordingListener` | `tests/` | Guarda os avisos; respostas programadas; pode pedir cancelamento num aviso escolhido |

## RunControl (`spdf.shared.events`)

O pedido de parada de uma execução (R5).

| Campo / método | Tipo | Regra |
|---|---|---|
| `cancel(reason)` | `StopReason` | Seguro de chamar de qualquer thread; só o primeiro vale (FR-012) |
| `cancelled` | `bool` | Verdadeiro depois do primeiro pedido |
| `reason` | `StopReason \| None` | O motivo do primeiro pedido |

`StopReason` (enum): `CANCEL` (botão), `INTERRUPT` (Ctrl+C), `LISTENER_ERROR` (R10).

Um `RunControl` serve a uma execução; criar um novo para a seguinte.

## Estados de uma execução

```text
             cancel(...)                 resultados em andamento recolhidos
RUNNING ─────────────────► STOPPING ─────────────────────────────────► FINISHED
   │                       (aviso "stopping", uma vez)                 (resumo, código 3)
   └──────────────────────────────────────────────────────────────────► FINISHED
                     fim normal                                        (resumo, código de hoje)
```

- Em `STOPPING` nenhum PDF novo começa; os em andamento terminam a página atual (com OCR) ou o
  arquivo (sem OCR) (FR-010a).
- `FINISHED` sempre termina com `run_finished` ou `fill_finished` (FR-001), salvo:
  - erro de uso antes de processar: a exceção de hoje, sem aviso final; antes do
    `run_started` (log, guarda da entrada; no `fill`, também o motor e o cache) nenhum aviso sai;
    a recusa do cache ou da pasta de saída em `extract`/`find` sai depois do `run_started`
    (contracts/events.md §1); a CLI mostra a mensagem de hoje;
  - `FillCapacityError` depois do `fill_estimated`: sem aviso final; a CLI mostra a estimativa e
    a mensagem de hoje.

## Event (`spdf.shared.events`)

Todos são `@dataclass(frozen=True, slots=True)` com `kind: ClassVar[str]`. Lista completa, campos
e exemplos no [contrato](contracts/events.md).

| Classe | `kind` | Campos |
|---|---|---|
| `RunStarted` | `run_started` | `command: str`, `input_dir: Path` |
| `CloudFilesFound` | `cloud_files_found` | `count: int`, `bytes: int`, `skip: bool` |
| `ProcessingStarted` | `processing_started` | `phase: Phase`, `total: int` |
| `PageProgress` | `page_progress` | `relative_path: PurePath`, `page: int`, `done: int`, `total: int` |
| `FileFinished` | `file_finished` | `result: FileResult` |
| `SurveyFinished` | `survey_finished` | `result: SurveyResult` |
| `FillFileFinished` | `fill_file_finished` | `result: FillFileResult`, `pages: int` |
| `ProcessingFinished` | `processing_finished` | (nenhum) |
| `FillEstimated` | `fill_estimated` | `estimate: FillEstimate`, `engine: str`, `no_cache: bool` |
| `TimeEstimated` | `time_estimated` | `estimate: FillEstimate` |
| `Stopping` | `stopping` | `reason: StopReason` |
| `RunFinished` | `run_finished` | `report: RunReport`, `exit_code: int`, `skip_cloud: bool`, `dry_run: bool` |
| `FillFinished` | `fill_finished` | `report: FillReport`, `exit_code: int`, `skip_cloud: bool` |

`Phase` (enum): `FILES` (extract, find, lista: "Processando"), `SURVEY` (fill: levantamento),
`SAMPLE` (fill: amostra, por páginas), `FILL` (fill: OCR, por páginas).

Regras:
- `page_progress` só para PDFs lidos com OCR (FR-001); `1 ≤ done ≤ total`; no máximo um a cada
  0,25 s por processo, mais o da última página (R7).
- Nenhum `page_progress` de um arquivo depois do `file_finished` dele (R7).
- `stopping` no máximo uma vez, e sempre antes do aviso final.
- Nenhum aviso depois de `run_finished` / `fill_finished`.

## Question (`spdf.shared.events`)

| Classe | `kind` | Campos | Resposta `False` vale como |
|---|---|---|---|
| `ConfirmCloudDownload` | `confirm_cloud_download` | `count: int`, `bytes: int` | `--skip-cloud` |
| `ConfirmOcr` | `confirm_ocr` | `pages: int`, `bytes: int`, `seconds: float \| None` | `--dry-run` |

Quando cada uma é feita e quando não é: [R9](research.md#r9-perguntas-de-confirmação).

## Registros existentes que mudam (`spdf.shared.contracts`)

| Registro | Mudança |
|---|---|
| `FileResult` | Campo novo `stopped_at: tuple[int, int] \| None = None`: (última página lida, páginas a ler) de um PDF interrompido no meio, para o log (`interrupted <arquivo> page=<n> of=<total>`) e a janela. Interrompido no meio: `failure.reason = INTERRUPTED`, `detail = ""`, sem `matches` (FR-010b) |
| `FillFileResult` | Campo novo `stopped_at`, como no `FileResult`. Interrompido no meio: `pages_done`/`text_bytes` das páginas já guardadas, `failure.reason = INTERRUPTED` |
| `FillReport` | Campo novo `declined: bool = False`: a pergunta do OCR foi respondida com "não" (então `dry_run=True`) |

O `RunReport` e o `FillReport` passam a sair também no aviso final; os campos não mudam.

## ListenerError (`spdf.shared.events`)

Exceção levantada por `run_*` depois do fim limpo, quando o ouvinte falhou (R10).

| Campo | Tipo |
|---|---|
| `original` | `BaseException` (a exceção do ouvinte) |
| `report` | `RunReport \| FillReport` (o resumo que seria mostrado) |

## EventEmitter (`spdf.search.pipeline_common`)

Interno ao `search`. Envolve o ouvinte e o controle de uma execução:
- `notify(event)` / `ask(question)`: chamam o ouvinte e convertem uma exceção dele em
  `control.cancel(LISTENER_ERROR)` (R10);
- `stopping_once()`: emite `stopping` na primeira vez que vê o pedido (R8);
- `page(rel, page, done, total)`: aplica o descarte dos atrasados (R7).

## Codec JSON (`spdf.shared.events`)

| Função | Regra |
|---|---|
| `event_to_json(item) -> str` | Aviso ou pergunta → texto JSON com `"kind"` |
| `event_from_json(text) -> Event \| Question` | O inverso; `kind` desconhecido → `ValueError` |

Igualdade garantida: `event_from_json(event_to_json(e)) == e` para todo tipo do registro (FR-004,
SC-004). Tabela de conversão: [R2](research.md#r2-forma-dos-avisos-e-conversão-para-json).
