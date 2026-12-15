# Research: Interface de janela (013)

Decisões técnicas do [plano](plan.md). Cada item tem **Decisão**, **Motivo** e **Alternativas**.
O que é visual (telas, textos, cores) já está decidido nos [esboços](design/esbocos.html) e no
[protótipo](design/prototipo/README.md), aprovados pelos colegas; aqui fica o que está por baixo.

## Ponto de partida (código da 0.10.0)

| Onde | Hoje |
|---|---|
| `search/` | `run_extract`, `run_find`, `run_extract_list` e `run_fill` recebem `listener` e `control` (012). As regras da configuração (`config_admin.py`), da lista (`list_plan.py`) e do OCR (`ocr_admin.py`) já não dependem da CLI |
| `shared/events.py` | Avisos, perguntas, `RunControl`, `ListenerError` e a conversão para JSON (`event_to_json`), feitos para a janela |
| `cli/app.py` | `_prepare` confere as opções **e** monta o `ExtractOptions`/`FindOptions` (resolve a configuração, o modo, os processos). Essa montagem é o que a janela precisa repetir igual |
| `config/keys.py` | 8 chaves (`ocr.*`, `fuzzy.*`), tipos `BOOL`, `INT_RANGE`, `CHOICE`, `SIZE`, `ENGINE_NAME` |
| `search/pipeline_common.py` | Com `workers == 1`, os PDFs são lidos **no próprio processo**; a exportação é sempre no processo principal |
| `packaging/windows/freeze.py` | Uma lista de executáveis com um item; a ADR 0015 já prevê `spdf-gui` (base `gui`) na mesma pasta |
| Design | Protótipo em HTML, CSS e JavaScript puros, sem biblioteca e sem etapa de build, separado em tokens, componentes, telas, ações e dados fictícios, já pensado para virar a janela |

## R1. Tecnologia da janela

**Decisão:** **pywebview** (BSD-3-Clause) com o **WebView2** (o motor do Edge, que já vem no
Windows). A tela é a do protótipo: HTML, CSS e JavaScript puros, servidos de arquivos do pacote.
O Python fica com tudo o que não é tela.

**Motivo:**
- **Abertura medida** (spike de 2026-12-10, i5-14600KF, mediana de 5 execuções, desde o início
  do processo):

  | | Janela aparece | Tela pronta | spdf carregado por trás | 1ª execução (tela pronta) |
  |---|---|---|---|---|
  | pywebview pelo Python | 0,57 s | 0,77 s | 0,87 s | 2,07 s |
  | **pywebview empacotado** | **0,52 s** | **0,73 s** | **0,80 s** | **1,41 s** |
  | Tkinter empacotado | 0,10 s | 0,10 s | 0,24 s | 0,49 s |

  Os 0,73 s ficam bem abaixo dos 2 s do SC-002. Falta medir num computador do escritório
  (quickstart, item 9).
- **Reaproveita o design aprovado:** os tokens, os componentes e as telas do protótipo passam
  para a janela quase como estão.
- **Empacota sem ajuste:** o pythonnet, que era o maior risco, passou pelo cx_Freeze sem mudança;
  o pywebview acrescenta cerca de 3 MB ao executável.
- **Encaixe com a 012:** os avisos já viram JSON (`event_to_json`), o formato que a página recebe.
- **Licenças:** pywebview BSD-3-Clause; pythonnet, clr-loader, proxy-tools e bottle MIT; cffi
  MIT-0; pycparser BSD-3-Clause; typing-extensions PSF-2.0. As DLLs do SDK do WebView2 que vêm no
  pacote do pywebview (`Microsoft.Web.WebView2.Core.dll`, `WinForms.dll` e `WebView2Loader.dll`,
  1.0.3856.49) têm uma licença da Microsoft de três cláusulas, no estilo BSD-3-Clause (conferida
  na ADR 0019; o texto vai para a pasta `licencas` e a origem para
  `packaging/license-overrides.toml`). O
  WebView2 Runtime é do Windows e não vai no pacote.

**Alternativas:**

| Opção | Por que não |
|---|---|
| Tkinter | Abre 0,6 s antes, mas tem aparência datada: o design aprovado (cores, cartões, foco, tema escuro) teria que ser redesenhado à mão, widget por widget |
| PySide6 / Qt | LGPL e cerca de 100 MB a mais no pacote; um segundo jeito de desenhar, diferente do protótipo |
| Flet (Flutter) | Outro motor de desenho e outro processo; o protótipo não seria reaproveitado |
| NiceGUI | Sobe um servidor web local: outro programa da máquina poderia acessar a porta, e os dados são pessoais (Princípio II) |
| Tauri, Electron, WinUI/WPF | Outra linguagem (Rust, JavaScript, C#) e outro ecossistema para manter; Electron leva um Chromium inteiro (100 MB+) |

## R2. WebView2 Runtime

**Decisão:** a janela exige o **WebView2 Runtime** e nunca cai para o motor antigo (MSHTML, do
Internet Explorer).
- `spdf-gui` força `gui="edgechromium"`.
- Antes de criar a janela, confere se o runtime está instalado (chave
  `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` do EdgeUpdate, em HKLM e HKCU, com a versão `pv`).
- Sem ele, mostra uma caixa de mensagem do Windows (`MessageBoxW`, sem pywebview) explicando que
  falta o "Microsoft Edge WebView2 Runtime", onde baixá-lo da Microsoft e que a linha de comando
  continua funcionando; e sai com o código 1.

**Motivo:** o runtime vem no Windows 11 e foi distribuído ao Windows 10 pelas atualizações, mas
pode faltar num Windows 10 desatualizado. O MSHTML não roda o CSS e o JavaScript do design, então
cair para ele daria uma janela quebrada em vez de uma explicação.

**Alternativas:** levar o runtime fixo no pacote (Fixed Version, cerca de 150 MB) — desproporcional
para um caso raro; instalar o runtime sozinho — exige baixar da internet e, às vezes,
administrador.

## R3. Carregar a tela sem rede

**Decisão:** a página é carregada por um endereço `file://` apontando para
`spdf/gui/web/index.html`, com `http_server=False`.
- Com `file://`, o pywebview **não** sobe o servidor HTTP local (conferido no código do pywebview
  6.2.1: `is_local_url` é falso para `file://`). Nenhuma porta é aberta.
- Os scripts são clássicos (sem módulos ES), como no protótipo, e funcionam em `file://`.
- Tudo o que a tela usa (fontes do sistema, ícones desenhados em SVG, CSS, JS) vem no pacote.
- Os dados (termos, caminhos, imagens das páginas) passam **só pela ponte** do pywebview (R4),
  dentro do processo, nunca por rede.
- Um teste de arquitetura confere que nenhum arquivo de `web/` cita `http://`, `https://` ou
  `//` em `src`, `href`, `url()` ou `import` (FR-031).

**Motivo:** Princípio II e FR-031. Sem porta local, nenhum outro programa da máquina consegue ler
o que a janela mostra.

**Alternativas:** o servidor HTTP do pywebview (bottle) numa porta aleatória — uma porta aberta
com dados pessoais; HTML embutido numa string (`html=`) — perde a organização em arquivos e
dificulta testar a tela no navegador.

## R4. Ponte entre a tela e o Python

**Decisão:** a tela chama o Python pelo `js_api` do pywebview, e os avisos de uma execução
**nunca** são empurrados para a tela. Só dois eventos do Windows, raros e causados pela pessoa,
chamam a tela pelo `evaluate_js`: fechar a janela (R5) e soltar uma pasta (R16).
- **Chamadas da tela:** cada método da classe `GuiApi` (`spdf.gui.api`) vira
  `window.pywebview.api.<método>(...)`, que devolve uma Promise. O pywebview roda cada chamada
  numa thread própria, então uma chamada demorada não trava a tela. Os nomes e formatos estão no
  [contrato da ponte](contracts/bridge.md).
- **Avisos de uma execução por espera longa:** enquanto há uma execução, a tela chama
  `next_events(run_id, after)` em laço. O Python devolve **na hora** os avisos acumulados ou, se
  não há nenhum, espera até 0,25 s por um. Assim a tela recebe os avisos em lotes, no ritmo dela,
  sem consultas inúteis quando nada acontece.
- **Lotes enxutos:** de vários `page_progress` do mesmo PDF num lote, só vai o último; os demais
  avisos vão todos, na ordem. Cada lote leva também o estado da execução (rodando, aguardando
  resposta, parando, terminada).
- **Erros:** um erro conhecido vira `{"error": {"code": ..., "field": ..., "params": ...}}`; um
  erro inesperado grava o arquivo de detalhes (R12) e vira `{"error": {"code": "unexpected",
  "details_file": ...}}`. Nada de texto técnico vai para a tela (FR-028).
- **Textos:** o Python manda códigos e dados; os textos em português ficam na tela (`textos.js`),
  com os mesmos termos da CLI (FR-004). Um teste confere que todo `FailureReason` e todo código
  de erro da ponte tem texto.

**Motivo:**
- **Sem disputa de threads:** empurrar avisos com `window.evaluate_js` exigiria marcar a thread
  da tela a cada aviso e lidaria mal com rajadas (milhares de `file_finished` numa pasta grande
  sem OCR). Na espera longa, quem dita o ritmo é a tela, que desenha um lote por quadro.
- **Latência baixa:** um aviso chega em até um quadro depois de acontecer; o "Parando…" aparece
  na hora, porque é a própria tela que o mostra ao clicar (SC-004).
- **Mesmo JSON da 012:** a tela recebe exatamente o `event_to_json` de cada aviso.

**Alternativas:**

| Opção | Por que não |
|---|---|
| Empurrar cada aviso com `evaluate_js` | Uma chamada à thread da tela por aviso; rajadas travam a tela (SC-005) |
| Consultar a cada X ms (polling simples) | Atraso fixo ou consultas inúteis; a espera longa dá os dois sem custo |
| WebSocket ou servidor local | Abre porta (R3) |

## R5. A execução na janela

**Decisão:** cada janela tem uma `RunSession` (`spdf.gui.runs`) com **uma execução por vez**
(FR-015).
- **Thread:** a execução roda numa thread própria do processo da janela, chamando o mesmo
  `run_extract` / `run_find` / `run_extract_list` / `run_fill` da CLI, com um `GuiListener` e um
  `RunControl`.
- **GuiListener:** `notify` põe o aviso numa fila (com o número de sequência) e acorda quem espera
  em `next_events`; nunca desenha nada.
- **Perguntas:** `ask` publica a pergunta na fila (com um `question_id`), marca o estado
  "aguardando resposta" e espera a resposta da tela (`answer(question_id, yes)`). Se a janela for
  fechada durante a pergunta, a resposta é "não" e a execução é parada.
- **Parar:** `stop(run_id)` chama `control.cancel(StopReason.CANCEL)`. A 012 cuida do resto
  (parada por página, nenhum PDF parcial, resultado gravado).
- **Fechar a janela durante uma execução (FR-014):** o evento `closing` do pywebview cancela o
  fechamento e pede à tela a confirmação. Confirmado, a sessão para a execução, espera a thread
  terminar (com OCR, até 5 s: SC-004) mostrando "Parando…" e só então fecha a janela.
- **Erros antes de começar:** o que a 012 levanta antes do `run_started` (`GuardViolation`,
  `FillUsageError`, `FillCapacityError`, cache em uso) vira um aviso final de erro conhecido da
  sessão, com o código para a tela; o `ListenerError` não acontece, porque o `GuiListener` só
  enfileira.
- **Fim:** o `run_finished` / `fill_finished` da 012 leva o relatório inteiro; a sessão só
  acrescenta o caminho da pasta do resultado e o do relatório, para os botões "Abrir".

**Motivo:** a 012 já fez o difícil (avisos, parada, perguntas). A janela só precisa ser mais um
ouvinte, como previsto na ADR 0018. A thread separada mantém a tela respondendo (SC-005).

**Alternativas:** rodar a execução num processo separado da janela — isolaria um travamento do
PDFium, mas exigiria passar os avisos e o pedido de parada entre processos, o que a 012 já faz por
dentro com os processos auxiliares; com `-w 1`, a leitura no próprio processo é a mesma da CLI.

## R6. As mesmas opções que a CLI

**Decisão:** a montagem das opções sai da CLI e vai para o `search`, num módulo novo
`search/requests.py`.
- `SearchRequest` (dataclass): o que a pessoa escolheu, em valores já tipados (termo, modo,
  pasta dos PDFs, destino, subpastas, filtros, nuvem, uma página por arquivo, relatório, OCR
  ligado/desligado/forçado, motor, resolução, orientação, aproximada e limiar, processos, log).
- `prepare_extract(request)` e `prepare_find(request)`: resolvem a configuração
  (`effective_extract_settings`), conferem o termo (`validate_target`), a pasta dos PDFs, o destino
  (`InputGuard`), o log e os processos, e devolvem o `ExtractOptions` / `FindOptions` pronto. Um
  problema vira `SearchUsageError(field, code, message)`: `field` e `code` para a janela;
  `message`, o texto exato de hoje para a CLI.
- `cli/app.py::_prepare` passa a montar um `SearchRequest` e chamar essas funções; a CLI continua
  mostrando `message` e saindo com 2. O teste de ouro (`tests/golden`) prova que a saída não muda.
- A janela monta o `SearchRequest` a partir do formulário (`spdf.gui.form`), sem conhecer as
  opções da CLI.

**Motivo:**
- **SC-003 por construção:** com as mesmas escolhas, a janela e a CLI chamam o mesmo
  `prepare_extract` e o mesmo `run_extract`; o resultado só pode ser o mesmo. Um teste compara as
  opções montadas pelos dois caminhos e as pastas de resultado (R17).
- **Memória do projeto:** a lógica comum não fica na CLI (a janela não pode importar `spdf.cli`).

**Alternativas:** a janela montar o `ExtractOptions` sozinha — duas cópias das regras, que se
desencontram com o tempo; a janela chamar a CLI por linha de comando — perde os avisos, a parada e
as perguntas da 012.

## R7. Revisar, salvar e extrair as marcadas

**Decisão:**
- **"Revisar antes de extrair"** roda o `run_find` (`prepare_find`), e a lista da janela vem do
  `RunReport` final (uma linha por página encontrada, todas marcadas).
- **"Extrair as marcadas"** monta, **em memória**, uma lista do `find` só com as linhas marcadas e
  roda o `run_extract_list`, exatamente como `extract --from-csv` com essa lista (FR-017). Para
  isso, o `discovery` ganha `table_from_rows(rows, list_dir)` (as mesmas `ListRow` que o
  `read_list` produz) e o `search` expõe `plan_from_rows(...)`, que chama o `build_list_plan` de
  hoje. Nada é gravado em disco no caminho.
- **"Salvar lista…"** grava com o mesmo `write_find_csv` do `find --csv`, a partir de um
  `RunReport` filtrado só com as páginas marcadas (FR-018), pelo `search` (`save_find_list`). O
  nome nunca sobrescreve: a caixa "Salvar como" do Windows pergunta, e a ponte recusa um arquivo
  existente.
- **"Abrir lista…"** lê o arquivo com o `read_list` e o `build_list_plan` de hoje e **confere na
  hora** com o `run_extract_list` em modo de simulação (`dry_run=True`), com andamento e Parar. As
  páginas que conferem entram na lista, todas marcadas; as linhas inválidas e as que não conferem
  mais vão para o aviso, antes de extrair (FR-018, clarificação de 2026-12-11).

**Motivo:** reaproveita os pipelines da 007 e da 010 sem regra nova, e o resultado da janela é,
por definição, o do `extract --from-csv` com a lista das marcadas.

**Alternativas:** gravar um CSV temporário para extrair as marcadas — dados pessoais em disco sem
necessidade; uma conferência própria da janela — regra duplicada.

## R8. Ver a página: processo de prévia e zoom

**Decisão:** as páginas são desenhadas num **processo de prévia** separado, sob demanda, no
tamanho que a tela precisa.
- **Processo próprio:** um processo (`multiprocessing`, *spawn*), aberto em segundo plano logo
  depois de a janela aparecer e fechado com ela. A janela conversa com ele por um `Pipe`.
- **Pedido:** `render_page(path, page, width_px, highlight)` → o processo abre o PDF **só para
  leitura** (pypdfium2), desenha a página na largura pedida e acha os retângulos do destaque (R9). O próprio processo codifica em **JPEG** (qualidade 85, Pillow): só a
  imagem pronta passa pelo `Pipe`, e a janela não gasta tempo com ela. A tela a recebe como
  `data:image/jpeg;base64,...` pela ponte.
- **Largura pedida:** a largura em pixels da vista × `devicePixelRatio`, com o lado maior limitado
  a 4.096 px (a 400% numa tela comum, a página fica nítida o bastante para ler; acima disso, a
  tela estica a imagem que já tem).
- **Zoom na tela, desenho depois:** cada passo de zoom muda a escala da imagem na hora (CSS, como
  no protótipo) e pede uma imagem nova 200 ms depois do último passo. Só o pedido mais recente
  vale: os anteriores ainda na fila são descartados.
- **Arquivo que sumiu:** o processo devolve `missing`, e a tela explica que o arquivo não está
  mais lá (US4, cenário 4). Um PDF com senha ou corrompido devolve `unreadable`.
- **Nada é gravado:** a imagem fica só na memória; nem cache em disco.

**Motivo:**
- **O PDFium não aceita duas threads:** a ADR 0009 registra que o pypdfium2 não é thread-safe. Com
  `-w 1` e na exportação, a execução usa o PDFium no processo da janela; desenhar uma prévia ao
  mesmo tempo, em outra thread, poderia derrubar a janela. No processo de prévia, não há disputa.
- **Isolamento:** um PDF que trave o PDFium derruba só o processo de prévia, que é reaberto no
  pedido seguinte.
- **SC-013 (2 s):** o processo já está aberto e com o pypdfium2 carregado quando a primeira
  página é pedida; desenhar uma página A4 em ~1.600 px e codificar em JPEG leva bem menos de 1 s
  (medir no quickstart, item 7).
- **Nitidez com zoom (FR-020):** a imagem é refeita na resolução do zoom, em vez de esticada.

**Alternativas:**

| Opção | Por que não |
|---|---|
| Desenhar na thread da chamada, com uma trava global | Exigiria pôr a mesma trava em todo uso do PDFium dentro dos pipelines |
| Desenhar a página inteira uma vez em alta resolução | Uma página a 400% tem ~14 milhões de pixels: lenta e pesada para passar pela ponte |
| Ladrilhos (tiles) como num mapa | Mais complexo; a página inteira na largura da vista já atende ao SC-013 |
| PNG feito à mão com `zlib` | Páginas escaneadas ficariam com vários MB; o JPEG fica com uma fração |
| Arquivos de imagem temporários com endereço `file://` | Imagens de documentos com dados pessoais em disco |

**Pillow** (MIT-CMU, compatível com MIT) já está no `uv.lock` (13.0.0, trazido pelo reportlab no
grupo dev); passa a ser dependência do extra `gui`.

## R9. Destaque do termo na página

**Decisão:**
- **Páginas com texto:** o processo de prévia lê o texto da página com o PDFium
  (`get_text_range`, em que cada posição da string é um caractere do PDFium), acha as posições do
  termo com a mesma regra da busca e pede ao PDFium os retângulos desses caracteres
  (`count_rects`/`get_rect`). Os retângulos voltam em frações da página (0 a 1), já com a rotação
  da página aplicada, então servem para qualquer zoom.
- **Mesma regra da busca:** o `matching` ganha `locate(mode, target, threshold, text)`, que devolve
  os trechos `(início, fim)` encontrados no texto original, usando os comparadores de hoje
  (normalizado, exato, regex e aproximado), que já calculam essas posições por dentro.
- **Páginas lidas pelo OCR:** o texto guardado não tem posições (a API dos motores, em
  `shared/ocr.py`, devolve só o texto, e o cache guarda só o texto). Essas páginas aparecem sem
  destaque, abertas no topo e ajustadas à largura, com o trecho lido no cabeçalho ("quando
  possível", FR-020).
- **Sem destaque achado** (ex.: texto com caracteres que o PDFium separa de outro jeito): a página
  aparece igual, sem destaque. Nunca é erro.

**Motivo:** o destaque segue a regra que encontrou a página, inclusive a aproximada; e o caso sem
posições não exige mudar a API dos plugins nem o cache.

**Alternativas:** guardar as posições das palavras do OCR — muda a API dos motores e o formato do
cache, fora do escopo; destacar com a busca do próprio PDFium (`FPDFText_Find`) — não conhece a
busca normalizada nem a aproximada.

## R10. Chave `run.workers`

**Decisão:** a chave nova se chama **`run.workers`** (a spec dizia `workers`; as chaves do
`spdf config` têm a forma `seção.chave`, FR-024 da 009).
- Valores: `auto` (padrão: um processo por núcleo, como o `-w` omitido) ou um inteiro ≥ 1, os
  mesmos limites do `-w`.
- Um tipo de valor novo, `ValueKind.WORKERS`, com a conversão e a mensagem de valor inválido.
- Vale para `extract`, `find`, `extract --from-csv` e `ocr fill` quando o `-w` não é passado; o
  `-w` vale por cima, só naquela vez. A resolução entra no `prepare_extract`/`prepare_find` (R6) e
  no preparo do `fill`.
- A janela mostra "Usar vários processos" com "Automático (N)" e um número.
- `docs/CLI.md` ganha a chave na tabela do `spdf config` e a frase no `--workers`.

**Motivo:** é a única mudança da linha de comando além de `spdf gui` (Assumptions da spec), e o
nome segue o padrão das outras chaves. "run" é a seção do que vale para toda execução.

**Alternativas:** `workers` sem seção — fura a regra `seção.chave`; `ocr.workers` — os processos
valem também sem OCR; uma preferência só da janela — recusada na clarificação de 2026-12-11.

## R11. Os dados da janela

**Decisão:** tudo o que é só da janela fica em **`%LOCALAPPDATA%\spdf\janela\`** (perfil local, não
sincronizado), com `SPDF_GUI_DIR` para os testes (como `SPDF_CACHE_DIR`):

| Caminho | O que guarda | Apagar |
|---|---|---|
| `janela.json` | Preferências só da janela: tema (`sistema`, `claro`, `escuro`), "Lembrar os últimos termos", log completo ligado | "Voltar ao padrão" de cada uma |
| `historico.json` | Últimas 10 pastas dos PDFs, 10 de destino e 10 termos, mais recentes primeiro | "Apagar histórico"; desligar "Lembrar os últimos termos" apaga os termos guardados |
| `erros\` | Detalhes de erro (R12) | "Apagar registros" |
| `logs\` | Logs completos, se ligados (R12) | "Apagar registros" |
| `webview\` | Pasta de dados do próprio WebView2 (`storage_path`, com `private_mode=False`): só arquivos do motor, nenhum conteúdo de documento | "Apagar registros" marca para apagar na próxima abertura (em uso enquanto a janela está aberta) |

- **Por que local e não `%APPDATA%`:** os termos são nomes de funcionários; o `%APPDATA%` pode ser
  sincronizado por perfis móveis. A configuração (`config.toml`, sem dados pessoais) continua no
  `%APPDATA%` e é a mesma da CLI (FR-024, ADR 0012).
- **Formato:** JSON com `"versao": 1`, gravado de forma atômica (arquivo temporário na mesma pasta
  + troca), como o `config.toml`. Um arquivo ilegível é ignorado (e trocado por um novo ao gravar),
  sem travar a janela (FR-027).
- **Pasta que sumiu** no histórico: aparece como indisponível nas sugestões e não é escolhida.
- **Destino da primeira vez:** `Documentos\SearchPDF`, com a pasta Documentos pedida ao Windows
  (`SHGetKnownFolderPath(FOLDERID_Documents)`, que acompanha o redirecionamento para o OneDrive),
  criada só ao gravar o primeiro resultado. Depois, a última pasta de destino do histórico.
- **Store (014):** é a mesma `%LOCALAPPDATA%\spdf`, que a ADR 0016 já tira da virtualização.

**Motivo:** Princípio II (no perfil, apagável pela própria janela), FR-026 (histórico separado da
configuração) e a clarificação de 2026-12-14 (tema fora do `spdf config`). Uma pasta fixa para o
WebView2 evita que cada abertura deixe uma pasta nova no Temp e facilita a 014.

**Alternativas:** guardar o tema no `config.toml` — recusado na clarificação; histórico no
`%APPDATA%` — poderia sair da máquina num perfil móvel; WebView2 em modo privado (pasta temporária
a cada abertura) — sobras no Temp e primeira abertura sempre fria.

## R12. Registros técnicos (FR-028, FR-032 a FR-034)

**Decisão:** um módulo `spdf.gui.records`.
- **Detalhes de erro:** todo erro inesperado (na ponte, na execução, no processo de prévia) grava
  `erros\erro-AAAAMMDD-HHMMSS.txt` com a versão, a edição, o Windows, a operação e o traceback. A
  tela mostra a mensagem simples e o link "Ver detalhes", que abre o arquivo no Bloco de Notas
  (`os.startfile`).
- **Mesmo erro em seguida:** se o último arquivo tem o mesmo tipo, mensagem e lugar do traceback,
  ele ganha uma linha "Aconteceu de novo em …" e a contagem, em vez de um arquivo novo.
- **Log completo:** com a preferência ligada, cada execução recebe `log_file =
  logs\log-AAAAMMDD-HHMMSS.txt`, e o pipeline grava o mesmo conteúdo do `--log` (FR-032).
- **Limites:** no máximo 10 arquivos em cada pasta (o mais antigo sai ao gravar um novo); os de
  mais de 30 dias são apagados ao abrir a janela (SC-015).
- **Espaço e apagar:** as preferências mostram o espaço das duas pastas e "Apagar registros".
- **Falha ao gravar** (pasta sem permissão, disco cheio): a mensagem do erro aparece mesmo assim,
  sem o link, e nada trava (FR-034).

**Motivo:** a colega nunca vê texto técnico, e quem dá suporte tem o detalhe; os limites impedem
que um PDF problemático encha o disco.

**Alternativas:** usar o `--log` da CLI sempre ligado — acumularia um arquivo por busca; mostrar o
traceback na tela — proibido pelo FR-028.

## R13. `spdf gui` e o programa da janela

**Decisão:**
- **Programa da janela:** `spdf-gui` (`spdf.gui:main`).
  - No executável: `spdf-gui.exe`, base `gui` (sem console), na mesma pasta do `spdf.exe`.
  - Pelo Python: `[project.gui-scripts] spdf-gui = "spdf.gui:main"`, que o uv instala ao lado do
    `spdf` (sem console).
  - `main()` chama `multiprocessing.freeze_support()` antes de tudo, como a CLI (005, R10), para os
    processos auxiliares e o de prévia funcionarem no executável.
- **Comando `spdf gui`:** abre o programa da janela **desligado do terminal** e devolve o terminal
  na hora (código 0). Procura, nesta ordem: `spdf-gui.exe` ao lado do executável em uso; o
  `spdf-gui` da mesma pasta de scripts; `pythonw.exe -m spdf.gui` do mesmo Python. Nenhuma opção.
- **Componente não instalado** (instalação pelo Python sem o extra `gui`): `spdf gui` explica como
  instalar (`uv tool install ... "spdf[gui,windows-ocr] @ ..."`, apontando o `INSTALACAO.md`) e sai
  com o código 2, como um motor de OCR que falta. A CLI só confere se o pacote `webview` existe
  (`importlib.util.find_spec`), sem importá-lo.
- **Extra `gui`:** `pywebview>=6.2.1,<7` e `pillow>=13,<14`. O executável sempre traz a janela.

**Motivo:** FR-001 e FR-002; o terminal não fica preso enquanto a janela está aberta, e quem abre
pelo Executar do Windows (`spdf gui`) vê só um piscar do console.

**Alternativas:** rodar a janela dentro do processo do `spdf gui` — prende o terminal e mostra um
console junto da janela; uma opção `--wait` — a spec não pede opção nova.

## R14. Empacotamento

**Decisão:**
- `freeze.py`: segundo `Executable("spdf_gui_entry.py", base="gui", target_name="spdf-gui",
  icon=packaging/icon/SearchPDF.ico)`; o `spdf.exe` também ganha o ícone.
- `packages` passa a incluir `webview`, `clr_loader` e `pythonnet`; `include_files` leva
  `src/spdf/gui/web` para `lib/spdf/gui/web` (os arquivos que não são Python não dependem do
  comportamento do cx_Freeze com dados de pacote).
- O `tkinter` continua excluído. A `excludes` ganha as plataformas do pywebview que não são do
  Windows (`webview.platforms.cocoa`, `gtk`, `qt`, `android`, `cef`).
- O pacote do teste rápido (`scripts/build_exe.py`) passa a conferir também a janela pelo modo de
  verificação (R15) e a lista de licenças inclui as dependências novas.
- Tamanho esperado: +3 MB (pywebview e pythonnet) + ~6 MB (Pillow); medir no quickstart.

**Motivo:** a ADR 0015 previu exatamente isso (mesma pasta, mesmo `lib\`), e o formato serve à
Store (014).

**Alternativas:** um segundo pacote só para a janela — duas instalações para manter.

## R15. Abertura rápida (SC-002)

**Decisão:**
- `spdf.gui.main` importa só o `webview` e o mínimo do próprio módulo; a janela é criada já com
  a cor de fundo do tema (`background_color`), sem clarão branco no modo escuro.
- **Tema antes da página:** o tema vem do `janela.json`; com "Como o Windows", da chave
  `AppsUseLightTheme` do Registro. A página recebe o tema na primeira chamada e também segue
  `prefers-color-scheme`.
- **O resto por trás:** depois do evento `loaded`, uma thread importa o `spdf.search` (pypdfium2,
  configuração) e abre o processo de prévia. As chamadas da ponte que precisam deles esperam essa
  carga (no spike, ~0,1 s depois da tela pronta).
- **Modo de verificação:** com `SPDF_GUI_SMOKE=<arquivo>`, a janela abre escondida, espera a tela
  avisar que está pronta, grava os tempos (processo, janela, tela pronta, `search` carregado) no
  arquivo e fecha com o código 0. Serve ao teste do pacote (R14) e à medição no computador do
  escritório (quickstart, item 9).

**Motivo:** o spike mostrou que o custo está nos imports pesados, não na janela; abrir primeiro e
carregar depois mantém os 0,73 s medidos.

## R16. Integração com o Windows

**Decisão:**

| Necessidade | Como |
|---|---|
| Escolher pasta, abrir e salvar lista | Caixas do Windows pelo `create_file_dialog` do pywebview (`FOLDER`, `OPEN` com filtro `*.csv`, `SAVE`), partindo da pasta do campo |
| Arrastar uma pasta para a janela | Eventos de soltar do DOM do pywebview, que trazem o caminho completo (`pywebviewFullPath`); um arquivo ou várias pastas recebem a explicação do que é aceito. **Conferir na primeira tarefa da US1** que o WebView2 entrega o caminho também para pastas; se não entregar, a ADR registra a limitação e a spec volta para revisão |
| Abrir pasta, relatório, PDF, detalhes do erro | `os.startfile` (programa padrão do Windows), na thread da chamada |
| Tema claro/escuro do Windows | `prefers-color-scheme` no CSS (WebView2 acompanha o sistema) e `AppsUseLightTheme` para a cor de fundo inicial |
| Escala de tela | Automática no WebView2 (DPI por monitor) |
| Tamanho de texto do Windows (Acessibilidade) | `TextScaleFactor` do Registro (100 a 225%) aplicado ao tamanho de fonte da raiz da página; o layout em `rem` e os container queries do protótipo acomodam (FR-030) |
| Caber em 1366 × 768 a 150% | Janela inicial de 1024 × 680 limitada à área útil da tela; tamanho mínimo 760 × 480; os container queries do protótipo já cobrem 911 × 480 |
| Caminhos longos, OneDrive | As mesmas funções do `search` e do `shared/paths.py` da CLI (Princípio V) |
| Título e ícone | Título "SearchPDF"; ícone do executável (`SearchPDF.ico`) |

## R17. Testes

**Decisão:**
- **Ponte sem janela (suíte padrão):** a `GuiApi` não importa o pywebview; os testes a chamam
  direto, com pastas de PDFs gerados (`tests/pdf_factory.py`), o motor de OCR falso e
  `SPDF_GUI_DIR`/`SPDF_CONFIG_DIR`/`SPDF_CACHE_DIR` temporários:
  - fluxo da US1 até o resumo e os caminhos para "Abrir";
  - parar, perguntas da nuvem e do OCR, fechar com execução, uma execução por vez;
  - revisar, extrair as marcadas, salvar e abrir lista (conferência e aviso);
  - prévia: imagem, destaque, arquivo que sumiu, OCR sem destaque;
  - histórico, preferências da janela, `run.workers`, registros (limites, repetidos, 30 dias);
  - **entrada intacta:** o hash da entrada antes e depois de cada um desses fluxos (Princípio VI).
- **Mesmo resultado que a CLI (SC-003):** para cada caso do teste de ouro que a janela consegue
  pedir, o `SearchRequest` montado pelo formulário e o montado pela CLI produzem o mesmo
  `ExtractOptions` (fora a hora), e as pastas de resultado têm os mesmos arquivos e o mesmo
  relatório.
- **CLI idêntica (SC-007):** o teste de ouro da 012 passa sem regravar a referência, depois da
  mudança do `_prepare` (R6).
- **Tela de verdade (marcador `ui`, fora da suíte padrão):** Playwright com o Edge instalado
  (`channel="msedge"`) abre `web/index.html` e liga `window.pywebview.api` a uma `GuiApi` real por
  `page.expose_binding`. Os roteiros do `verificar.py` do protótipo viram testes, agora com a
  busca de verdade: teclado (SC-011), foco, lista com milhares de linhas (SC-005), tema, janela
  pequena, zoom. Playwright (Apache-2.0) entra num grupo de dependências `ui`.
- **Pacote (marcador `packaging`):** `spdf-gui.exe` existe, abre no modo de verificação (R15) e
  grava os tempos; os arquivos de `web/` estão no pacote.
- **Arquitetura:** os contratos do import-linter (R18), o teste de nenhum endereço externo em
  `web/` (R3) e o de `freeze_support` também no `spdf.gui.main`.

**Motivo:** o grosso do comportamento fica testável sem janela, rápido e na suíte padrão; a tela
de verdade é conferida com o navegador que a janela usa (Edge = WebView2), sem depender do
pywebview nos testes.

**Alternativas:** testar só com a janela aberta (automação da interface do Windows) — lento e
frágil; testar a tela só com dados fictícios — não prova a ligação com a busca.

## R18. Regras de arquitetura

**Decisão:** o `spdf.gui` é um segundo cliente, ao lado do `spdf.cli`.
- **Camadas:** `spdf.cli | spdf.gui` no topo, depois `spdf.search`, os filtros e o `shared`.
- **Independência:** `spdf.cli` e `spdf.gui` não se importam. Exceção única: o comando `spdf gui`
  (`cli/gui_cmd.py`) não importa `spdf.gui`; ele só localiza e abre o programa (R13).
- **Proibições novas (contrato `forbidden`):**
  - nenhum módulo fora do `spdf.gui` importa `webview`, `PIL` ou `clr`;
  - o `spdf.gui` não importa o terminal (`spdf.report.console*`) nem o `rich`;
  - como a CLI, o `spdf.gui` importa só `spdf.search` e `spdf.shared`.
- `docs/ARQUITETURA.md` ganha o `gui` nas §3, §4, §8, §9 e §11.

**Motivo:** as decisões do roadmap ("segundo cliente; nenhuma camada de baixo importa `gui`; a
biblioteca gráfica só dentro de `spdf.gui`"), verificadas por teste (Princípio VI).

## R19. Governança, versão e documentação

**Decisão:**
- **Emenda da constituição 2.4.0 (MINOR), antes do código**, pelo `/speckit-constitution`:
  - "Interface" passa a ser: aplicação de console com subcomandos **e, opcionalmente, uma janela
    (`spdf gui`)** que usa as mesmas funções do `search` e os mesmos dados; as opções do console
    continuam em inglês, e os textos da janela são em português;
  - Princípio II ganha o exemplo dos dados da janela (`%LOCALAPPDATA%\spdf\janela`), apagáveis
    pela própria janela.
- **ADR 0019, antes do código:** "Janela com pywebview e WebView2: tela em HTML, CSS e JavaScript
  sem build, carregada por `file://`, ponte sem rede, processo de prévia", com R1 a R4, R8, R13 e
  R14 e as alternativas.
- **Versão 0.11.0** (MINOR: comando e chave novos). CHANGELOG, ROADMAP (013 entregue), `docs/CLI.md`
  (`spdf gui`, `run.workers`), `docs/INSTALACAO.md` (extra `gui`, WebView2, `spdf-gui.exe`),
  `docs/ARQUITETURA.md` e o `README.md`.
- **Spec:** `workers` → `run.workers` no FR-024, na US6, nas Assumptions e numa nota na
  clarificação de 2026-12-11.

**Motivo:** a spec e o roadmap pedem a emenda e o ADR antes do código; a constituição hoje diz
"aplicação de console".
