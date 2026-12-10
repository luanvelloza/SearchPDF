# Research: Eventos e cancelamento nos pipelines (012)

Decisões técnicas do [plano](plan.md). Cada item tem **Decisão**, **Motivo** e **Alternativas**.

## Ponto de partida (código da 0.9.0)

| Onde | Hoje |
|---|---|
| `search/extract_pipeline.py`, `find_pipeline.py`, `list_pipeline.py` | Cada pipeline cria um `ConsoleUI` (Rich) e chama `cloud_warning`, `start`, `advance`, `finish`, `dry_run_table`, `summary`, `find_table`, `find_summary` |
| `search/fill_pipeline.py` | Cria um `FillConsole` e chama também `survey_advance`, `estimate_lines`, `time_line`, `start_pages`, `pages_advance`, `fill_summary` |
| `search/pipeline_common.py` | `run_tasks` usa um `ProcessPoolExecutor` com janela de `2 × workers` tarefas, uma tarefa por PDF; no Ctrl+C, `pool.shutdown(wait=True, cancel_futures=True)` espera cada processo terminar o **arquivo inteiro** |
| `search/worker.py` | `init_worker` faz os processos ignorarem o Ctrl+C; `process_file`, `process_listed` e `fill_file` leem página por página, sem nenhum ponto de parada |
| `report/__init__.py` | Exporta `ConsoleUI`, `FillConsole` e `RunAccumulator` (este mora em `report/console.py`) |
| Testes de interrupção | `tests/integration/test_interrupt.py` levanta `KeyboardInterrupt` dentro de `process_file` com `-w 1` |

O `search` importa a apresentação (`spdf.report.ConsoleUI`, que importa o Rich). É essa ligação
que a 012 desfaz.

## R1. Onde ficam os avisos e o ouvinte

**Decisão:** um módulo novo, `spdf/shared/events.py`, com:
- os tipos de aviso e de pergunta (R3);
- o protocolo `RunListener`, com dois métodos:
  - `notify(event)`: recebe um aviso;
  - `ask(question) -> bool`: responde a uma pergunta;
- `NullListener`, que não mostra nada e responde "sim";
- `RunControl`, o pedido de cancelamento (R5);
- `ListenerError` (R10);
- a conversão para JSON (R2).

Os pipelines recebem o ouvinte e o controle como parâmetros:
- `run_extract(options, listener=None, control=None)` e o mesmo para `run_find`,
  `run_extract_list` e `run_fill`;
- sem ouvinte, usam o `NullListener`;
- sem controle, criam um `RunControl` próprio.

A CLI monta o ouvinte do terminal (R4) e o passa; a 013 vai passar o da janela.

**Motivo:**
- O `shared` é a camada que todos podem importar: a janela (013) importa `spdf.shared` e
  `spdf.search`, nunca `spdf.cli` nem `spdf.report.console`.
- O mesmo padrão já existe para os motores de OCR (`shared/ocr.py`).
- Um parâmetro explícito deixa cada execução com o seu ouvinte, sem estado global, e permite
  duas execuções na mesma janela.

**Alternativas:**
- Callbacks soltos (`on_progress=`, `on_file=`...): muitos parâmetros, e cada aviso novo muda a
  assinatura de quatro funções.
- Um barramento global de eventos: estado escondido, difícil de testar com execuções em paralelo.
- Um gerador que devolve os avisos (`for event in run_extract(...)`): não serve para as
  perguntas, que precisam de resposta, nem para o pipeline continuar quando ninguém consome.

## R2. Forma dos avisos e conversão para JSON

**Decisão:**
- **Forma:** cada aviso é uma `dataclass(frozen=True, slots=True)` com um nome de tipo (`kind`,
  ex.: `"file_finished"`). Os campos são:
  - valores simples: texto, número inteiro ou decimal, sim/não, `None`;
  - caminho, enumeração, data e duração;
  - tuplas desses valores;
  - os registros de `shared/contracts.py` que já atravessam os processos hoje (`FileResult`,
    `RunReport`, `SurveyResult`, `FillFileResult`, `FillEstimate`, `FillReport`, `CacheStats`).
- **Conversão:** um conversor genérico (`event_to_json` / `event_from_json`) percorre os campos
  pelas anotações de tipo (`typing.get_type_hints`). Só usa a biblioteca padrão (`json`).

  | Tipo em Python | Em JSON |
  |---|---|
  | `Path`, `PurePath` | texto (o caminho como o Windows mostra) |
  | `Enum` | o nome (`"INTERRUPTED"`) |
  | `timedelta` | microssegundos (inteiro, sem arredondamento) |
  | `datetime` | texto ISO 8601 |
  | `float` | número (o `json` do Python devolve o mesmo valor) |
  | tupla | lista |
  | registro | objeto, com os campos pelo nome |

  Cada aviso em JSON leva o campo `"kind"`. A leitura escolhe a classe por ele, num registro
  dos tipos conhecidos.
- **Teste:** para cada tipo de aviso (todos os do registro), um exemplo preenchido vai para JSON
  e volta igual. Um teste de arquitetura confere que nenhum campo de aviso usa um tipo fora da
  tabela.

**Ajuste no texto da spec:** o FR-004 falava em "campos de texto, números, valores sim/não e
listas". O resumo de uma execução (`RunReport`) tem registros dentro de registros (cada PDF, cada
página encontrada). Por isso, o FR-004 passa a dizer também "e registros compostos desses
valores". A exigência que importa continua a mesma: ida e volta pelo JSON sem perder nada.

**Motivo:**
- Os registros de `contracts.py` já são dados puros: hoje eles atravessam os processos (pickle)
  sem problema.
- Reaproveitá-los evita criar uma segunda versão de cada resultado só para os avisos, e evita
  ter que reescrever a apresentação do terminal a partir dela, o que arriscaria a saída idêntica
  (FR-006).

**Alternativas:**
- Avisos "achatados" (só contagens e textos prontos): a janela não conseguiria mostrar a tabela
  do `find` nem abrir um PDF encontrado. E o terminal teria que ser reescrito a partir deles.
- pydantic (já vem com o typer) ou outra biblioteca de serialização: dependência de fora do
  `shared`, para algo que 60 linhas da biblioteca padrão fazem.

## R3. Quais avisos existem

**Decisão:** um aviso para cada chamada que os pipelines fazem hoje ao `ConsoleUI` e ao
`FillConsole`. Assim, a apresentação no terminal fica uma tradução de um para um (R4). Mais os
avisos novos que a spec pede (início, andamento por página, "parando").

A lista completa, com os campos e exemplos em JSON, está no
[contrato](contracts/events.md). Em resumo:

| Aviso | Hoje no terminal |
|---|---|
| `run_started` | (novo; o terminal ignora) |
| `cloud_files_found` | `cloud_warning` |
| `processing_started` | `start` / `start_pages` |
| `page_progress` | (novo; o terminal ignora) |
| `file_finished` | `advance` |
| `survey_finished` | `survey_advance` |
| `fill_file_finished` | `pages_advance` |
| `processing_finished` | `finish` |
| `fill_estimated` | `estimate_lines` |
| `time_estimated` | `time_line` |
| `stopping` | (novo; o terminal ignora) |
| `run_finished` | `dry_run_table` + `summary`, ou `find_table` + `find_summary` |
| `fill_finished` | `fill_summary` |
| Pergunta `confirm_cloud_download` | (o terminal responde "sim") |
| Pergunta `confirm_ocr` | (o terminal responde "sim") |

O `run_finished` leva o `RunReport`, o código de saída (FR-001: o resumo final "com o código de
saída"; o JSON não leva o método `exit_code()`) e o que a apresentação do resumo usa além deles:
- `skip_cloud` efetivo (muda se a pergunta da nuvem foi respondida com "não");
- `dry_run`.

O termo e a pasta da tabela do `find` estão nas opções da execução, que quem chama já conhece.

**Motivo:** o FR-002 pede que tudo o que o terminal mostra venha dos avisos. Uma tradução de um
para um é a forma mais segura de garantir a saída idêntica, e o teste de ouro (R11) confere.

**Alternativas:** avisos mais genéricos (`message(text)`): a janela receberia o texto pronto do
terminal, o que só adia o problema.

## R4. O terminal como ouvinte

**Decisão:**
- **`report/console.py` e `report/fill_console.py` não mudam por dentro.** Os métodos que
  desenham continuam os mesmos.
- **Um adaptador novo,** `ConsoleListener` (`report/console_listener.py`), recebe os avisos e
  chama esses métodos:
  - é criado pela CLI com o contexto da execução: comando, verbosidade, termo e pasta do `find`,
    `files_only`;
  - `ask` responde `True` sem escrever nada.
- **O `RunAccumulator` sai de `report/console.py` para `report/accumulator.py`.** Ele monta o
  `RunReport` e não é apresentação.
- **`report/__init__.py` deixa de importar `console` e `fill_console`.** A CLI importa o
  `ConsoleListener` do submódulo. Sem isso, o `search`, ao importar `spdf.report` (para o
  acumulador e os CSV), importaria o Rich indiretamente, e a regra de arquitetura (R12) falharia.

**Motivo:** a saída idêntica (FR-006) é o maior risco da etapa. Não mexer no código que desenha
reduz esse risco ao adaptador, que é pequeno e testado pelo teste de ouro.

**Alternativas:** reescrever o `ConsoleUI` para receber avisos diretamente. É mais limpo a longo
prazo, mas mexe em 600 linhas de formatação de uma vez. Fica para quando houver motivo.

## R5. Pedido de cancelamento (`RunControl`)

**Decisão:**
- **O que é:** `RunControl`, no `shared`, guarda o pedido num `threading.Event` e sabe:
  - `cancel(reason)`: o motivo (`StopReason`) é `CANCEL` (botão), `INTERRUPT` (Ctrl+C) ou
    `LISTENER_ERROR`;
  - `cancelled` e `reason`: o primeiro pedido vale; os seguintes não mudam nada (FR-012).
- **Com vários processos (`-w > 1`):** o `run_tasks` cria um `multiprocessing.Event` e o entrega
  aos processos pelo `initializer`/`initargs` do `ProcessPoolExecutor`. Essa é a forma permitida
  de passar objetos de sincronização a processos no Windows, que cria processos novos (spawn) e
  não os herda prontos. O laço principal liga o pedido do `RunControl` a esse evento.
- **O laço principal** passa a esperar com `wait(..., timeout=0.1)`. A cada volta, ele confere o
  pedido, emite o andamento por página (R7) e o aviso "parando" (R8). Com um pedido:
  - para de mandar tarefas novas e cancela as que ainda não começaram;
  - continua recebendo os resultados das que estão em andamento, que terminam depois da página
    atual (R6);
  - fecha o pool sem esperar arquivos inteiros.
- **Ctrl+C:** o `KeyboardInterrupt` que chega ao laço principal vira `control.cancel("interrupt")`,
  e o laço continua recolhendo os resultados, em vez de sair. Um segundo Ctrl+C durante a parada
  é absorvido da mesma forma. Os processos continuam ignorando o Ctrl+C (`init_worker`).
- **Com um processo só (`-w 1`):** o trabalho roda no próprio processo, e a função do PDF confere
  o mesmo `RunControl` entre as páginas. Um `KeyboardInterrupt` no meio de um PDF (Ctrl+C, ou os
  testes atuais que o levantam) é pego pelo `run_tasks`: aquele PDF fica como interrompido, e
  nenhum outro começa.
- **Depois de recolher os resultados,** os pipelines conferem `control.cancelled`. Hoje eles
  dependem do `except KeyboardInterrupt`. O resto (marcar os não processados como interrompidos,
  `report.interrupted`, código 3) não muda.

**Motivo:**
- Um único caminho para o botão e para o Ctrl+C garante o "mesmo efeito" (FR-010) sem
  duplicar regras.
- `threading.Event` é o que a janela precisa: o botão roda em outra thread.
- O `multiprocessing.Event` é um semáforo do sistema, sem processo extra.

**Alternativas:**
- `multiprocessing.Manager().Event()`: cria um processo gerenciador a mais.
- Encerrar os processos à força (`terminate`): perderia a página em andamento, poderia deixar o
  cache do OCR pela metade e não dá o resumo das páginas lidas.
- Mandar um sinal aos processos: o Windows não tem um sinal que o Python entregue a um processo
  específico do pool.

## R6. Parar depois da página em andamento

**Decisão:**
- **Onde se confere:** `process_file`, `process_listed` e `fill_file` conferem o pedido **antes
  de ler cada página**, mas só quando há OCR (o `OcrContext` existe). Sem OCR, a conferência fica
  entre arquivos (FR-010a), porque um PDF com texto é lido em frações de segundo.
- **O que devolvem com um pedido:** um resultado com
  `failure=FileFailure(rel, FailureReason.INTERRUPTED)`, **sem `detail`**, para o relatório e o
  resumo mostrarem exatamente o texto de hoje para interrompidos. O log registra a página em que
  parou (`interrupted <arquivo> page=59 of=100`).
- **Por que nada se perde:**
  - **Sem resultado parcial:** um resultado com `failure` não tem `matches`, então o `extract`
    não gera PDF parcial daquele arquivo (FR-010b) e o `find` não lista páginas dele.
  - **`fill`:** o `FillFileResult` parcial leva `pages_done` e `text_bytes` das páginas já
    guardadas, com a falha `INTERRUPTED`; o `_interrupted_tasks` já não repete um arquivo que
    tem falha.
  - **OCR guardado por página:** o cache já guarda o texto **por página** (arquivo + página +
    motor + dpi + orientação), com a impressão digital do arquivo. A execução seguinte encontra as
    páginas 1 a 59 guardadas e só faz OCR das 60 a 100. Isso já vale hoje para qualquer página
    lida; o teste novo confere com o cancelamento no meio do arquivo (SC-005b).
- **Quanto tempo leva:** o tempo para parar passa a ser o de uma página de OCR por processo. Com
  o motor do Windows, abaixo de 1 s na prática, dentro da meta de 5 s (SC-005a).

**Motivo:** a decisão D da clarificação; o cache por página torna a parada no meio segura.

**Alternativas:** dividir cada PDF em várias tarefas de algumas páginas. Também pararia mais
cedo, mas muda a ordem dos resultados, a contagem por arquivo e o OCR por orientação, que aprende
dentro do processo.

## R7. Andamento por página

**Decisão:**
- **Transporte:** com vários processos, um `multiprocessing.Queue` entregue pelo `initargs`,
  como o evento do R5:
  - os processos põem tuplas pequenas: `(arquivo relativo, página, lidas, total)`;
  - o laço principal esvazia a fila a cada volta e emite `page_progress`;
  - os processos chamam `cancel_join_thread()` no início, para nunca travarem ao sair com
    mensagens na fila: o andamento é informativo e pode se perder no fim.
- **Com um processo só:** o andamento vai direto ao emissor.
- **Quando é emitido:**
  - só para arquivos lidos com OCR (decisão B da clarificação);
  - no máximo um a cada 0,25 s por processo, mais o da última página do arquivo, para não
    inundar a janela num lote em que o OCR está ligado mas a maioria das páginas tem texto.
- **O total de páginas:**
  - no `extract` e no `find`, `iter_page_groups` (extração) ganha um parâmetro opcional
    `on_total`, chamado com o número de páginas quando o PDF é aberto. A extração continua sem
    saber de avisos;
  - no `extract --from-csv`, o total são as páginas pedidas pela lista;
  - no `fill`, são as páginas da tarefa.
- **Ordem:** um `page_progress` que chega depois do `file_finished` do mesmo arquivo (a fila e o
  resultado viajam por canais diferentes) é descartado.

**Motivo:** os avisos ficam na thread da execução, em ordem e um de cada vez (FR-003), sem
thread extra no processo principal.

**Alternativas:**
- Uma thread que lê a fila e chama o ouvinte: avisos em paralelo com os de arquivo terminado
  quebrariam a ordem e exigiriam travas no ouvinte.
- `Manager().Queue()`: um processo a mais.
- `SimpleQueue`: bloqueia o processo quando o canal enche, sem a opção de não esperar ao sair.

## R8. O aviso "parando"

**Decisão:** a thread da execução emite `stopping(reason)` na primeira vez que percebe o pedido:
- **com vários processos:** na volta seguinte do laço (até 0,1 s);
- **com um processo só:** na próxima conferência entre páginas.

O terminal ignora o aviso (FR-010c).

**Motivo:** o aviso sai da mesma thread que os outros, então nunca chega fora de ordem nem depois
do resumo. Com o motor do Windows, a meta de 1 s (SC-005a) é cumprida nos dois casos. A janela
pode, além disso, mostrar "parando..." no próprio clique.

**Alternativas:** emitir o aviso na thread do botão: chamaria o ouvinte em paralelo com a
execução.

## R9. Perguntas de confirmação

**Decisão:** `ask(question)` é chamado em dois pontos. O pipeline espera a resposta (a janela
pode demorar o quanto a pessoa quiser).

| Pergunta | Quando | Não é feita quando | "Não" vale como |
|---|---|---|---|
| `confirm_cloud_download(count, bytes)` | Logo depois do `cloud_files_found`, antes de processar | Não há arquivo só na nuvem, ou `--skip-cloud` | `--skip-cloud`: os arquivos viram `CLOUD_SKIPPED`, e o `skip_cloud` do `run_finished` fica verdadeiro |
| `confirm_ocr(pages, bytes, seconds)` | No `fill`, depois do `time_estimated`, antes do OCR das páginas restantes | `--dry-run`, ou nada falta depois da amostra | `--dry-run`: o `FillReport` sai com `dry_run=True` e `declined=True` |

- **Cancelamento durante a pergunta:** depois do `ask`, o pipeline confere o `RunControl`. Se
  houve pedido, a execução termina como interrompida (código 3), sem começar a etapa (edge case
  da spec).
- **No terminal:** o `ConsoleListener` responde `True` na hora. A linha da nuvem continua saindo
  pelo `cloud_files_found`, como hoje.
- **Campo novo:** `FillReport.declined` existe só para a janela saber o motivo. O terminal nunca
  o vê verdadeiro.

**Motivo:** reaproveitar opções que já existem e estão testadas (FR-015), sem estado novo no
resumo.

**Alternativas:** cancelar a execução no "não": perderia o resultado útil do levantamento e da
amostra, e a nuvem pulada viraria uma interrupção sem motivo.

## R10. Erro no ouvinte

**Decisão:**
- **No emissor:** um componente do `search` (`EventEmitter`, em `pipeline_common.py`) chama o
  ouvinte. Se `notify` ou `ask` levantar uma exceção (que não seja `KeyboardInterrupt`), o
  emissor:
  - registra no log `listener-error` com a exceção;
  - chama `control.cancel("listener_error")`;
  - para de chamar aquele ouvinte;
  - guarda a exceção.
- **No pipeline:** termina como numa interrupção (R5) e, no fim, levanta
  `ListenerError(original)`.
- **Na CLI:** escreve `✖ Erro ao mostrar o andamento: <tipo>: <mensagem>` na saída de erro e
  termina com o código 3.

**Motivo:** garante o FR-017 (sem processos sobrando, entrada intacta, causa visível) com o
caminho de interrupção que já é testado.

**Alternativas:** ignorar o erro e seguir: o resultado seguiria sem ninguém ver, contra o
Princípio III.

## R11. Saída idêntica: teste de ouro

**Decisão:**
- **Antes de mudar qualquer código** (primeira tarefa), um teste grava a saída da 0.9.0 num
  conjunto de referência, guardado em `tests/golden/`:
  - os quatro comandos;
  - os modos normal, `-q`, `-v`, `--dry-run` e `--log`;
  - com e sem OCR (motor falso dos testes);
  - com falhas (protegido, corrompido), arquivos simulados só na nuvem, `--skip-cloud`,
    `--fuzzy`, `--files-only` e a lista com linhas inválidas;
  - pelo menos 30 execuções.
- **O que o teste compara:** o texto da saída padrão e da de erro, o código, os nomes dos arquivos
  gerados, o `relatorio.csv`, a lista do `find` e o log.
- **Normalizações:**
  - datas;
  - tempo decorrido ("em 1,2 s");
  - a pasta temporária (vira `<TMP>`);
  - o nome com data da pasta de resultado.
- **Interrupção, sem depender do tempo:** usa o mesmo truque de `test_interrupt.py`
  (`KeyboardInterrupt` num arquivo escolhido, com `-w 1`).
- **Sem terminal:** a saída é capturada sem terminal (como num agendador). As barras do Rich são
  temporárias e não entram na comparação.
- **Depois da refatoração,** o mesmo teste compara com os arquivos gravados. Eles nunca são
  regravados nesta etapa.
- **Testes atuais que chamam `run_*` direto e conferem a saída** passam a passar um
  `ConsoleListener` (só a chamada muda; as mensagens esperadas não, SC-001).

**Motivo:** os testes atuais conferem mensagens importantes, mas não a saída inteira em todos os
modos. O teste de ouro é a prova do FR-006 e do SC-002.

**Alternativas:** comparar com uma instalação da 0.9.0 lado a lado. Depende de duas instalações
e é mais lento; o arquivo gravado é a mesma prova, versionada.

## R12. Regras de arquitetura

**Decisão:** um contrato novo do import-linter (tipo `forbidden`):
- **Origem:** `spdf.search`, `spdf.shared`, `spdf.extraction` e as outras camadas de filtro;
- **Destino proibido:** `spdf.report.console`, `spdf.report.fill_console`,
  `spdf.report.console_listener` e `rich`;
- só `spdf.cli` e o próprio `spdf.report` podem importá-los.

Um teste confere ainda que `spdf.shared.events` só usa a biblioteca padrão e
`spdf.shared.contracts`.

**Motivo:** FR-018 e Princípio VI. A janela (013) depende de o `search` não puxar o terminal.

**Alternativas:** um teste com AST próprio. O import-linter já está na suíte e pega importações
indiretas.

## R13. Ctrl+C fora do processamento

**Decisão:** o Ctrl+C durante a descoberta dos arquivos, o levantamento do `fill` ou a gravação
do resultado continua como hoje:
- a descoberta e a gravação não têm tratamento próprio;
- o levantamento do `fill` já é coberto.

O cancelamento pelo botão, por outro lado, é conferido também na descoberta (a cada arquivo descoberto): os
arquivos já descobertos aparecem como interrompidos (edge case da spec).

**Motivo:** FR-011: o Ctrl+C mantém as mensagens de hoje. Mudar o Ctrl+C na descoberta seria
comportamento novo, sem pedido.

**Alternativas:** levar o Ctrl+C para o `RunControl` em toda a execução. Fica para depois, se
houver motivo.

## R14. Desempenho

**Decisão:**
- **O que custa:**
  - conferir o evento entre páginas: uma consulta a um semáforo;
  - mandar o andamento: no máximo 4 mensagens por segundo por processo, só com OCR;
  - o `wait` com 0,1 s: não atrasa os resultados, que acordam a espera na hora.
- **Medida:** o benchmark existente (`tests/benchmark/test_throughput.py`), antes e depois, para
  o SC-007 (no máximo 5% a mais).

**Motivo:** a busca sem OCR não ganha mensagem nenhuma por página.

## R15. Versão, ADR e documentação

**Decisão:**
- **Versão 0.10.0.** Não há funcionalidade nova para o usuário, mas o Ctrl+C fica mais rápido
  (comportamento) e nasce a interface interna que a 013 usa.
- **ADR 0018, "Eventos, cancelamento e confirmação nos pipelines":**
  - o ouvinte no `shared`;
  - o terminal como adaptador;
  - parar por página;
  - JSON garantido por teste, sem opção.
- **Documentação:**
  - `docs/ARQUITETURA.md`: a seção do pipeline, com os avisos e o ouvinte, e uma regra nova em
    Fitness functions;
  - `docs/CLI.md`: no Ctrl+C, "para depois da página em andamento";
  - `CHANGELOG.md`;
  - `docs/ROADMAP.md`.

**Motivo:** a constituição pede ADR para decisões de arquitetura; o SemVer, MINOR para mudança de
comportamento compatível.
