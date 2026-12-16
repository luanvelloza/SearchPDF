# Contrato: ponte entre a tela e o Python

Interface interna entre `spdf/gui/web/` (HTML, CSS, JS) e `spdf.gui.api.GuiApi`. A tela chama
`window.pywebview.api.<método>(args)` e recebe uma Promise com o valor em JSON. Não é uma interface
pública: muda junto com a tela, mas cada mudança passa por este contrato e pelos testes.

Tipos em [data-model.md](../data-model.md); decisões em [research.md](../research.md) (R4, R5, R7,
R8).

## 1. Regras gerais

- **Nomes em inglês, textos na tela.** A ponte manda códigos e dados; os textos em português ficam
  em `web/js/textos.js` (R4).
- **Uma thread por chamada** (pywebview). Chamadas podem chegar ao mesmo tempo; a `GuiApi` protege
  o seu estado com uma trava.
- **Erro:** em vez do valor, `{"error": {"code": "...", "field": "...", "params": {...}}}`.
  - `field` só nos erros de formulário (para mostrar junto do campo, FR-007);
  - `code: "unexpected"` traz `details_file` (ou `null`, se não deu para gravar) para o link
    "Ver detalhes" (FR-028);
  - a Promise nunca é rejeitada com texto técnico.
- **Caminhos** como texto, na forma do Windows (`D:\RH\2026`).
- **Nada passa por rede** (R3).

## 2. Abrir a janela

### `bootstrap() -> Bootstrap`

Chamado uma vez, quando a página carrega. Responde na hora, sem esperar o `search` (R15).

```json
{"app": "SearchPDF", "version": "0.11.0", "edition": "executável",
 "prefs": {"tema": "sistema", "lembrar_termos": true, "log_completo": false, "previa_largura": 0},
 "system": {"dark": false, "text_scale": 1.0, "cpu_count": 8},
 "defaults": {"output_dir": "C:\\Users\\ana\\Documents\\SearchPDF", "input_dir": "D:\\RH\\2026",
              "first_output_dir": "C:\\Users\\ana\\Documents\\SearchPDF"},
 "history": {"pastas_pdf": [{"path": "D:\\RH\\2026", "available": true}],
             "pastas_destino": [...], "termos": ["Maria José da Silva"]}}
```

`first_output_dir` é sempre `Documentos\SearchPDF`, que a tela oferece nas últimas pastas do
destino. Em `pastas_destino`, `available` diz se a pasta existe ou pode ser criada (a unidade
existe); em `pastas_pdf`, se ela existe.

### `title_bar(dark) -> {"ok": true}`

A tela avisa o tema em uso (`true` = escuro) ao abrir e a cada troca, e a barra de título do Windows
recebe as cores dele (FR-030). Onde o Windows não aceita a cor (Windows 10), a barra fica só clara
ou escura; uma falha aqui nunca aparece para a pessoa.

### `ready() -> {"ok": true}`

A tela avisa que desenhou a primeira tela. Usado pelo modo de verificação (R15) e para começar a
carregar o `search` e o processo de prévia por trás.

## 3. Formulário e execução

### `options() -> Options`

As preferências efetivas para preencher "Mais opções" e saber o que está "alterado" (FR-006):
modo, OCR ligado, motor, resolução, orientação, aproximada e limiar, motores instalados.
`config_problem` diz se o arquivo das preferências tem problema (`null`, `"unreadable"` ou
`"values"`, como em `settings()`): a tela Procurar avisa e leva às Preferências.

### `validate(form) -> {"ok": true} | error`

Confere o formulário sem começar (ao sair de um campo e ao clicar em extrair): `SearchForm` →
`SearchRequest` → `prepare_extract`/`prepare_find` em modo só de conferência. Erros com `field`:

| `code` | `field` | Quando |
|---|---|---|
| `term_empty` | `term` | Termo vazio |
| `input_empty`, `input_missing`, `input_not_folder` | `input_dir` | Pasta dos PDFs |
| `output_inside_input` | `output_dir` | Destino dentro da origem (Princípio I) |
| `output_blocked` | `output_dir` | Um arquivo no caminho do destino |
| `regex_invalid` | `term` | Expressão regular inválida (`params.detail`) |
| `threshold_range` | `fuzzy_threshold` | Fora de 0 a 100 |
| `engine_missing` | `ocr` | OCR pedido sem motor instalado (com o guia, Princípio IV) |

### `start_run(kind, payload) -> {"run_id": N} | error`

| `kind` | `payload` | Pipeline |
|---|---|---|
| `extract` | `{form}` | `run_extract` (US1) |
| `review` | `{form}` | `run_find` (US3) |
| `extract_marked` | `{run_id, ids, output_dir, per_page, write_report}` | `run_extract_list` com as linhas marcadas da execução `run_id` (R7); os dois últimos vêm das opções da busca (padrão: `false`, `true`) |
| `check_list` | `{path}` | `read_list` + `build_list_plan` + `run_extract_list(dry_run=True)` (R7) |
| `fill` | `{input_dir, recursive, include, exclude, skip_cloud}` | `run_fill` (US5) |

- Com uma execução viva: `{"error": {"code": "busy"}}` (FR-015).
- Erros de formulário: os mesmos do `validate`.
- Erro da lista no `check_list` (`ListFormatError`, `ListUsageError`): `code: "list_unusable"`,
  `params.detail` (o motivo, sem a dica da linha de comando). Motor nomeado pela lista que não está
  pronto: `code: "list_engine_missing"`, `params.engine`.
- `fill`: opções montadas pelo `prepare_fill` do `search`, o mesmo do `spdf ocr fill`; motor, resolução e
  orientação são sempre os das preferências. Motor que não está pronto: `code: "fill_engine_missing"`,
  `params.engine`. Recusas depois de começar (`refused`): `code: "fill_too_big"` (`params.bytes`,
  `limit_bytes`, `suggested_gb`), `code: "cache_unusable"` e `code: "cache_inside_input"` (`field:
  "input_dir"`).
- `extract_marked`: `run_id` que não é o da última lista da janela: `code: "not_listed"`; destino
  vazio ou dentro da pasta da busca (ou das pastas dos PDFs da lista): `output_empty`,
  `output_inside_input`, com `field: "output_dir"`.
- O `done` de `review` e `check_list` traz `list_rows` (PageRow) e `notice`; o de
  `extract_marked`, `notice` com as páginas que deixaram de conferir:
  `{"invalid": [{"lines", "file", "page", "detail", "reason"}], "unconfirmed": [...]}`, com
  `reason` = nome do `UnconfirmedReason` (o texto fica na tela) ou `null`.

### `next_events(run_id, after) -> Batch`

Espera longa: devolve na hora as mensagens com sequência > `after` ou espera até 0,25 s por uma.

```json
{"run_id": 7, "state": "running", "last": 42, "messages": [
  {"seq": 41, "kind": "processing_started", "phase": "FILES", "total": 2140},
  {"seq": 42, "kind": "page_progress", "relative_path": "2024\\03\\folha.pdf",
   "page": 59, "done": 59, "total": 100}]}
```

- Os avisos são o `event_to_json` da 012, com `seq`.
- Mensagens só da janela (`question`, `refused`, `failed`, `done`): ver [data-model.md](../data-model.md#guimessage-o-que-next_events-devolve).
- `run_id` diferente do atual: `{"run_id": <atual>, "state": ..., "messages": []}` (a tela larga o
  laço velho).

### `answer(question_id, yes) -> {"ok": true}`

Responde à pergunta pendente (`confirm_cloud_download`: "Baixar e verificar" = `true`, "Pular" =
`false`; `confirm_ocr`: "Continuar" = `true`, "Agora não" = `false`). Uma resposta para uma pergunta
que não está mais pendente é ignorada.

### `stop(run_id) -> {"ok": true}`

`control.cancel(StopReason.CANCEL)`. Repetir não muda nada (012, FR-012).

### Fechar a janela: `confirm_close() -> {"ok": true}`

Quando a pessoa fecha a janela (evento `closing` do pywebview), sem execução, a janela fecha. Com
execução, o fechamento é cancelado, e o `spdf.gui.app` chama `window.searchpdf.onCloseRequested()`
na tela, que mostra a confirmação. "Parar e fechar" chama `confirm_close`, que para a execução,
espera a thread (até 5 s com OCR; no máximo 8 s) mostrando "Parando…" e fecha (FR-014);
"Continuar a busca" não chama nada. O `evaluate_js` é chamado de outra thread: o evento `closing`
roda na thread da janela, e o `evaluate_js` espera por ela (a janela travaria). Se a execução
passar dos 8 s, a janela fecha e o processo espera o PDF em gravação antes de terminar.

## 4. Lista (US3)

### `save_list(run_id, ids) -> {"path": "..."} | {"cancelled": true} | error`

Abre "Salvar como" do Windows (pasta inicial: a do último arquivo de lista, ou Documentos; nome
sugerido como o do `find --csv`). Grava com o `write_find_csv` só as linhas `ids` (R7). Arquivo
existente: `code: "exists"`, nada é gravado (FR-018). Dentro da pasta dos PDFs:
`code: "list_inside_input"` (Princípio I). Sem permissão ou sem espaço: `code: "list_not_saved"`.

### `choose_list() -> {"path": "..."} | {"cancelled": true}`

Caixa "Abrir" do Windows com filtro `Listas do SearchPDF (*.csv)`. A conferência começa com
`start_run("check_list", {path})`.

## 5. Ver a página (US4)

### `render_page(request) -> PageViewResult`

Pedido e resposta em [data-model.md](../data-model.md#pageviewrequest-e-pageviewresult-prévia-us4).

- O processo de prévia é aberto por trás depois do `ready` e reaberto se cair.
- Só o pedido mais recente vale: um pedido que ficou para trás volta `status: "stale"`, sem imagem.
- O `highlight` do pedido é a `rule` (`term`, `mode`, `threshold`) que veio no `done` da busca.
- O PDF é aberto só para leitura; nada é gravado (FR-021).
- `path` que não veio de uma lista desta janela: `code: "not_listed"`.

### `open_path(kind, path) -> {"ok": true} | error`

| `kind` | Abre |
|---|---|
| `folder` | A pasta do resultado (Explorador) |
| `report` | O `relatorio.csv` |
| `pdf` | Um PDF (o gerado ou o de origem, "Abrir o PDF") |
| `details` | Um arquivo de `erros\` ou `logs\` |

`os.startfile` (programa padrão). Caminho que não existe mais: `code: "missing"`.

## 6. Escolher pastas

### `choose_folder(field, start) -> {"path": "..."} | {"cancelled": true}`

Caixa de pastas do Windows, partindo de `start` (ou da pasta do campo). `field` é `input_dir`,
`output_dir` ou `fill_dir`.

### Soltar uma pasta

Sem método: o `spdf.gui.app` registra o evento `drop` da área de soltar pelo DOM do pywebview e
chama `window.searchpdf.onDrop({"paths": [...]})` na tela. A tela sabe em que área a pasta caiu
(ela marca a área no `dragover`; fora de uma área, vale a pasta dos PDFs). Um arquivo ou várias
pastas: a tela explica o que aceita.

## 7. Páginas escaneadas (US5)

| Método | Retorno |
|---|---|
| `ocr_status()` | `{engine, engines: [{name, ready, is_default}], size_bytes, limit_bytes, pages, usage: [{engine, pages, approx_bytes}]}` (o `ocr_status` do `search`) |
| `clear_ocr(engine)` | `engine` = nome ou `null` (todos); o `clear_ocr_cache` de hoje; `CacheInUseError` → `code: "cache_in_use"` |
| `start_run("fill", ...)` | Ver §3: estimativa, pergunta `confirm_ocr`, andamento, Parar |

## 8. Preferências (US6)

| Método | O que faz |
|---|---|
| `settings()` | `list_settings()`: `settings` (cada chave com `value`, `default`, `source`, `changed`, `description`, `min`, `max`, `choices`), `problem` (`null`, `"unreadable"`, `"values"`), `warnings` (`kind`, `key`), `engines` (`name`, `ready`) e `cache_bytes` |
| `update_setting(name, value)` | `update_setting` do `search`; devolve o `settings()` novo. `ConfigUsageError` → `code: "invalid_value"` com `field = name`, `params.min/max/choices` |
| `reset_setting(name)` | `reset_setting` do `search`; devolve o `settings()` novo |
| `reset_settings()` | `reset_all` do `search`: todas as chaves no padrão; a saída para um arquivo ilegível, que fica guardado como cópia (`.bak`). Devolve o `settings()` novo |
| `window_prefs(changes)` | Grava `janela.json` (tema, lembrar termos, log completo, `previa_largura`) e devolve as preferências |
| `clear_history()` | Apaga `historico.json` |
| `records()` | Espaço de `erros\` e `logs\`: `bytes` e `files` |
| `clear_records()` | Apaga `erros\` e `logs\`; marca `webview\` para a próxima abertura; devolve o `records()` novo |

`ConfigFileError` → `code: "config_unreadable"` (a janela avisa e usa os padrões, US6 cenário 3) ou,
se o arquivo está bom e só não pôde ser gravado, `code: "config_not_saved"`. Nos dois, nada muda.

## 9. Garantias verificadas por teste

| Garantia | Teste |
|---|---|
| Cada método com os formatos acima | `tests/unit/gui/test_api_*.py` |
| Ordem e conteúdo dos lotes; `page_progress` enxuto | `tests/unit/gui/test_runs.py` |
| Uma execução por vez; parar; perguntas; fechar com execução | `tests/integration/gui/test_run_session.py` |
| Mesmo `ExtractOptions` e mesma pasta de resultado que a CLI | `tests/integration/gui/test_same_as_cli.py` |
| Entrada intacta em todos os fluxos | `tests/integration/gui/test_input_untouched.py` |
| Todo código de erro e todo `FailureReason` tem texto na tela | `tests/architecture/test_gui_texts.py` |
