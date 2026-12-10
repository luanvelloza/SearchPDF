# ADR 0018 — Eventos, cancelamento e confirmação nos pipelines

- **Status:** Aceito
- **Data:** 2026-12-09

## Contexto

A etapa 013 vai dar ao `spdf` uma janela no mesmo computador, ao lado da CLI. Até a 0.9.0, os quatro pipelines (`extract`, `find`, `extract --from-csv` e `ocr fill`) escreviam direto no terminal, pelo `ConsoleUI` e pelo `FillConsole`:
- outro apresentador não tinha como acompanhar uma execução;
- só o Ctrl+C parava uma execução, e com OCR ele esperava o PDF inteiro terminar (um PDF escaneado de 100 páginas podia levar minutos);
- não havia como perguntar antes de uma etapa longa (baixar da nuvem, passar o OCR).

A saída da CLI não podia mudar: a 012 é uma refatoração, e o terminal tinha que continuar idêntico.

## Decisão

- **Os avisos e o ouvinte ficam no `shared`** (`spdf/shared/events.py`), a camada que todos podem importar, como os motores de OCR em `shared/ocr.py`:
  - 13 avisos (`run_started`, `processing_started`, `page_progress`, `file_finished`, `stopping`, `run_finished`...) e 2 perguntas (`confirm_cloud_download`, `confirm_ocr`), em registros imutáveis;
  - o protocolo `RunListener` (`notify(event)` e `ask(question) -> bool`), o `NullListener` e o `RunControl` (o pedido de parada, num `threading.Event`);
  - os pipelines recebem o ouvinte e o controle por parâmetro (`run_extract(options, listener=None, control=None)`), sem estado global. O `EventEmitter`, no `search`, chama o ouvinte na thread da execução, um aviso de cada vez.
- **O terminal é um adaptador:** o `ConsoleListener` (`spdf.report.console_listener`) traduz cada aviso na mesma chamada do `ConsoleUI` / `FillConsole` que os pipelines faziam. Só a CLI o cria. Um teste de ouro (31 casos gravados com a 0.9.0 antes da refatoração) garante a saída idêntica.
- **O `search` não depende do terminal:** um contrato do import-linter proíbe o `search`, o `shared` e os filtros de importar o terminal (`spdf.report.console`, `spdf.report.fill_console`, `spdf.report.console_listener`) e o `rich`.
- **Parar depois da página em andamento:**
  - com vários processos, um `multiprocessing.Event` e um `multiprocessing.Queue` vão aos processos pelo `initargs` do `ProcessPoolExecutor`, a forma permitida no Windows (spawn). O laço principal espera com `wait(timeout=0.1)`, liga o `RunControl` ao evento, esvazia a fila do andamento por página e não manda tarefas novas depois de um pedido;
  - com OCR, cada processo confere o pedido depois de cada página e devolve o PDF como interrompido, sem páginas encontradas (nenhum PDF parcial). As páginas já lidas ficam no cache do OCR, então a execução seguinte só lê o que faltou. Sem OCR, o arquivo atual termina;
  - o Ctrl+C vira o mesmo pedido (`StopReason.INTERRUPT`): um caminho só para o botão e para o teclado;
  - um ouvinte que falha também para a execução como uma interrupção. O resultado é gravado, e depois o pipeline levanta `ListenerError`.
- **As perguntas têm o efeito de opções que já existem:** "não" à nuvem vale como `--skip-cloud`; "não" ao OCR do `fill` vale como `--dry-run` (com `FillReport.declined`). A CLI responde "sim" na hora, sem escrever nada.
- **JSON garantido por teste, sem opção:** `event_to_json` / `event_from_json` convertem qualquer aviso pelos tipos dos campos, só com a biblioteca padrão. Os testes conferem a ida e a volta de cada tipo e de cada aviso dos 31 casos de ouro. Não há opção `--json` na CLI.

## Consequências

**Positivas:**
- A janela (013) recebe tudo o que acontece, na ordem, inclusive o andamento por página com OCR, e pode cancelar e perguntar sem tocar na CLI.
- O Ctrl+C com OCR para em segundos, depois da página em andamento, e a execução seguinte não repete o que já foi lido.
- O resumo de qualquer execução pode ser montado só com os avisos (o teste de ouro confere).

**Negativas / riscos:**
- Mais uma camada entre os pipelines e o terminal: um aviso novo precisa de uma tradução no `ConsoleListener`, ou o terminal o ignora.
- O andamento por página pode se perder no fim de uma execução (os processos não esperam a fila ao sair). É só informativo.
- O laço principal acorda a cada 0,1 s, mesmo sem nada para fazer. O benchmark não mostrou diferença (ver `specs/012-pipeline-events/checklists/benchmark.md`).

## Alternativas consideradas

- **Callbacks soltos (`on_progress=`, `on_file=`...):** rejeitado. Muitos parâmetros, e cada aviso novo mudaria a assinatura de quatro funções.
- **Um barramento global de eventos:** rejeitado. Estado escondido, difícil de testar com execuções em paralelo.
- **Um gerador que devolve os avisos (`for event in run_extract(...)`):** rejeitado. Não serve para as perguntas, que precisam de resposta.
- **Avisos "achatados", só com contagens e textos prontos:** rejeitado. A janela não conseguiria mostrar a tabela do `find` nem abrir um PDF encontrado, e o terminal teria que ser reescrito a partir deles.
- **pydantic ou outra biblioteca de serialização:** rejeitado. Dependência de fora do `shared`, para o que a biblioteca padrão já faz.
- **`multiprocessing.Manager()` para o evento e a fila:** rejeitado. Um processo a mais.
- **Encerrar os processos à força (`terminate`):** rejeitado. Perderia a página em andamento e poderia deixar o cache do OCR pela metade.
- **Dividir cada PDF em tarefas de algumas páginas:** rejeitado. Também pararia mais cedo, mas mudaria a contagem por arquivo e o aprendizado da orientação do OCR dentro do processo.
- **Cancelar a execução quando a pergunta recebe "não":** rejeitado. Perderia o levantamento e a amostra, e a nuvem pulada viraria uma interrupção sem motivo.
