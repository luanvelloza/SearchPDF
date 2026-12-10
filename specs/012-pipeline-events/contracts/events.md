# Contrato: avisos, perguntas e cancelamento (interface interna)

Interface que a janela (013) e os testes usam para rodar uma busca, sem passar pela CLI. Não é
uma opção nova do console: nada aqui muda o que o usuário digita (ver
[cli-unchanged.md](cli-unchanged.md)).

Tipos em [data-model.md](../data-model.md); decisões em [research.md](../research.md).

## 1. Como rodar

```python
from spdf.search import run_extract, run_find, run_extract_list, run_fill
from spdf.shared.events import RunControl, RunListener, ListenerError

report = run_find(options, listener=my_listener, control=my_control)
```

| Parâmetro | Padrão | Regra |
|---|---|---|
| `options` | (obrigatório) | Os mesmos objetos de opções de hoje, já validados |
| `listener` | `NullListener()` | Recebe os avisos; sem ele, nada é mostrado (FR-005) |
| `control` | um `RunControl()` novo | Para pedir a parada de outra thread |

- **Retorno:** o mesmo `RunReport` / `FillReport` de hoje, também entregue no aviso final.
- **Exceções que continuam iguais:** erros de uso levantados antes de processar (ex.:
  `GuardViolation`, `FillUsageError`, `FillCapacityError`).
- **Primeiro aviso:** o `run_started` sai depois de abrir o log e da guarda da entrada (no `fill`,
  também depois do motor e do cache do OCR). Uma execução recusada aí levanta a exceção de hoje
  **sem nenhum aviso**. Em `extract`, `find` e `extract --from-csv`, a conferência do motor e do
  cache do OCR e a da pasta de saída continuam depois da busca dos PDFs, como na 0.9.0 (a saída
  do terminal não muda): uma recusa aí levanta a exceção de hoje depois do `run_started` (e do
  `cloud_files_found`), **sem aviso final**. A CLI confere o motor antes de chamar o pipeline,
  então na prática isso só acontece com o cache ou a pasta de saída. O `FillCapacityError` também
  sai sem aviso final, depois do `fill_estimated` (o terminal mostra a estimativa e a mensagem
  de hoje).
- **Exceção nova:** `ListenerError`, depois do fim limpo, quando o ouvinte falhou (§6).
- **Thread:** a execução roda na thread de quem chama. Os avisos chegam nessa mesma thread. A
  janela roda a busca numa thread própria e repassa os avisos à thread da tela (assunto da 013).
- **Duas execuções** ao mesmo tempo: cada uma com o seu ouvinte e o seu controle; nada é global.

## 2. Ordem dos avisos

`extract`, `find`, `extract --from-csv`:

```text
run_started
[cloud_files_found → pergunta confirm_cloud_download]   só se houver PDF só na nuvem
processing_started(phase=FILES, total)
  ( page_progress* → file_finished )  por PDF, intercalados entre os PDFs em paralelo
[stopping]                                              no máximo uma vez
processing_finished
run_finished
```

`ocr fill`:

```text
run_started
[cloud_files_found → pergunta confirm_cloud_download]
processing_started(phase=SURVEY, total=PDFs) → survey_finished* → processing_finished
fill_estimated
processing_started(phase=SAMPLE, total=páginas) → (page_progress* → fill_file_finished)* → processing_finished
time_estimated
[pergunta confirm_ocr]
processing_started(phase=FILL, total=páginas) → (page_progress* → fill_file_finished)* → processing_finished
[stopping]
fill_finished
```

- **Etapas que podem faltar no `fill`:** a amostra e o OCR, quando não há páginas a ler; o OCR,
  com `--dry-run`, com a pergunta respondida com "não" ou depois de um pedido de parada.
- **Sem nenhum PDF:** `run_started`, `processing_started(total=0)`, `processing_finished` e o
  aviso final (o terminal mostra o mesmo resumo de hoje). No `fill`, sem nenhum PDF não há
  etapa nenhuma: `run_started` e `fill_finished`, como a 0.9.0, que não abria o levantamento.

## 3. Catálogo

Cada aviso em JSON é um objeto com `"kind"` e os campos pelo nome. Caminhos como texto,
enumerações pelo nome, duração em microssegundos, tuplas como listas, registros como objetos
(R2).

### `run_started`

```json
{"kind": "run_started", "command": "find", "input_dir": "D:\\RH\\Holerites"}
```

`command`: `extract`, `find`, `extract_list` ou `fill`.

### `cloud_files_found`

```json
{"kind": "cloud_files_found", "count": 12, "bytes": 48230400, "skip": false}
```

`skip` é o `--skip-cloud` pedido. O terminal mostra a linha de hoje ("☁ 12 PDFs estão só na
nuvem...").

### `processing_started`

```json
{"kind": "processing_started", "phase": "FILES", "total": 2140}
```

`phase`: `FILES`, `SURVEY` (total em PDFs), `SAMPLE` ou `FILL` (total em páginas).

### `page_progress`

```json
{"kind": "page_progress", "relative_path": "2024\\03\\folha.pdf", "page": 59, "done": 59, "total": 100}
```

- Só para PDFs lidos com OCR.
- `page` é o número da página no PDF; `done` conta as páginas já lidas daquele PDF nesta etapa.
- Até 4 por segundo por processo, mais o da última página. O terminal ignora.

### `file_finished`

```json
{"kind": "file_finished", "result": {
  "file": {"path": "D:\\RH\\Holerites\\2024\\03\\folha.pdf", "relative_path": "2024\\03\\folha.pdf",
           "size": 1048576, "cloud_only": false},
  "pages_total": 100, "pages_without_text": 0,
  "matches": [{"page_number": 12, "snippet": "...MARIA DA SILVA...", "via_ocr": true,
               "kind": "EXACT", "similarity": 100, "ocr_engine": "windows"}],
  "failure": null, "pages_ocr": 100, "pages_ocr_cached": 41, "ocr_failures": [],
  "unconfirmed": [], "out_of_range": []}}
```

PDF interrompido no meio (FR-010b): `"matches": []` e
`"failure": {"relative_path": "...", "reason": "INTERRUPTED", "detail": ""}`.

### `survey_finished`, `fill_file_finished`

```json
{"kind": "survey_finished", "result": {"file": {...}, "pages_total": 100, "to_read": [1, 2, 3],
 "stored": 0, "not_needed": 97, "failure": null}}
{"kind": "fill_file_finished", "pages": 100, "result": {"file": {...}, "pages_done": 59,
 "pages_stored": 0, "ocr_seconds": 41.3, "text_bytes": 90112, "ocr_failures": [],
 "failure": {"relative_path": "...", "reason": "INTERRUPTED", "detail": ""}}}
```

### `fill_estimated`, `time_estimated`

```json
{"kind": "fill_estimated", "engine": "windows", "no_cache": false, "estimate": {
  "files": 30, "pages_total": 3000, "pages_to_read": 1200, "pages_stored": 0, "pages_redo": 0,
  "pages_not_needed": 1800, "bytes_estimated": 3500000, "limit_bytes": 2147483648,
  "usage_bytes": 100000, "fits": true, "bytes_to_evict": 0, "sample_pages": 0,
  "seconds_per_page": null, "seconds_estimated": null, "files_to_read": 12}}
```

O `time_estimated` leva o mesmo registro, com a amostra e o tempo preenchidos.

### `stopping`

```json
{"kind": "stopping", "reason": "CANCEL"}
```

`reason`: `CANCEL`, `INTERRUPT` ou `LISTENER_ERROR`. Sai até 0,1 s depois do pedido com vários
processos, ou na próxima página com um processo só (R8). O terminal ignora.

### `processing_finished`

```json
{"kind": "processing_finished"}
```

### `run_finished`

```json
{"kind": "run_finished", "exit_code": 3, "skip_cloud": false, "dry_run": false, "report": {
  "files_found": 2140, "files_verified": 2139, "pages_verified": 48210, "...": "...",
  "interrupted": true, "elapsed": 83500000, "failures": [...], "exports": [...]}}
```

`report` é o `RunReport` inteiro; `exit_code`, o código que a CLI devolve (FR-001). `skip_cloud` é o efetivo: verdadeiro também quando a pergunta
da nuvem teve "não".

### `fill_finished`

```json
{"kind": "fill_finished", "exit_code": 0, "skip_cloud": false, "report": {"estimate": {...}, "files_found": 30,
 "elapsed": 412000000, "cache_after": {...}, "dry_run": true, "declined": true, "...": "..."}}
```

## 4. Perguntas

O pipeline chama `listener.ask(question)` e espera a resposta.

```json
{"kind": "confirm_cloud_download", "count": 12, "bytes": 48230400}
{"kind": "confirm_ocr", "pages": 1170, "bytes": 3400000, "seconds": 820.5}
```

| Pergunta | Feita | Não é feita | `False` |
|---|---|---|---|
| `confirm_cloud_download` | Nos 4 comandos, logo depois do `cloud_files_found` | Sem PDF só na nuvem; com `--skip-cloud` | Os PDFs só na nuvem viram "pulados", como com `--skip-cloud` |
| `confirm_ocr` | No `fill`, depois do `time_estimated` | Com `--dry-run`; sem páginas restantes | O OCR não roda, e o resumo é o do `--dry-run` (`declined: true`) |

- `seconds` é `null` quando a amostra não deu tempo (ex.: todas as páginas falharam).
- Um pedido de parada durante a pergunta vale: depois da resposta, a execução termina como
  interrompida.
- A CLI responde `True` às duas, sem escrever nada.

## 5. Cancelamento

```python
control = RunControl()
threading.Thread(target=lambda: run_extract(options, listener, control)).start()
...
control.cancel(StopReason.CANCEL)   # botão "Cancelar"
```

| Situação | Efeito |
|---|---|
| Primeiro `cancel(...)` | Nenhum PDF novo começa; os em andamento param antes da próxima página (com OCR) ou terminam o arquivo (sem OCR); aviso `stopping` |
| Pedidos seguintes | Ignorados (FR-012) |
| Ctrl+C no terminal | O mesmo que `cancel(INTERRUPT)` |
| Pedido antes de qualquer PDF começar | Todos os encontrados ficam como interrompidos |
| Pedido durante a descoberta (botão) | Os já descobertos ficam como interrompidos (R13) |
| Fim | Aviso final com `interrupted: true`; código 3; resultado do que terminou gravado; nenhum PDF parcial; nenhum processo sobrando |

Metas: aviso `stopping` em até 1 s e fim em até 5 s com o motor do Windows (SC-005a).

## 6. Ouvinte com erro

Se `notify` ou `ask` levantar uma exceção:

1. a execução para como num cancelamento (`reason = LISTENER_ERROR`);
2. o ouvinte não é mais chamado;
3. o log registra `listener-error` com a exceção;
4. `run_*` levanta `ListenerError(original, report)` no fim, depois de gravar o que terminou.

A CLI mostra `✖ Erro ao mostrar o andamento: <tipo>: <mensagem>` na saída de erro e termina com
o código 3.

## 7. Garantias verificadas por teste

| Garantia | Teste |
|---|---|
| Todo aviso e pergunta vai e volta pelo JSON igual | `tests/unit/shared/test_events_json.py` (todos os tipos do registro) |
| Ordem dos avisos (§2) nos 4 comandos | `tests/integration/test_events_order.py` com `RecordingListener` |
| Sem ouvinte, nada é escrito | o mesmo, com `capsys` vazio |
| `page_progress` só com OCR; nenhum depois do `file_finished` | o mesmo |
| Cancelar: parada entre páginas, sem PDF parcial, código 3 | `tests/integration/test_cancel.py` |
| Retomada lê só as páginas que faltavam | `test_cancel.py` (contagem de chamadas do motor falso) |
| Perguntas: "não" igual a `--skip-cloud` / `--dry-run` | `tests/integration/test_confirmations.py` |
| Ouvinte com erro: código 3, causa no log, nada sobrando | `tests/integration/test_listener_error.py` |
| O `search` não importa o terminal | import-linter (R12) |
