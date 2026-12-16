# Data Model: Interface de janela (013)

Entidades novas e alteradas. Os tipos são os do Python; o formato que passa pela ponte está no
[contrato da ponte](contracts/bridge.md). Decisões em [research.md](research.md).

## Visão geral

```text
tela (web/: HTML, CSS, JS)                         processo da janela (spdf-gui)
──────────────────────────                         ─────────────────────────────────────────
formulário ── start_run(form) ───────────────────► GuiApi ── SearchForm → SearchRequest
                                                     │          prepare_extract / prepare_find
                                                     ▼          (spdf.search.requests)
                                                   RunSession ── thread ── run_extract / run_find /
                                                     │  ▲                  run_extract_list / run_fill
                                                     │  └── GuiListener ◄── avisos e perguntas (012)
andamento ◄── next_events(run_id, after) ◄──────────┘ fila de GuiMessage (espera longa)
pergunta  ── answer(question_id, yes) ─────────────► GuiListener.ask
Parar     ── stop(run_id) ─────────────────────────► RunControl.cancel(CANCEL)

prévia ── render_page(...) ─► GuiApi ─ Pipe ─► processo de prévia ── page_view (spdf.search)
       ◄── PageViewResult ◄──────── JPEG (Pillow) + destaques ◄───────     │ pypdfium2 só leitura
                                                                         │ matching.locate
histórico, tema, registros ◄──► %LOCALAPPDATA%\spdf\janela\ (WindowStore, Records)
preferências ◄──► config_admin (o mesmo config.toml da CLI)
```

## SearchRequest (`spdf.search.requests`, novo)

O que a pessoa escolheu para uma busca, já tipado, sem nada da CLI. A CLI e a janela montam um e
chamam `prepare_extract` / `prepare_find` (R6).

| Campo | Tipo | Regra |
|---|---|---|
| `term` | `str` | Obrigatório, não vazio depois de `strip()` |
| `exact`, `regex` | `bool` | Os dois desligados = `NORMALIZED` (padrão); a propriedade `mode` dá o `MatchMode`. Os dois ligados é erro de uso, na ordem das mensagens de hoje. A regex é conferida por `build_matcher` |
| `input_dir` | `str \| None` | Limpo por `clean_user_path`; precisa existir e ser pasta. `None` = pasta atual (só a CLI) |
| `output_dir` | `str \| None` | Só no `extract`; fora da entrada (`InputGuard`); a pasta pode não existir |
| `recursive` | `bool` | Padrão `True` |
| `include`, `exclude` | `tuple[str, ...]` | Filtros de caminho, como hoje |
| `skip_cloud` | `bool` | Padrão `False` (a janela pergunta antes de baixar) |
| `per_page`, `write_report`, `dry_run` | `bool` | Como no `extract` |
| `ocr`, `no_ocr` | `bool` | `--ocr` e `--no-ocr` como digitados; os dois desligados = vale a configuração. A janela liga sempre um dos dois (o interruptor manda um valor) |
| `ocr_engine`, `ocr_dpi`, `ocr_rotate`, `ocr_min_chars` | opcionais | `None` = configuração; faixas das chaves `ocr.*` |
| `ocr_force`, `no_cache` | `bool` | Como hoje |
| `fuzzy`, `no_fuzzy` | `bool` | Como `ocr`/`no_ocr`; a janela liga um só quando difere da preferência |
| `fuzzy_threshold` | `int \| None` | 0 a 100; `None` = configuração |
| `workers` | `int \| None` | ≥ 1; `None` = chave `run.workers` (R10) |
| `log_file` | `str \| None` | Arquivo fora da entrada, cuja pasta pode existir |
| `quiet`, `verbose` | `bool` | Só a CLI usa; a janela manda `False` |
| `from_list` | `bool` | `extract --from-csv`: muda as regras do OCR e da aproximada (010) |

**SearchUsageError(field, code, message, warnings):** `field` é o campo do formulário (`term`,
`input_dir`, `output_dir`, `log_file`, `workers`, `fuzzy_threshold`, `ocr_dpi`...) ou `None`;
`code` é estável: `term_empty`, `term_invalid`, `regex_invalid`, `options_conflict`,
`value_range`, `threshold_range`, `input_missing`, `input_not_folder`, `output_inside_input`,
`log_inside_input`, `log_is_folder`, `log_blocked`, `log_is_list`, `workers_range`; a janela
acrescenta `input_empty` e `output_empty` (`spdf.gui.form`) e `engine_missing` (conferência do
motor). `message` é o texto exato da CLI de hoje; `warnings`, os avisos da configuração que a
CLI mostra antes do erro.

Os pares `exact`/`regex`, `ocr`/`no_ocr` e `fuzzy`/`no_fuzzy` ficam como dois booleanos (e não
um valor com `None`) para a CLI manter a ordem exata das mensagens de opções que não combinam.

## SearchForm (`spdf.gui.form`, novo)

O formulário da tela como chega pela ponte (chaves em inglês, valores do formulário). Vira um
`SearchRequest`:
- "Como comparar" → `mode`;
- "Incluir páginas escaneadas (OCR)" → `ocr=True/False` (o interruptor sempre manda um valor);
- "Busca aproximada" e o limiar → `fuzzy`, `fuzzy_threshold`;
- as opções de "Mais opções" que estão iguais às preferências vão como `None`, para a regra da
  configuração ser a mesma da CLI;
- `workers=None` sempre (vale `run.workers`, FR-024);
- `log_file` vem da preferência "log completo" (R12), nunca do formulário.

## RunSession (`spdf.gui.runs`, novo)

Uma por janela. No máximo uma execução viva (FR-015).

| Campo | Tipo | Descrição |
|---|---|---|
| `run_id` | `int` | Cresce a cada execução; avisos de uma execução velha são ignorados pela tela |
| `kind` | `extract \| review \| extract_marked \| check_list \| fill` | O que está rodando |
| `state` | `RunState` | Ver abaixo |
| `control` | `RunControl` | O mesmo da 012 |
| `thread` | `Thread` | Roda o pipeline |
| `messages` | lista de `GuiMessage` | Fila com número de sequência; limpa ao começar outra execução |
| `pending_question` | `PendingQuestion \| None` | A pergunta à espera de resposta |
| `result` | `RunReport \| FillReport \| None` | Guardado para a lista, "Extrair as marcadas" e "Salvar lista…" |

**RunState:**

```text
idle ──start_run──► running ──ask──► waiting_answer ──answer──► running
                       │                    │
                       │ stop / fechar      │ fechar (resposta "não")
                       ▼                    ▼
                    stopping ─────────► finished | interrupted
running ── erro conhecido antes do run_started ──► refused   (com o código para a tela)
running ── exceção inesperada ──► failed                      (arquivo de detalhes gravado)
```

`finished`, `interrupted`, `refused` e `failed` voltam a `idle` quando a próxima execução começa.

## GuiMessage (o que `next_events` devolve)

| Tipo (`kind`) | Conteúdo | Origem |
|---|---|---|
| Qualquer aviso da 012 | `event_to_json(evento)` | `GuiListener.notify` |
| `question` | `question_id`, `question` (`confirm_cloud_download` ou `confirm_ocr`, JSON da 012) | `GuiListener.ask` |
| `refused` | `code`, `field`, `params` | Erro conhecido antes do `run_started` |
| `failed` | `details_file` (ou `null`, se não deu para gravar) | Exceção inesperada |
| `done` | `state`, `rule` (`term`, `mode`, `threshold`: a regra da busca, para o destaque da prévia), `output_dir`, `report_file`, `list_rows` (lista da revisão ou da conferência) | Fim da execução |

Cada lote: `{"run_id", "state", "messages": [...], "last": N}`. De vários `page_progress` do mesmo
PDF num lote, só vai o último (R4).

## PageRow (linha da lista, US3 e US4)

Uma página encontrada, como uma linha do `find --csv`, mais a marca.

| Campo | Tipo | Origem |
|---|---|---|
| `id` | `int` | Posição na lista |
| `path`, `relative_path` | `str` | `PdfFile` |
| `page` | `int` | `Match.page_number` |
| `kind` | `exact \| approximate` | `Match.kind` |
| `similarity` | `int` | `Match.similarity` |
| `via_ocr` | `str \| null` | Nome do motor, ou `null` |
| `snippet` | `str` | `Match.snippet` |
| `marked` | `bool` | Começa `true`; muda só na tela |

A tela guarda as marcas; "Extrair as marcadas" e "Salvar lista…" mandam os `id` marcados, e a
`GuiApi` monta a lista a partir do relatório guardado (R7). Nada da lista volta a ser lido do disco.
O relatório fica num `FoundList` (a última lista da janela: relatório, termo, modo e pastas
protegidas), à parte do `RunSession.result`, que a execução seguinte troca: assim a mesma lista
serve para extrair mais de uma vez.

## PageViewRequest e PageViewResult (prévia, US4)

| Pedido | Tipo | Regra |
|---|---|---|
| `path` | `str` | Um PDF de uma lista da sessão (a ponte recusa caminho que não veio de uma lista) |
| `page` | `int` | ≥ 1 |
| `width_px` | `int` | Trazido para 200 a 4.096; o lado maior da imagem é limitado a 4.096 |
| `highlight` | `{term, mode, threshold} \| null` | A regra da busca que achou a página |
| `request_id` | `int` | Só o mais recente vale; os anteriores na fila são descartados |

| Resposta | Tipo | Descrição |
|---|---|---|
| `status` | `ok \| missing \| unreadable \| stale` | `stale` = um pedido mais novo chegou antes |
| `image` | `str` | `data:image/jpeg;base64,...` |
| `width`, `height` | `int` | Pixels da imagem |
| `page_count` | `int` | Páginas do PDF |
| `highlights` | lista de `[x0, y0, x1, y1]` | Frações da página (0 a 1), já com a rotação; vazia em página que a busca leu pelo OCR (`ocr`) ou sem destaque achado |
| `highlight_status` | `found \| none \| ocr` | Para a tela escolher entre centrar no termo ou abrir no topo |

## WindowPrefs (`janela.json`, novo)

| Campo | Tipo | Padrão |
|---|---|---|
| `versao` | `int` | `1` |
| `tema` | `sistema \| claro \| escuro` | `sistema` |
| `lembrar_termos` | `bool` | `true` |
| `log_completo` | `bool` | `false` |
| `apagar_webview` | `bool` | `false` (ligado por "Apagar registros"; a pasta `webview\` sai na próxima abertura) |
| `previa_largura` | número, 0 a 50 | `0`: a largura original. Largura da página ao lado da lista, em % da janela (FR-020); fora da faixa, vale o padrão |

## History (`historico.json`, novo)

| Campo | Tipo | Regra |
|---|---|---|
| `versao` | `int` | `1` |
| `pastas_pdf`, `pastas_destino` | lista de `str` | Até 10, mais recente primeiro, sem repetir (comparação sem maiúsculas, como `same_path`) |
| `termos` | lista de `str` | Até 10; só se `lembrar_termos`; desligar apaga os guardados |

- Gravado depois de uma execução começar de verdade (`run_started`), não ao digitar.
- Arquivo ilegível ou de outra versão: ignorado e trocado ao gravar.
- Nunca vai para o `config.toml`, para o log ou para os registros de erro (FR-026).

## ErrorRecord e LogRecord (`erros\`, `logs\`, novos)

| | ErrorRecord | LogRecord |
|---|---|---|
| Nome | `erro-AAAAMMDD-HHMMSS.txt` | `log-AAAAMMDD-HHMMSS.txt` |
| Quando | Toda exceção inesperada | Cada execução, com `log_completo` ligado |
| Conteúdo | Versão, edição, Windows, operação, traceback; "Aconteceu de novo em …" e contagem | O mesmo do `--log` |
| Limite | 10 arquivos; > 30 dias apagados ao abrir | Os mesmos |
| Dados pessoais | O traceback pode ter caminhos; fica no perfil local e é apagável | Como o `--log` de hoje |

## Chave `run.workers` (`spdf.config`, nova)

| Campo | Valor |
|---|---|
| `name` | `run.workers` |
| `kind` | `ValueKind.WORKERS` (novo): `auto` ou inteiro ≥ 1 |
| `default` | `auto` |
| `description` | "Processos usados nas buscas: auto (um por núcleo) ou um número" |
| `cli_option` | `--workers` |

O valor efetivo: `-w` digitado > `run.workers` > um por núcleo (`os.cpu_count()`).

## Funções novas fora do `spdf.gui`

| Onde | Função | Para quê |
|---|---|---|
| `search/requests.py` | `SearchRequest`, `prepare_extract`, `prepare_find`, `SearchUsageError` | R6 |
| `search/page_view.py` | `page_view(path, page, width_px, highlight) -> PageView` | Roda no processo de prévia (R8, R9) |
| `search/__init__.py` | `plan_from_rows`, `save_find_list` | R7 |
| `discovery/listing.py` | `table_from_rows(rows, list_dir) -> ListTable` | R7 |
| `extraction/` | `render_view(path, page, width_px)` e `char_boxes(textpage, spans)` | Pixels e retângulos, só leitura (R8, R9) |
| `matching/` | `locate(mode, target, threshold, text) -> list[tuple[int, int]]` | Trechos para o destaque (R9) |
| `config/` | `ValueKind.WORKERS`, chave `run.workers` | R10 |
