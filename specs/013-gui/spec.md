# Feature Specification: Interface de janela (`spdf gui`)

**Feature Branch**: `feat/013-gui`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "Criar uma interface de janela opcional para o `spdf`, aberta pelo menu Iniciar ou pelo comando `spdf gui`, que permita a quem não usa o terminal procurar e extrair páginas, revisar a lista do `find`, preencher e limpar o cache do OCR e ajustar as preferências, com o andamento visível e um botão para parar. A janela usa as mesmas regras, a mesma configuração e o mesmo cache da linha de comando, que continua funcionando igual." (entrada da 013 em `docs/ROADMAP.md`)

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (013 e 014), `docs/CLI.md` (comandos, opções, mensagens e
> códigos de saída que a janela espelha), `specs/012-pipeline-events/` (andamento, parar e
> confirmar, feitos para esta janela), ADR 0015 (segundo executável previsto para a janela) e
> ADR 0016 (mesmas pastas de dados em todas as formas de instalação).

## Clarifications

### Session 2026-12-07 (decisões registradas no roadmap)

- Q: A janela substitui a linha de comando? → A: **Não.** É um segundo jeito de usar o `spdf`, ao
  lado da linha de comando, que continua igual.
- Q: A janela é obrigatória? → A: **Não.** É um componente opcional (Princípio IV): sem ele, o
  `spdf` continua completo no terminal, e `spdf gui` explica como instalar a janela.
- Q: Precisa de emenda na constituição e de ADR? → A: Sim, **antes do código**: a constituição hoje
  diz que a interface é de console.

### Session 2026-12-10 (conversa antes da spec)

- Q: Como planejar o design antes do código? → A: Dentro desta funcionalidade, sem spec separada:
  esta spec define o quê, para quem e os estados de cada tela; depois vêm os esboços das telas
  (sem cor), validados com colegas, um protótipo clicável com dados de mentira e um sistema visual
  pequeno (cores, tipos, espaçamentos e os componentes); só então o plano e o código. Esses
  materiais ficam em `specs/013-gui/design/`.
- Q: A tecnologia da janela já está decidida? → A: Fica para o plano, num ADR. Uma medição prévia
  (2026-12-10) mostrou a janela de teste pronta em menos de 1 s neste computador, também
  empacotada; falta medir num computador do escritório.
- Q: Quem vai usar a janela, para quê e com que frequência? → A: Os **mesmos colegas que extraem
  páginas no dia a dia**. Procuram **folhas de ponto, contracheques e comprovantes de VA e VT**;
  parte desses documentos é escaneada e precisa de OCR.
- Q: Na revisão, como a colega confere cada página? → A: **Vendo a página dentro da janela**, mas
  como recurso **extra de visualização**, que nunca interrompe o fluxo. O foco da janela é extrair
  direto, como o `extract`, sem etapa de confirmação; a revisão antes de extrair é a do `find`.
- Q: Na lista do `find`, a colega pode desmarcar páginas na própria janela e extrair só as
  marcadas? → A: **Sim**, além do caminho do Excel, que continua. Só existe quando ela escolhe
  listar antes; a extração direta não muda. A lista salva leva **só as páginas marcadas**, no
  formato do `find --csv` (sem coluna nova). A página de origem também pode ser aberta inteira no
  leitor padrão ("Abrir o PDF"), como o link do terminal.
- Q: O que a janela lembra entre usos? → A: As preferências, **as últimas pastas usadas** (dos PDFs
  e de destino) e **os últimos termos procurados**, como sugestão ao digitar. Tudo fica só no
  computador, separado da configuração, e pode ser apagado pela própria janela.

### Session 2026-12-10 (`/speckit-clarify`)

- Q: Em quais formas de instalação o atalho "spdf" deve aparecer no menu Iniciar? → A: **Em
  nenhuma nesta etapa.** A janela abre por `spdf gui` (também pelo Executar do Windows, já que o
  `spdf` está no PATH) e pelo programa da janela na pasta de instalação do executável; o atalho
  no menu Iniciar fica para a Microsoft Store (014).
- Q: Quando algo dá errado, onde fica o detalhe técnico, e a janela grava um log completo das
  execuções? → A: A colega vê **só uma mensagem simples, com um link "Ver detalhes"** para o
  arquivo do erro. Um erro inesperado **sempre** grava esse arquivo; o **log completo** de cada
  execução só existe se for **ligado nas preferências**, como o `--log`. Para não acumular lixo:
  uma pasta só para os erros e outra para os logs, no perfil do usuário; no máximo os 10 mais
  recentes de cada; os de mais de 30 dias apagados ao abrir a janela; o mesmo erro repetido em
  seguida vira um arquivo só, com a contagem; e as preferências mostram o espaço ocupado, com
  um botão "Apagar registros".
- Q: Com o que o campo "Onde salvar" vem preenchido quando a janela abre? → A: Na **primeira vez,
  `Documentos\SearchPDF`** (nome trocado em 2026-12-11; criada quando o primeiro resultado é gravado); **depois, a última pasta de
  destino usada**. O botão "Escolher…" abre a caixa de pastas do Windows a partir da pasta do
  campo.

### Session 2026-12-10 (revisão dos esboços)

- Q: Com o texto já lido pelo `ocr fill` ou por uma busca anterior, o interruptor do OCR fica
  ambíguo ("já escaneei, não preciso ligar")? → A: Sim, e o risco é real: o texto guardado só é
  usado com o OCR ligado; desligado, as páginas escaneadas ficam de fora mesmo se a pasta foi
  preparada. O interruptor passa a dizer o que entra na busca, **"Incluir páginas escaneadas
  (OCR)"**, com a explicação de que o que já foi lido é reaproveitado; e o resumo avisa em
  destaque quando o OCR estava desligado e havia páginas sem texto, com um botão para procurar de
  novo incluindo as escaneadas. Usar o texto guardado com o OCR desligado mudaria o resultado da
  linha de comando e fica fora desta etapa.
- Q: O que é a parte "Texto do OCR" da janela? → A: A US5 (`spdf ocr`, `ocr clear` e
  `ocr fill`). Passa a se chamar **"Páginas escaneadas"**, com **"Preparar uma pasta"** como ação
  principal.
- Q: Os colegas usam o `ocr fill`? → A: É incentivado, porque acelera as buscas. Por isso a **US5
  sobe para P2**.
- Q: Qual o texto do botão do caminho de revisão? → A: **"Revisar antes de extrair"**, ao lado de
  "Extrair páginas".

### Session 2026-12-11 (teste dos esboços com colegas)

- Q: Os colegas entenderam os esboços? → A: Sim, o **design foi aprovado**, com as duas mudanças
  abaixo.
- Q: "Usar vários processos" precisa estar em "Mais opções"? → A: Não; ninguém muda isso a cada
  busca. Vai para as **Preferências**, com "automático" (o número de núcleos, como o `-w`) por
  padrão.
- Q: Onde fica gravado o número de processos? → A: Numa **chave nova do `spdf config`,
  `workers`**, compartilhada pela janela e pela linha de comando: "automático" por padrão, e o
  `-w` de cada comando vale por cima, só naquela vez. Não fica uma preferência só da janela. (O
  nome final, decidido no plano, é **`run.workers`**: as chaves do `spdf config` têm a forma
  `seção.chave`.)
- Q: Qual o nome do aplicativo? → A: **SearchPDF**, o nome que aparece na janela, no ícone e na
  loja; `spdf` é a forma curta usada no terminal.
- Q: A pasta de destino da primeira vez continua `Documentos\spdf`? → A: Não; passa a ser
  **`Documentos\SearchPDF`**, o nome que a colega vê na janela. As pastas internas (configuração,
  texto do OCR, registros) e o nome das pastas de resultado (`spdf_<termo>_<data>`) não mudam.
- Q: Quando as páginas de uma lista aberta do Excel são conferidas? → A: **Ao abrir a lista**, com
  andamento e Parar. O aviso (linhas inválidas e páginas que não conferem mais) aparece **antes de
  extrair**, e as páginas que não conferem não entram na lista.

### Session 2026-12-14 (teste do protótipo com colegas)

- Q: O protótipo está bom? → A: Sim, mas a tela ficou **poluída** com explicações que servem no
  primeiro uso e depois só ocupam espaço. As explicações vão para trás de um **"?"** (abre com
  clique ou Enter, fecha com Esc ou clicando fora): o do "Incluir páginas escaneadas (OCR)"
  explica o OCR e por que a primeira vez é mais lenta; "Como comparar" ganha um "?" no lugar das
  explicações de cada opção; "Aceitar erros de OCR (busca aproximada)" passa a se chamar só
  **"Busca aproximada"**, com um "?". Saem os textos de "Onde salvar o resultado" e de "Mais
  opções"; quando alguma opção da busca difere das preferências, "Mais opções" mostra só uma
  etiqueta ("1 alterada").
- Q: Dá para mudar o tema da janela? → A: Sim: as preferências ganham **Aparência**, com o tema
  **Como o Windows** (padrão), **Claro** ou **Escuro**, aplicado na hora. É uma preferência só
  da janela (a linha de comando não tem tema), guardada junto das outras coisas da janela, fora
  do `spdf config`.
- Q: A janela fala do terminal? → A: Não. Quem usa a janela não usa o terminal: nenhum texto da
  janela menciona a linha de comando ou o `spdf config`, embora as preferências continuem sendo
  as mesmas por baixo (FR-024).
- Q: Dá para dar zoom na página que aparece na lista? → A: Sim. A página começa **ajustada à
  largura** e centrada no termo destacado; tem **−**, **+** e **Ajustar à largura** (também pelas
  teclas +, − e 0 e por Ctrl + roda do mouse), e, quando não cabe, a colega a arrasta com o mouse.
  **Ampliar** (ou Enter na lista, ou duplo clique na página) abre a página grande numa janela por
  cima da lista, centrada, com o mesmo zoom, Anterior e Próxima (também ← e →), "Extrair esta
  página" e "Abrir o PDF"; Esc ou clicar fora fecha e volta à lista no mesmo ponto. Com mais zoom,
  a página é desenhada de novo em resolução maior, para continuar nítida (FR-020).
- Q: Desligar "Lembrar os últimos termos" apaga os termos já guardados? → A: **Sim.** Desligar
  apaga na hora os termos guardados e para de guardar os novos; as pastas continuam no histórico
  (FR-027).

### Session 2026-12-16 (teste da janela pronta)

- Q: A contagem "N páginas encontradas até agora" sobe e desce quando os PDFs são lidos depressa. O
  que fazer? → A: A contagem fica **num lugar fixo**, logo abaixo da barra de andamento; a lista dos
  PDFs em leitura, que cresce e encolhe, vem por último (FR-011).
- Q: A barra de título do Windows acompanha o tema da janela? → A: **Sim**, também quando o tema
  escolhido nas Preferências é diferente do tema do Windows. A cor exata depende do Windows 11; no
  Windows 10 a barra fica clara ou escura (FR-030).
- Q: Como ver melhor uma página digitalizada de lado? → A: Botão **Girar** na página ampliada (ou a
  tecla R): 90° para a direita a cada clique. Muda só o que aparece na tela, nunca o PDF nem a
  extração. O botão está também na página ao lado da lista, só com o ícone (FR-020).
- Q: A página ao lado da lista pode crescer, como o painel de visualização do Explorador? → A:
  **Sim**, arrastando a divisória entre as duas: no mínimo a largura original, no máximo 50% da
  janela. Dois cliques na divisória voltam ao original. A largura escolhida **é lembrada** na
  próxima vez que a janela abrir (FR-020).
- Q: O destino deve ser lembrado como a pasta dos PDFs? → A: **Sim**, também quando a busca foi só
  para revisar. "Onde salvar o resultado" ganha o botão das últimas pastas usadas, e
  `Documentos\SearchPDF` **aparece sempre** entre as opções, marcada como "pasta padrão" (FR-005,
  FR-025).

## User Scenarios & Testing *(mandatory)*

**Quem usa:** os colegas do escritório que **extraem páginas no dia a dia** e **não usam o
terminal**. Sabem usar o Explorador de Arquivos, o Excel e o leitor de PDF. Procuram **folhas de
ponto, contracheques e comprovantes de VA e VT**; parte deles é escaneada e precisa de OCR. A
tarefa mais comum, de longe, é "achar e separar as páginas de uma pessoa numa pasta de PDFs"
(ex.: os contracheques de uma funcionária no ano), muitas vezes repetindo pastas e nomes já
usados. Quem já usa a linha de comando continua com ela.

### User Story 1 - Procurar e extrair as páginas de uma pessoa (Priority: P1)

A colega abre a janela do `spdf`, digita o nome da pessoa, escolhe a pasta dos PDFs e a
pasta onde salvar, e clica em procurar. Vê o andamento e, no fim, quantas páginas foram
encontradas em quantos PDFs, o que precisa de revisão e o que não pôde ser verificado. Com um
clique, abre a pasta do resultado, que é a mesma que a linha de comando geraria.

**Why this priority**: é a tarefa de quase todos os usos. Sozinha, já entrega o valor da janela:
quem não usa o terminal passa a conseguir usar o `spdf`.

**Independent Test**: numa pasta de exemplo com PDFs de texto, uma pessoa que nunca viu o
programa extrai as páginas de um nome sem ajuda; a pasta gerada é igual à do `spdf extract` com
as mesmas escolhas.

**Acceptance Scenarios**:

1. **Given** a janela aberta pela primeira vez (destino já preenchido com `Documentos\SearchPDF`),
   **When** a colega preenche o nome e a pasta dos PDFs e clica em procurar, **Then** o andamento aparece, e no fim a janela
   mostra o resumo e um botão para abrir a pasta do resultado.
2. **Given** a mesma pasta, o mesmo nome e as mesmas opções, **When** a busca é feita pela janela e
   pelo `spdf extract`, **Then** as duas pastas de resultado têm os mesmos PDFs (mesmas páginas,
   mesmos nomes), a mesma subpasta `aproximados\` e o mesmo relatório.
3. **Given** a pasta de destino dentro da pasta dos PDFs, **When** a colega clica em procurar,
   **Then** nada começa, e a janela explica, junto do campo, por que essa pasta não pode ser usada
   (Princípio I).
4. **Given** o nome vazio ou uma pasta que não existe, **When** a colega clica em procurar,
   **Then** nada começa, e o campo com problema é indicado com o que fazer.
5. **Given** uma busca sem nenhuma página encontrada, **When** ela termina, **Then** a janela diz
   claramente que nada foi encontrado, quantos PDFs foram verificados e quais não puderam ser.
6. **Given** resultados aproximados, **When** a busca termina, **Then** a janela os mostra
   separados dos exatos e recomenda revisar (Princípio III).
7. **Given** as preferências gravadas (ex.: OCR ligado), **When** a janela abre, **Then** as opções
   da busca já vêm com esses valores, e mudar uma opção só para esta busca não altera as
   preferências.
8. **Given** buscas feitas antes, **When** a colega abre a janela e começa a digitar o nome ou
   escolher uma pasta, **Then** a janela sugere os últimos termos e as últimas pastas usadas, e
   uma busca repetida sai com poucos cliques.
9. **Given** PDFs escaneados, **When** a colega liga "incluir páginas escaneadas" na tela
   principal, **Then** a busca lê essas páginas (reaproveitando as já lidas antes, numa busca ou ao
   preparar a pasta), sem precisar abrir as opções avançadas.
10. **Given** uma busca com o OCR desligado numa pasta com páginas sem texto, **When** ela termina,
    **Then** o resumo avisa em destaque quantas páginas sem texto não foram verificadas (podem ser
    escaneadas), também quando algo foi encontrado, e oferece procurar de novo incluindo as
    escaneadas.

---

### User Story 2 - Acompanhar, parar e responder às perguntas (Priority: P1)

Durante a busca, a colega vê em que etapa está, quantos PDFs faltam e, com OCR, em que página de
qual PDF, com o tempo estimado. Pode clicar em parar: a janela confirma na hora que está parando
e, em poucos segundos, mostra o que já foi encontrado e o que ficou sem verificar. Quando há
arquivos só na nuvem do OneDrive, a janela pergunta antes de baixar, dizendo quantos e quanto.

**Why this priority**: sem andamento, parar e perguntas, a janela parece travada nas buscas
longas e baixa arquivos sem avisar. Faz parte do mínimo utilizável junto com a US1.

**Independent Test**: com PDFs escaneados e OCR ligado, a colega acompanha o andamento por
página, para no meio e vê o resumo do que terminou; com arquivos só na nuvem, responde "não" e
vê esses arquivos listados como não verificados.

**Acceptance Scenarios**:

1. **Given** uma busca com OCR em andamento, **When** a colega olha a janela, **Then** vê a etapa,
   os PDFs feitos de quantos, a página em leitura e uma estimativa de tempo, atualizados enquanto
   a busca anda.
2. **Given** uma busca em andamento, **When** a colega clica em parar, **Then** a janela mostra
   "parando" em até 1 s, a busca termina em até 5 s com OCR, o que terminou é gravado, e os PDFs
   restantes aparecem como "execução interrompida".
3. **Given** arquivos só na nuvem, **When** a busca vai começar, **Then** a janela pergunta se deve
   baixá-los, com a quantidade e o tamanho; "não" tem o efeito do `--skip-cloud`, e esses arquivos
   aparecem como não verificados.
4. **Given** uma busca em andamento, **When** a colega tenta fechar a janela, **Then** a janela
   pergunta se deve parar; ao confirmar, para como no botão parar, sem deixar PDF pela metade.
5. **Given** uma busca em andamento, **When** a colega move, redimensiona ou rola a janela,
   **Then** a janela responde normalmente.

---

### User Story 3 - Listar sem extrair, revisar e extrair as marcadas (Priority: P2)

Quando quer conferir antes (nomes comuns, resultados aproximados), a colega procura sem extrair e
vê a lista de páginas encontradas (arquivo, página, exato ou aproximado, porcentagem e o trecho
lido), todas marcadas. Percorre a lista (com a US4, vendo cada página ao lado), desmarca as que
não são da pessoa e extrai só as marcadas. Quem prefere o Excel continua podendo: salva a lista, revisa
no Excel como já faz hoje e abre a lista revisada na janela para extrair. É o fluxo de
`spdf find --csv` → revisão → `spdf extract --from-csv`, sem o terminal.

**Why this priority**: é o caminho seguro para os aproximados, que podem trazer páginas de outra
pessoa com nome parecido, e encurta a revisão de hoje (salvar, abrir no Excel, apagar linhas,
salvar, abrir a lista) para desmarcar e extrair. Depende da US1 e pode vir logo depois dela.

**Independent Test**: numa busca com resultados aproximados de duas pessoas parecidas, a colega
lista sem extrair, desmarca as páginas da pessoa errada e extrai as marcadas; a pasta gerada é
igual à do `extract --from-csv` com uma lista só das páginas marcadas. O mesmo resultado sai pelo
caminho do Excel.

**Acceptance Scenarios**:

1. **Given** a escolha de procurar sem extrair, **When** a busca termina, **Then** a janela lista
   uma linha por página encontrada, todas marcadas, com os aproximados identificados e a
   porcentagem, e permite filtrar só os aproximados.
2. **Given** a lista, **When** a colega desmarca páginas (uma a uma, todas, ou todos os
   aproximados de uma vez), **Then** a janela mostra quantas estão marcadas, e o botão de extrair
   diz quantas páginas serão extraídas.
3. **Given** páginas desmarcadas, **When** a colega extrai as marcadas, **Then** só as marcadas são
   extraídas, com os mesmos nomes, pastas e relatório do `extract --from-csv` com uma lista só
   dessas páginas.
4. **Given** a lista revisada, **When** a colega a salva, **Then** o arquivo tem **só as páginas
   marcadas**, no formato do `spdf find --csv`; abre no Excel e serve para a linha de comando; um
   arquivo existente nunca é sobrescrito.
5. **Given** uma lista do `find` salva antes e editada no Excel, **When** a colega a abre na janela,
   **Then** as páginas são conferidas na hora, com andamento e Parar, e ela aparece na mesma
   lista, todas marcadas, para revisar e extrair, com as regras do `--from-csv`: linhas inválidas
   são puladas e contadas, e páginas que não conferem mais são avisadas **antes de extrair**, ficam
   fora da lista e nunca são extraídas.
6. **Given** a lista, **When** a colega a percorre só com o teclado, **Then** as setas mudam a
   página escolhida (e a página mostrada ao lado, se aberta) e o espaço marca ou desmarca.
7. **Given** nenhuma página marcada, **When** a colega olha o botão de extrair, **Then** ele está
   indisponível, com a explicação.
8. **Given** milhares de páginas encontradas, **When** a lista aparece, **Then** ela continua
   rolando e respondendo sem travar, também ao marcar e desmarcar.

---

### User Story 4 - Ver a página encontrada (Priority: P2)

Em qualquer lista de páginas encontradas (no resumo de uma extração ou na lista de uma busca sem
extrair), a colega pode clicar numa página e vê-la dentro da janela, para tirar uma dúvida (ex.:
"este aproximado é mesmo da Maria?"). É só visualização: nada para, nada pede confirmação, e a
extração continua sendo direta.

**Why this priority**: não muda o fluxo, mas é o que torna a revisão da US3 melhor do que a do
Excel: decidir vendo a página, não só o trecho lido. Entrega junto com a US3; a US1 e a US2
funcionam sem ela.

**Independent Test**: numa lista com aproximados, a colega abre uma página, vê o conteúdo legível
e volta à lista no mesmo ponto; a busca e a extração não mudam por isso.

**Acceptance Scenarios**:

1. **Given** uma lista de páginas encontradas, **When** a colega escolhe uma página, **Then** a
   janela mostra aquela página do PDF de origem, legível, com o termo encontrado destacado quando
   possível, sem abrir outro programa.
2. **Given** a página aberta, **When** a colega passa para a página seguinte ou anterior da lista,
   **Then** a janela mostra a próxima página encontrada sem voltar à lista.
3. **Given** um PDF de origem grande (centenas de páginas), **When** a colega abre uma página dele,
   **Then** ela aparece em até 2 s, sem travar a janela.
4. **Given** um PDF de origem que mudou de lugar ou foi apagado depois da busca, **When** a colega
   tenta ver a página, **Then** a janela explica que o arquivo não está mais lá.
5. **Given** a visualização, **When** a página é mostrada, **Then** nada é gravado na pasta dos PDFs
   e o PDF de origem não é alterado (Princípio I).
6. **Given** uma página na lista ou na visualização, **When** a colega escolhe "Abrir o PDF",
   **Then** o PDF de origem inteiro abre no leitor padrão do Windows, como o link do `find` no
   terminal (para ler o documento todo ou imprimir).
7. **Given** uma página mostrada na lista, **When** a colega aumenta o zoom (botão +, tecla + ou
   Ctrl + roda do mouse), **Then** a página cresce e continua nítida, pode ser arrastada com o
   mouse, e "Ajustar à largura" (ou a tecla 0) a devolve à largura da vista.
8. **Given** uma página mostrada na lista, **When** a colega escolhe "Ampliar" (ou Enter), **Then**
   a página abre grande numa janela centrada, com zoom, Anterior e Próxima e "Extrair esta
   página"; desmarcar ali vale para a lista, e Esc fecha e volta à lista no mesmo ponto.

---

### User Story 5 - Preparar pastas e cuidar das páginas escaneadas (Priority: P2)

Antes de buscar numa pasta com documentos escaneados (ex.: no fim do dia), a colega prepara a
pasta: a janela estima quantas páginas faltam ler e quanto tempo leva, pergunta se deve continuar
e mostra o andamento, com o botão parar; depois, as buscas nessa pasta saem rápidas. Ela também vê
quanto espaço o texto já lido ocupa, por motor, e o limite, e pode apagá-lo, com confirmação. É o
mesmo que `spdf ocr fill`, `spdf ocr` e `spdf ocr clear`, reunido numa parte da janela chamada
"Páginas escaneadas".

**Why this priority**: preparar as pastas é incentivado, porque acelera as buscas com OCR do dia a
dia. Vem junto com a US3 e a US4, depois do mínimo (US1 e US2).

**Independent Test**: a colega prepara uma pasta de PDFs escaneados, para no meio, prepara de
novo (só as páginas que faltavam são lidas) e depois apaga o texto guardado; o `spdf ocr` mostra
os mesmos números que a janela em cada passo.

**Acceptance Scenarios**:

1. **Given** a parte "Páginas escaneadas", **When** a colega a abre, **Then** vê os motores instalados, qual está
   em uso, o espaço ocupado por motor e o limite, como no `spdf ocr`.
2. **Given** a preparação de uma pasta, **When** a estimativa termina, **Then** a janela pergunta
   se deve continuar, com o tempo estimado; "não" equivale ao `--dry-run` do `ocr fill`.
3. **Given** "apagar", **When** a colega confirma, **Then** o texto guardado do motor escolhido (ou
   de todos) é apagado, e o espaço mostrado é atualizado.
4. **Given** OCR pedido sem nenhum motor instalado, **When** a colega tenta usá-lo, **Then** a
   janela explica como instalar um motor, só nesse momento (Princípio IV).

---

### User Story 6 - Ajustar as preferências (Priority: P3)

A colega muda as preferências que hoje ficam no `spdf config` (OCR sempre ligado, motor,
orientação, resolução, busca aproximada e limiar, limite do texto guardado) e o número de
processos ("Usar vários processos", automático por padrão), além do tema da janela (Como o
Windows, Claro, Escuro), cada uma com uma explicação, o valor padrão e um jeito de voltar ao
padrão.

**Why this priority**: as opções de cada busca já cobrem o uso; as preferências só evitam repetir
escolhas.

**Independent Test**: a colega liga o OCR nas preferências; `spdf config` mostra a mudança na
hora, e uma mudança feita por `spdf config set` aparece na janela ao reabrir as preferências.

**Acceptance Scenarios**:

1. **Given** as preferências, **When** a colega muda um valor, **Then** a janela o confere com as
   mesmas regras do `spdf config set` e grava no mesmo arquivo; um valor inválido é recusado com a
   explicação, junto do campo.
2. **Given** um valor alterado, **When** a colega pede para voltar ao padrão, **Then** o valor
   volta, como no `spdf config reset`.
3. **Given** um arquivo de configuração com problema, **When** a janela abre, **Then** ela avisa e
   usa os padrões, sem travar, como a linha de comando.
4. **Given** "Usar vários processos" mudado para 2 nas preferências, **When** a colega roda
   `spdf extract` sem `-w`, **Then** a busca usa 2 processos e `spdf config` mostra
   `run.workers = 2`; com `-w 4`, usa 4 só naquela vez; `spdf config reset run.workers` volta ao
   automático.

---

### Edge Cases

- **Pasta sem nenhum PDF**, ou que deixa de existir durante a busca: mensagem clara, sem erro
  técnico.
- **Pasta dos PDFs que contém a pasta de destino preenchida** (ex.: procurar em `Documentos`, com
  o destino `Documentos\SearchPDF`): recusada antes de começar, como qualquer destino dentro da
  origem, com a sugestão de escolher outro destino (Princípio I).
- **Pasta de destino sem permissão de gravação** ou disco cheio: a busca não começa, ou termina
  com o que foi gravado e a explicação.
- **Arrastar para a janela** um arquivo em vez de uma pasta, ou várias pastas: a janela explica o
  que aceita.
- **Expressão regular inválida** no modo avançado: recusada antes de começar, com a explicação.
- **Sem internet** com arquivos só na nuvem: os que falharem aparecem como não verificados.
- **OCR pedido sem motor instalado**: explicação só nesse momento (Princípio IV).
- **Configuração com problema**: aviso, e a janela usa os padrões (US6).
- **Histórico com problema** (ilegível) ou com uma pasta que não existe mais: o histórico ilegível é
  ignorado; a pasta que sumiu aparece como indisponível ou sai da lista, sem erro.
- **PDF de origem que mudou de lugar** depois da busca: ver a página explica que o arquivo não
  está mais lá (US4).
- **Fechar a janela durante a busca**: pergunta antes; ao confirmar, para como no botão (US2).
- **Duas janelas abertas**, ou a janela e a linha de comando ao mesmo tempo: cada uma faz a sua
  busca, como dois terminais hoje; nenhuma estraga o resultado nem o texto guardado da outra.
- **Busca de horas** (OCR de milhares de páginas): a estimativa aparece antes, e o computador pode
  continuar sendo usado.
- **Caminhos com mais de 260 caracteres** e pastas do OneDrive: funcionam como na linha de comando
  (Princípio V).
- **Tela pequena** (1366 × 768) e **escala de 150%** do Windows: tudo cabe e é legível, sem
  cortes.
- **Modo escuro** do Windows: a janela acompanha o tema do sistema.
- **Componente da janela não instalado**: `spdf gui` explica como instalar, e o resto do `spdf`
  funciona.
- **Erro inesperado** dentro da janela: mensagem compreensível, com o link "Ver detalhes" para o
  arquivo do erro, nunca o texto de erro do programa na tela.
- **Muitos erros seguidos** (ex.: o mesmo PDF problemático a cada busca): os registros não se
  acumulam (FR-033).
- **Pasta dos registros sem permissão** ou disco cheio: a mensagem do erro aparece mesmo assim, sem
  o link.

## Requirements *(mandatory)*

### Functional Requirements

**Abrir e conviver com a linha de comando**

- **FR-001**: A janela DEVE abrir pelo comando `spdf gui` e, no executável, também pelo programa da
  janela na pasta de instalação; o atalho no menu Iniciar fica para a 014. A linha de comando
  DEVE continuar exatamente igual (mesmas opções, mensagens e códigos de saída).
- **FR-002**: A janela DEVE ser um componente opcional; sem ele, `spdf gui` DEVE explicar como
  instalá-lo, e todo o resto do `spdf` DEVE funcionar (Princípio IV).
- **FR-003**: A janela DEVE usar as mesmas regras de busca, a mesma configuração e o mesmo texto
  guardado do OCR que a linha de comando: com as mesmas escolhas, o resultado DEVE ser o mesmo.
- **FR-004**: Todo texto da janela DEVE estar em português, com os mesmos termos da linha de
  comando ("aproximados", "não verificados", "execução interrompida", "texto guardado"); o OCR
  aparece para a colega como "páginas escaneadas".

**Procurar e extrair (US1)**

- **FR-005**: A tela principal DEVE pedir só o essencial: o que procurar, a pasta dos PDFs, a
  pasta de destino (com escolha pela caixa do Windows e por arrastar a pasta) e se as páginas
  escaneadas entram na busca ("Incluir páginas escaneadas (OCR)"), já que parte dos documentos é
  escaneada; ao lado, uma ajuda ("?") explica o OCR, por que a primeira vez é mais lenta, que o
  que já foi lido antes (numa busca ou ao preparar a pasta) é reaproveitado e que preparar a
  pasta não substitui incluir as escaneadas. As explicações ficam atrás de "?", não fixas na
  tela. A pasta de destino DEVE vir preenchida: na
  primeira vez, `Documentos\SearchPDF` (criada só ao gravar o primeiro resultado); depois, a última
  pasta de destino usada. A pasta dos PDFs vem com a última usada, se houver.
- **FR-006**: As demais opções da busca (busca exata, expressão regular, busca aproximada e
  limiar, opções do OCR, subpastas, filtros de caminho, arquivos na nuvem, uma página por
  arquivo, relatório) DEVEM ficar acessíveis sem poluir a tela principal. Todas as opções vêm
  preenchidas com as preferências; mudá-las numa busca NÃO DEVE alterar as preferências.
- **FR-007**: A janela DEVE conferir as escolhas antes de começar (nome vazio, pasta inexistente,
  destino dentro da origem, expressão regular inválida, combinações recusadas pela linha de
  comando) e indicar junto do campo o problema e o que fazer; nada DEVE começar com escolhas
  inválidas.
- **FR-008**: A pasta do resultado (PDFs, subpasta `aproximados\`, relatório, nomes e numeração)
  DEVE ser a mesma que o `spdf extract` geraria; nada DEVE ser criado ou alterado na pasta dos
  PDFs (Princípio I).
- **FR-009**: Ao terminar, a janela DEVE mostrar o resumo equivalente ao da linha de comando: PDFs
  e páginas verificados, páginas encontradas (exatas e aproximadas, com a recomendação de
  revisar), uso do OCR, e cada PDF não verificado ou com falha, com o motivo (Princípio III).
  Com o OCR desligado e páginas sem texto, o resumo DEVE avisar em destaque quantas não foram
  verificadas, também quando algo foi encontrado, e oferecer procurar de novo incluindo as
  escaneadas.
- **FR-010**: A janela DEVE oferecer abrir a pasta do resultado, o relatório e cada PDF gerado nos
  programas padrão do Windows.

**Andamento, parar e perguntas (US2)**

- **FR-011**: Durante a busca, a janela DEVE mostrar a etapa, os PDFs feitos de quantos e, com
  OCR, a página em leitura de cada PDF em andamento e a estimativa de tempo, e DEVE continuar
  respondendo (mover, rolar, clicar em parar). A contagem das páginas encontradas NÃO DEVE mudar de
  lugar enquanto os PDFs em leitura aparecem e somem.
- **FR-012**: O botão parar DEVE mostrar "parando" em até 1 s e encerrar a busca como o Ctrl+C:
  o que terminou é gravado, os PDFs restantes aparecem como "execução interrompida", e nenhum PDF
  é gravado pela metade.
- **FR-013**: Antes de baixar arquivos só na nuvem, a janela DEVE perguntar, com a quantidade e o
  tamanho; "não" DEVE ter o efeito do `--skip-cloud` (Princípio V).
- **FR-014**: Fechar a janela durante uma busca DEVE pedir confirmação e, confirmado, parar como o
  botão parar.
- **FR-015**: Cada janela DEVE fazer uma busca de cada vez; uma busca pela janela e outra pela
  linha de comando, ao mesmo tempo, NÃO DEVEM interferir uma na outra.

**Listar sem extrair e extrair a partir da lista (US3)**

- **FR-016**: A janela DEVE permitir procurar sem extrair, como o `spdf find`, e mostrar a lista de
  páginas encontradas (arquivo, página, exato ou aproximado, porcentagem, via OCR e o trecho lido),
  todas marcadas, com filtro para os aproximados.
- **FR-017**: A colega DEVE poder marcar e desmarcar páginas (uma a uma, todas, ou todos os
  aproximados de uma vez, também pelo teclado), ver quantas estão marcadas e extrair só as
  marcadas, com o mesmo resultado do `extract --from-csv` com uma lista só dessas páginas. Sem
  nenhuma marcada, extrair fica indisponível.
- **FR-018**: A janela DEVE salvar a lista com **só as páginas marcadas**, no formato do
  `spdf find --csv`, nunca sobrescrevendo um arquivo existente; e DEVE abrir uma lista do `find`
  (talvez editada no Excel) na mesma lista, todas marcadas, com as regras do `--from-csv`
  (linhas inválidas puladas e contadas; páginas que não conferem mais avisadas e nunca
  extraídas). A conferência DEVE acontecer **ao abrir a lista**, com andamento e Parar, para que o
  aviso apareça antes de extrair.
- **FR-019**: A extração direta (US1) DEVE continuar sem perguntas, como no `extract`: marcar e
  desmarcar só existe quando a colega escolhe listar antes (US3).

**Ver a página (US4)**

- **FR-020**: Em toda lista de páginas encontradas (resumo de uma extração ou lista de uma busca
  sem extrair), a colega DEVE poder ver a página dentro da janela, legível, com o termo destacado
  quando possível, e passar para a página encontrada seguinte ou anterior. A página DEVE começar
  ajustada à largura e centrada no termo destacado, e DEVE ter zoom: diminuir, aumentar (de 25% a
  400%) e "Ajustar à largura", pelos botões, pelas teclas +, − e 0 e por Ctrl + roda do mouse;
  quando a página não cabe, a colega DEVE poder arrastá-la com o mouse. Com mais zoom, a página
  DEVE ser desenhada de novo em resolução maior, para continuar nítida. "Ampliar" (ou Enter na
  lista) DEVE abrir a página grande numa janela centrada por cima da lista, com o mesmo zoom,
  Anterior e Próxima, "Extrair esta página" (quando a lista permite marcar) e "Abrir o PDF"; Esc ou
  clicar fora fecha e volta à lista no mesmo ponto. "Girar" (ou a tecla R), na página ampliada e
  na página ao lado da lista, DEVE virar a página 90° para a direita, com o destaque junto, só na
  tela; o giro vale para as páginas do mesmo PDF, nas duas vistas, enquanto a lista está aberta. A divisória entre a lista e a página DEVE
  poder ser arrastada (ou movida com ← e →), da largura original até 50% da janela; a página
  ajustada à largura acompanha, as colunas da lista se reajustam, dois cliques voltam à largura
  original e a escolhida DEVE ser lembrada entre uma abertura e outra. DEVE poder também abrir o PDF de origem inteiro
  no leitor padrão do Windows ("Abrir o PDF"), como o link do `find` no terminal.
- **FR-021**: Ver a página NÃO DEVE interromper nem alterar a busca ou a extração, NÃO DEVE gravar
  nada na pasta dos PDFs e DEVE abrir o PDF de origem só para leitura (Princípio I).

**Páginas escaneadas e preferências (US5, US6)**

- **FR-022**: A janela DEVE mostrar a situação do OCR (motores, motor em uso, espaço por motor e
  limite) e permitir apagar o texto guardado de um motor ou de todos, com confirmação.
- **FR-023**: A janela DEVE preparar o texto do OCR de uma pasta como o `spdf ocr fill`: estimativa,
  pergunta antes de continuar ("não" equivale ao `--dry-run`), andamento e parar.
- **FR-024**: A janela DEVE mostrar e alterar as preferências do `spdf config`, com a descrição, o
  valor padrão, a conferência do valor e a volta ao padrão, gravando no mesmo arquivo. O número de
  processos ("Usar vários processos") DEVE ficar só nas preferências, não em "Mais opções", e
  DEVE ser uma chave nova do `spdf config`, `run.workers` ("automático", o número de núcleos, por
  padrão; ou um número inteiro, com os mesmos limites do `-w`), usada também pela linha de comando
  quando o `-w` não é passado. A janela DEVE ter também o **tema** (Como o Windows, Claro,
  Escuro; padrão Como o Windows), aplicado na hora e guardado só pela janela, fora do
  `spdf config`. Nenhum texto da janela DEVE mencionar o terminal ou o `spdf config`.

**Lembrar entre usos**

- **FR-025**: A janela DEVE lembrar as últimas pastas usadas (dos PDFs e de destino) e os últimos
  termos procurados, até 10 de cada, e sugeri-los ao escolher a pasta e ao digitar o termo. Os dois
  campos de pasta DEVEM ter um botão com as últimas usadas; no de destino, `Documentos\SearchPDF`
  DEVE aparecer sempre, mesmo sem ter sido usada ou com o histórico apagado. O destino é lembrado
  quando uma busca começa, também para só revisar, se ele for aceito como destino.
- **FR-026**: Esse histórico DEVE ficar só no computador, no perfil do usuário, separado da
  configuração (que continua sem termos nem caminhos), e NÃO DEVE sair da máquina (Princípio II).
- **FR-027**: A colega DEVE poder apagar o histórico pela própria janela e desligar a lembrança dos
  termos; desligar DEVE apagar na hora os termos já guardados (as pastas continuam). Um histórico
  ilegível DEVE ser ignorado, sem travar a janela.

**Qualidade da interface**

- **FR-028**: Erros DEVEM aparecer em linguagem simples, com o que fazer, e nunca com o texto
  técnico na tela; um erro inesperado DEVE gravar sempre um arquivo com o detalhe técnico, e a
  mensagem DEVE trazer um link "Ver detalhes" que o abre.
- **FR-029**: Todo o fluxo da US1 e da US2 DEVE ser possível só com o teclado, com a ordem de
  foco natural e os botões principais acionáveis pelo Enter e pelo Esc.
- **FR-030**: A janela DEVE acompanhar o tema claro ou escuro do Windows, ou o escolhido nas
  Preferências, também na barra de título, respeitar o tamanho de texto e a escala de
  tela do sistema e caber em 1366 × 768.
- **FR-031**: A janela NÃO DEVE buscar nada na internet para funcionar (fontes, imagens, scripts,
  estatísticas de uso): tudo vem com o programa (Princípio II).

**Registros técnicos**

- **FR-032**: O log completo de cada execução DEVE ficar desligado por padrão e poder ser ligado
  nas preferências, com o mesmo conteúdo do `--log`.
- **FR-033**: Os detalhes de erro e os logs DEVEM ficar no perfil do usuário, numa pasta para cada
  um, nunca na pasta dos PDFs nem na de destino, e NÃO DEVEM se acumular: no máximo os 10 mais
  recentes de cada (o mais antigo é apagado ao gravar um novo), os de mais de 30 dias são
  apagados ao abrir a janela, e o mesmo erro repetido em seguida vira um arquivo só, com a
  contagem.
- **FR-034**: As preferências DEVEM mostrar o espaço ocupado pelos registros e um botão "Apagar
  registros" (Princípio II); uma falha ao gravar um registro NÃO DEVE esconder a mensagem do erro
  nem travar a janela.

### Key Entities *(include if feature involves data)*

- **Busca**: o que procurar, a pasta dos PDFs, a pasta de destino e as opções (modo, aproximada e
  limiar, OCR, subpastas, filtros, nuvem, uma página por arquivo, relatório); equivale a uma linha
  de comando do `extract` ou do `find`.
- **Execução**: uma busca em andamento ou terminada, com o estado (conferindo as escolhas,
  aguardando resposta, verificando, lendo com OCR, parando, concluída, interrompida, com erro), o
  andamento e o resumo.
- **Página encontrada**: arquivo, página, tipo (exato ou aproximado), porcentagem, via OCR e trecho
  lido e se está marcada para extrair (US3); equivale a uma linha da lista do `find` e pode ser
  vista na janela (US4).
- **Resultado**: a pasta gerada, o relatório e o resumo, iguais aos da linha de comando.
- **Preferências**: as chaves do `spdf config`, no mesmo arquivo.
- **Texto guardado do OCR**: por motor, com o espaço ocupado e o limite, o mesmo da linha de
  comando.
- **Registros técnicos**: detalhes de erro (sempre) e logs completos (só se ligados), no perfil do
  usuário, limitados e apagáveis.
- **Histórico da janela**: as últimas pastas (dos PDFs e de destino) e os últimos termos, até 10 de
  cada; só da janela, só no computador, apagável.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Pelo menos 4 de 5 colegas que nunca viram o programa extraem as páginas de um nome
  numa pasta de exemplo **sem ajuda, em até 2 minutos** desde a janela aberta.
- **SC-002**: A janela fica pronta para digitar em **até 2 s** num computador do escritório (até
  4 s na primeira abertura depois de ligar o computador).
- **SC-003**: Com as mesmas escolhas, a janela e a linha de comando geram **os mesmos PDFs, a
  mesma subpasta e o mesmo relatório em 100% dos casos** de comparação (os casos do teste de ouro
  da linha de comando servem de base).
- **SC-004**: Depois de clicar em parar, "parando" aparece em **até 1 s**, e a busca com OCR termina
  em **até 5 s**.
- **SC-005**: A janela **nunca fica sem responder** durante uma busca: mover, rolar e clicar em
  parar respondem em menos de 0,5 s, também com milhares de páginas na lista.
- **SC-006**: **Todo** PDF não verificado ou com falha aparece no resumo da janela, com o motivo
  (Princípio III), conferido nos mesmos cenários de falha da linha de comando.
- **SC-007**: A saída da linha de comando continua **idêntica**: o teste de ouro passa sem
  regravar a referência.
- **SC-008**: Os arquivos da pasta dos PDFs ficam **idênticos** (mesmo conteúdo) antes e depois de
  qualquer uso da janela, e nada é criado nela (Princípio I).
- **SC-009**: Uma preferência mudada na janela aparece no `spdf config` **na hora**, e vice-versa.
- **SC-010**: **Nenhuma** tela mostra texto de erro técnico; cada mensagem de erro diz o que
  aconteceu e o que fazer, conferido numa lista de erros conhecidos (os da linha de comando e os
  casos extremos acima); todo erro inesperado tem o link para o detalhe.
- **SC-015**: Depois de 100 erros inesperados seguidos, a pasta de erros tem **no máximo 10
  arquivos**; com o log ligado, a de logs tem no máximo as 10 últimas execuções.
- **SC-011**: O fluxo da US1 e da US2 é feito **só com o teclado** do início ao fim.
- **SC-012**: Repetir uma busca recente (mesma pasta, termo já usado) leva **até 20 s** do abrir
  da janela ao clique em procurar, sem digitar caminhos.
- **SC-013**: Uma página encontrada aparece na janela em **até 2 s** depois de escolhida, também
  em PDFs de centenas de páginas; o mesmo vale para mudar o zoom ou ampliar a página.
- **SC-014**: Revisar uma lista com 20 aproximados (vendo cada página), desmarcar os que não são da
  pessoa e extrair as marcadas leva **até 3 minutos**, sem usar o Excel.

## Assumptions

- **Usuários:** os colegas que extraem páginas no dia a dia (folhas de ponto, contracheques, VA e
  VT, parte escaneada), que usam o Explorador, o Excel e o leitor de PDF, mas não o terminal. A US1
  e a US2 juntas são o mínimo para entregar; a US3 e a US4 vêm em seguida, juntas (a revisão na
  janela com a página ao lado) e com a US5 (preparar pastas, incentivado porque acelera as
  buscas); a US6 pode ficar para depois sem prejuízo, porque a linha de comando cobre.
- **Design antes do código:** os esboços das telas e o protótipo clicável são testados com 2 ou 3
  colegas antes do plano (o SC-001 é conferido com a janela pronta, com 5 colegas). O que mudar
  nesses testes volta para esta spec.
- **Mesmos dados:** a janela lê e grava a configuração e o texto do OCR nos mesmos lugares da linha
  de comando, em todas as formas de instalação (ADR 0016).
- **Mesmas regras:** a janela não tem regras de busca próprias; toda busca, extração e ação do OCR
  existe na linha de comando, e as mensagens de resumo dizem a mesma coisa (o texto pode ser
  adaptado à janela). Só a janela tem ver a página (US4) e o histórico (FR-025).
- **Sem novos comandos para a linha de comando**, exceto `spdf gui`; a única outra mudança é a
  chave `run.workers` do `spdf config` (FR-024), documentada no `docs/CLI.md`.
- **Nome:** o aplicativo se chama **SearchPDF** (título da janela, ícone, loja); `spdf` é o
  comando do terminal. O ícone e as cores dele ficam em `packaging/icon/`.
- **Uma busca por janela;** várias janelas podem ser abertas.
- **Sem histórico de resultados** nesta etapa: a janela lembra pastas e termos, mas não guarda
  listas nem resumos de buscas anteriores (salvar a lista e o relatório cobre).
- **Termos no histórico e LGPD:** os termos são nomes de funcionários, guardados só no computador
  de quem já tem acesso aos documentos, apagáveis e com a opção de não lembrar; a linha de comando
  continua sem guardar termos.
- **Windows 10 e 11.** A janela segue a aparência do Windows 11 (no Windows 10, a mesma janela,
  sem exigir nada a mais).
- **Distribuição:** a janela entra no executável (ADR 0015 já previa um segundo executável) e na
  instalação pelo Python como componente opcional, sem atalho no menu Iniciar nesta etapa; o
  atalho e a publicação na Microsoft Store são a 014.
- **Constituição:** a emenda (interface de console e de janela) e o ADR da tecnologia da janela
  vêm antes do código, no plano.
- **Versão:** a 013 sai como `0.11.0`.
