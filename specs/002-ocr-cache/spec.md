# Feature Specification: OCR opcional com motores plugáveis e cache

**Feature Branch**: `feat/002-ocr-cache`

**Created**: 2026-11-25

**Status**: Draft

**Input**: User description: "Texto da etapa 002 do roadmap com as decisões da conversa: adicionar OCR opcional ao `spdf extract`, desligado por padrão; com `--ocr`, aplicar OCR só nas páginas sem texto, com pouco texto ou que sejam majoritariamente imagem; buscar nos dois textos quando houver os dois. Motores como plugins instaláveis à parte, no próprio pacote, descobertos automaticamente: RapidOCR como padrão e o OCR do Windows como alternativa (Tesseract descartado por exigir instalação externa). Escolha do motor por execução com `--ocr-engine`; a configuração permanente fica para a etapa 009. Cache local do texto obtido por OCR, por motor, fora da entrada, com `--no-cache` e `spdf clear-cache`. `spdf check-ocr` mostra os motores e se estão prontos. Validação com um teste de aprovação em ~20 páginas escaneadas reais, trazendo só as métricas."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (002), `docs/CLI.md`, `specs/001-extract-pages/`, ADR 0003.

## Clarifications

### Session 2026-11-25 (decisões tomadas em conversa antes da spec)

- Q: Qual motor de OCR? → A: OCR do Windows como padrão; RapidOCR como alternativa. Tesseract
  descartado, por exigir instalação de um programa externo. (A decisão inicial era RapidOCR como
  padrão; foi revista após a pesquisa do plano, ver a última pergunta desta sessão.)
- Q: Como os motores chegam ao usuário? → A: Como extensões instaláveis à parte, dentro do
  próprio projeto. Sem nenhuma instalada, o `spdf` continua funcionando para PDFs com texto.
  Extensões de terceiros são descobertas da mesma forma.
- Q: Configuração permanente do motor? → A: Fica para a etapa 009. Nesta etapa, a escolha é por
  execução (`--ocr-engine`).
- Q: Como validar a qualidade? → A: Teste de aprovação com ~20 páginas escaneadas reais, rodado
  no escritório; só as métricas saem da máquina (LGPD).
- Q: Como impedir que o texto guardado cresça sem limite? → A: Substituir em vez de acumular (uma
  entrada por arquivo + página + motor; tamanho, data e resolução só conferem a validade) e um
  teto de 1 GB, com descarte automático das entradas usadas há mais tempo. `check-ocr` mostra uso
  e teto; `clear-cache` apaga tudo. O teto passa a ser configurável na etapa 009.
- Q: Com `--ocr`, uma página escaneada que já tem texto do scanner (≥ 50 caracteres) deve passar
  pelo OCR de novo? → A: Não por padrão. Com `--ocr-force`, também passam pelo OCR as páginas
  majoritariamente imagem (≥ 80% da área), mesmo com texto.
- Q: Depois da pesquisa (mesmo acerto, OCR do Windows ~13× mais rápido, ~2 MB contra ~287 MB),
  qual deve ser o motor padrão? → A: OCR do Windows. RapidOCR passa a ser a alternativa para
  escaneados difíceis. Sem troca automática de motor: se o padrão não estiver pronto, a execução
  é recusada com instruções. O teste de aprovação continua comparando os dois.
- Q: O texto guardado (com dados pessoais) deve ser cifrado no disco? → A: Não. Fica no perfil
  local do usuário, protegido pela conta do Windows, nunca sai da máquina e pode ser apagado com
  `clear-cache`; mesmo nível de proteção dos PDFs originais.

### Session 2026-11-26 (após o teste de aprovação no escritório)

- Q: O teste de aprovação real deu windows 0/9 e rapidocr 5/9. Qual a causa? → A: As folhas são
  digitalizadas em pé (retrato), mas o formulário está deitado: o conteúdo está **girado 90° no
  sentido horário** dentro da página. A pesquisa reproduziu o caso: sem corrigir a orientação o
  windows lê 0 palavras; corrigida, acerta 4/4.
- Q: Como tratar a orientação? → A: Automaticamente, por página: tentar primeiro a correção do
  giro horário (o caso mais comum no arquivo do usuário), depois a orientação normal, anti-horária
  e 180°; parar na primeira que der um texto bom; cada execução aprende qual orientação está
  funcionando e passa a começar por ela. Uma opção manual (`--ocr-rotate`) fixa a orientação para
  ganhar velocidade.
- Q: Trocar o motor padrão para o rapidocr? → A: Adiado até um novo teste de aprovação com a
  orientação corrigida, porque o 0% do windows vinha da rotação.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Encontrar o funcionário também nas páginas escaneadas (Priority: P1)

Parte dos documentos do RH é escaneada, como recibos de ponto assinados. Hoje o `spdf` só avisa
que essas páginas "não têm texto" e não olha para elas. O analista quer que, ao pedir `--ocr`,
essas páginas também sejam lidas, e que as que contêm o funcionário entrem no resultado junto com
as demais. O OCR é aplicado só onde precisa, para não deixar a busca lenta sem necessidade.

**Why this priority**: é o valor central da etapa. Sem ele, parte do arquivo fica de fora de
toda busca.

**Independent Test**: numa pasta com PDFs com texto e PDFs escaneados contendo o termo, executar
com e sem `--ocr` e verificar que só a execução com `--ocr` encontra as páginas escaneadas, e que
as páginas com texto são encontradas nas duas.

**Acceptance Scenarios**:

1. **Given** um PDF escaneado (páginas sem texto) cuja página 2 mostra "MARIA JOSÉ DA SILVA",
   **When** o usuário executa `spdf e -t "maria jose" -i D:\RH --ocr`, **Then** a página 2 entra
   no PDF gerado e o relatório indica que ela foi encontrada via OCR.
2. **Given** a mesma pasta, **When** o usuário executa sem `--ocr`, **Then** o resultado é o da
   versão 0.2.0: a página escaneada não é verificada e o resumo informa quantas páginas ficaram
   sem texto, sugerindo `--ocr` (com as adições compatíveis do FR-006).
3. **Given** um PDF cujas páginas têm texto adequado, **When** o usuário executa com `--ocr`,
   **Then** nenhuma dessas páginas passa pelo OCR.
4. **Given** uma página com pouco texto (ex.: só um cabeçalho digitado sobre uma imagem
   escaneada), **When** o usuário executa com `--ocr`, **Then** a página passa pelo OCR e é
   encontrada se o termo estiver no texto original **ou** no texto do OCR.
5. **Given** uma página escaneada com texto do scanner de má qualidade (≥ 50 caracteres) em que o
   nome está ilegível, **When** o usuário executa com `--ocr`, **Then** ela não passa pelo OCR;
   **When** executa com `--ocr --ocr-force`, **Then** ela passa pelo OCR e é encontrada se o OCR
   ler o nome.
6. **Given** o OCR leu "MARIA JOSE" sem acento, **When** o usuário busca "maria josé" no modo
   padrão, **Then** a página é encontrada (o modo padrão já ignora acentos).
7. **Given** uma execução com `--ocr`, **When** ela termina, **Then** o resumo informa quantas
   páginas passaram pelo OCR e a entrada continua intacta.

---

### User Story 2 - Repetir buscas sem esperar o OCR de novo (Priority: P2)

O OCR é lento: segundos por página. O analista costuma buscar várias pessoas no mesmo arquivo, em
dias diferentes. Ele quer que, na segunda busca, as páginas que já passaram pelo OCR não sejam
processadas de novo.

**Why this priority**: sem isso, cada busca com OCR sobre o arquivo inteiro custaria o mesmo
tempo longo, tornando o recurso pouco prático no dia a dia.

**Independent Test**: executar duas buscas com `--ocr` (termos diferentes) sobre a mesma pasta e
medir que a segunda é muito mais rápida e dá os mesmos resultados de OCR.

**Acceptance Scenarios**:

1. **Given** uma busca com `--ocr` já executada sobre uma pasta, **When** o usuário busca outro
   termo com `--ocr` na mesma pasta, **Then** as páginas já reconhecidas não passam pelo OCR de
   novo e o resultado é o mesmo que seria sem o reaproveitamento.
2. **Given** um PDF que foi alterado ou substituído desde a última busca, **When** o usuário
   busca de novo, **Then** as páginas desse PDF passam pelo OCR outra vez.
3. **Given** um texto reconhecido pelo motor A, **When** o usuário busca com o motor B, **Then**
   o texto do motor A não é reaproveitado para o motor B.
4. **Given** o usuário quer ignorar o que foi guardado, **When** executa com `--no-cache`,
   **Then** todas as páginas que precisam de OCR são processadas de novo.
5. **Given** o usuário quer apagar o texto guardado (por exemplo, por privacidade), **When**
   executa `spdf clear-cache`, **Then** todo o conteúdo guardado é removido e o comando informa
   quanto espaço foi liberado.
6. **Given** uma execução com OCR interrompida com Ctrl+C, **When** o usuário executa de novo,
   **Then** as páginas reconhecidas antes da interrupção são reaproveitadas.

---

### User Story 3 - Escolher e verificar o motor de OCR (Priority: P3)

O analista quer saber quais motores estão instalados e prontos no computador, poder usar o
RapidOCR quando ele funcionar melhor em escaneados difíceis e receber instruções claras quando
algo estiver faltando.

**Why this priority**: o motor padrão já atende à P1. Escolha e diagnóstico são refinamentos.

**Independent Test**: com os dois motores instalados, executar `spdf check-ocr` e uma busca com
`--ocr-engine rapidocr`; depois, numa instalação sem motores, verificar as mensagens de erro.

**Acceptance Scenarios**:

1. **Given** os dois motores instalados, **When** o usuário executa `spdf check-ocr`, **Then** vê
   cada motor com o estado (pronto ou o motivo de não estar pronto) e qual é o padrão.
2. **Given** o RapidOCR pronto, **When** o usuário executa com `--ocr --ocr-engine rapidocr`,
   **Then** a busca usa esse motor e o relatório reflete o resultado dele.
3. **Given** nenhum motor instalado, **When** o usuário executa com `--ocr`, **Then** a execução é
   recusada antes de começar (código 2), com a instrução de como instalar o motor padrão
   (`windows`).
4. **Given** o OCR do Windows instalado mas sem o idioma português no Windows, **When** o usuário
   executa com `--ocr` (motor padrão), **Then** a execução é recusada antes de começar (código 2),
   explicando como instalar o idioma ou como usar `--ocr-engine rapidocr`; o `spdf` **não** troca
   de motor sozinho.
5. **Given** o usuário pede um motor inexistente (`--ocr-engine xyz`), **When** executa, **Then**
   recebe erro de uso (código 2) com a lista de motores disponíveis.
6. **Given** um motor de OCR de terceiros instalado, **When** o usuário executa `spdf check-ocr`,
   **Then** esse motor aparece na lista e pode ser escolhido com `--ocr-engine`.

### Edge Cases

- **Falha do OCR numa página** (erro do motor, imagem ilegível): a página é contada como não
  verificada; o arquivo continua sendo processado e suas demais páginas encontradas entram no
  resultado; o resumo e o relatório informam a falha, e o código de saída é 3.
- **PDF com senha ou corrompido**: mesmo comportamento da 0.2.0 (não verificado), com ou sem OCR.
- **`--ocr` com `--dry-run`**: o OCR é executado normalmente (e o texto é guardado para as próximas
  buscas), mas nenhum arquivo de resultado é gravado.
- **`--ocr` com `--exact`**: o OCR pode perder acentos ou trocar letras; a busca literal pode não
  encontrar. A ajuda e a documentação avisam.
- **Opções de OCR sem `--ocr`** (`--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`,
  `--ocr-rotate`, `--no-cache`): erro de uso (código 2), para evitar a impressão de que o OCR
  está ligado.
- **Folha em pé com formulário deitado** (conteúdo girado 90°): com `--ocr-rotate auto`, a
  orientação é corrigida automaticamente; o texto guardado é o da orientação escolhida.
- **Página escaneada em branco** (separadores): com `auto`, nenhuma orientação dá texto bom, e as
  tentativas custam até 4 OCRs nessa página, só na primeira vez (o resultado fica guardado).
- **Mesma página com outro `--ocr-rotate`**: o texto guardado com uma opção de giro não é
  reaproveitado com outra.
- **Página escaneada com texto ruim gravado pelo scanner** (≥ 50 caracteres): sem `--ocr-force`,
  não passa pelo OCR e é comparada com o texto existente; com `--ocr-force`, passa pelo OCR e é
  comparada com os dois textos.
- **PDF digital com imagem de fundo ocupando a página** (ex.: formulário da folha): sem
  `--ocr-force`, não passa pelo OCR (tem texto adequado); com `--ocr-force`, passa, ao custo de
  tempo, apenas na primeira vez (o texto fica guardado).
- **Arquivo movido ou renomeado**: é tratado como arquivo novo; o OCR é refeito.
- **Página muito grande ou de resolução muito alta** (ex.: plantas em A0): a imagem enviada ao
  motor tem o lado maior limitado a 10.000 pixels, com a resolução reduzida proporcionalmente; não
  pode esgotar a memória.
- **Arquivo do OneDrive só na nuvem**: baixado como na 0.2.0, depois processado com OCR se
  necessário.
- **Texto guardado atingindo o teto de 1 GB**: as entradas usadas há mais tempo são descartadas
  automaticamente (ex.: de arquivos apagados ou movidos, que nunca mais são usadas); nenhuma busca
  falha por isso.
- **PDF editado ou substituído**: o texto antigo daquelas páginas é substituído pelo novo, não
  acumulado.

## Requirements *(mandatory)*

### Functional Requirements

**Ativação e seleção de páginas**

- **FR-001**: O OCR DEVE ficar desligado por padrão e ser ativado com `--ocr` no `spdf extract`
  (e no atalho `spdf e`).
- **FR-002**: Com `--ocr`, o sistema DEVE aplicar OCR apenas às páginas que: (a) não têm texto; ou
  (b) têm menos caracteres que o mínimo configurável `--ocr-min-chars` (padrão 50).
- **FR-002a**: Com `--ocr --ocr-force`, o sistema DEVE aplicar OCR também às páginas cujas imagens
  ocupam pelo menos 80% da área da página, mesmo que tenham texto (ex.: texto de má qualidade
  gravado pelo scanner). `--ocr-force` sem `--ocr` é erro de uso.
- **FR-002b**: Por padrão (`--ocr-rotate auto`), o sistema DEVE descobrir a orientação do conteúdo
  de cada página que passa pelo OCR. Ele tenta as orientações na ordem: conteúdo girado no sentido
  horário (corrigido), sem giro, anti-horário, 180°, começando pela que mais deu certo nas páginas
  anteriores da execução, e para na primeira com resultado bom (texto com palavras reconhecíveis
  do português). Se nenhuma for boa, usa a de melhor resultado.
- **FR-002c**: `--ocr-rotate cw|ccw|180|none` DEVE fixar a orientação do conteúdo (como ele aparece
  girado na folha), sem tentativas. `--ocr-rotate` sem `--ocr` é erro de uso.
- **FR-003**: Páginas com texto adequado NÃO DEVEM passar pelo OCR.
- **FR-004**: Quando uma página tiver texto original e texto de OCR, ela DEVE ser incluída se
  qualquer um dos dois contiver o termo, segundo a regra de comparação escolhida.
- **FR-005**: O sistema DEVE aceitar `--ocr-dpi` (padrão 300), a resolução usada para ler a página
  como imagem.
- **FR-006**: Sem `--ocr`, o comportamento DEVE ser idêntico ao da versão 0.2.0 (mesmas páginas,
  arquivos e códigos de saída), com duas adições compatíveis: o resumo sugere `--ocr` quando houver
  páginas sem texto, e o `relatorio.csv` ganha ao fim a coluna `via_ocr` (sempre `não`), mantendo
  as 5 colunas anteriores na mesma posição.

**Motores**

- **FR-007**: Os motores de OCR DEVEM ser extensões instaláveis à parte. Sem nenhuma instalada, o
  `spdf` DEVE continuar funcionando normalmente para PDFs com texto.
- **FR-008**: O sistema DEVE descobrir automaticamente os motores instalados, inclusive os de
  terceiros, sem mudança no núcleo.
- **FR-009**: O projeto DEVE oferecer dois motores: `windows` (padrão) e `rapidocr`. Se o motor
  escolhido (ou o padrão) não estiver pronto, o sistema NÃO DEVE trocar de motor por conta própria.
- **FR-010**: `--ocr-engine NOME` DEVE escolher o motor para a execução. Usado sem `--ocr`, é erro
  de uso.
- **FR-011**: Se o motor escolhido não estiver instalado, não estiver pronto ou não existir, a
  execução DEVE ser recusada antes de começar (código 2), com o motivo e a instrução de como
  resolver (ex.: comando de instalação, idioma do Windows).
- **FR-012**: O subcomando `spdf check-ocr` DEVE listar os motores instalados, o estado de cada um
  (pronto ou motivo), qual é o padrão e o uso do texto guardado em relação ao teto (ex.:
  "48 MB de 1 GB, 24.310 páginas").
- **FR-013**: Um motor feito para uma versão incompatível da interface de extensões DEVE ser
  recusado com uma mensagem clara, sem derrubar o programa.

**Reaproveitamento (cache)**

- **FR-014**: O texto obtido por OCR DEVE ser guardado no perfil local do usuário (pasta não
  sincronizada com a nuvem), **nunca** dentro da pasta de entrada. Não é cifrado: a proteção é a da
  conta do Windows, a mesma dos PDFs originais. A documentação DEVE informar que esse texto contém
  dados pessoais e como apagá-lo.
- **FR-015**: Cada texto guardado DEVE ser identificado por caminho do arquivo + número da página
  + motor, havendo no máximo uma entrada para essa combinação. O tamanho e a data de modificação
  do arquivo e a resolução servem para conferir a validade: o texto só é reaproveitado se os três
  forem iguais; caso contrário, o OCR é refeito e o novo texto **substitui** o antigo.
- **FR-016**: `--no-cache` DEVE fazer o OCR ser refeito em todas as páginas que precisam dele,
  substituindo o que está guardado.
- **FR-017**: O subcomando `spdf clear-cache` DEVE remover todo o texto guardado e informar o
  espaço liberado.
- **FR-017a**: O espaço ocupado pelo texto guardado DEVE ter um teto de 1 GB. Ao ultrapassá-lo, o
  sistema DEVE descartar automaticamente as entradas usadas há mais tempo (cada entrada registra a
  data do último uso) até voltar abaixo do teto. O descarte nunca altera resultados: apenas faz o
  OCR daquelas páginas ser refeito quando forem necessárias de novo.
- **FR-018**: Páginas reconhecidas antes de uma interrupção (Ctrl+C) DEVEM ficar guardadas.

**Relatório e resumo**

- **FR-019**: O `relatorio.csv` DEVE ganhar a coluna `via_ocr` (`sim`/`não`), acrescentada depois
  das colunas existentes.
- **FR-020**: O resumo DEVE informar quantas páginas passaram pelo OCR, quantas foram
  reaproveitadas do cache e quantas falharam no OCR.
- **FR-021**: Páginas em que o OCR falhar DEVEM ser informadas no resumo e no relatório e tornam o
  código de saída `3`.

**Recursos e segurança**

- **FR-022**: O processamento com OCR DEVE limitar a quantidade de páginas reconhecidas ao mesmo
  tempo, de forma a não esgotar a memória de um computador comum.
- **FR-023**: `check-ocr` e `clear-cache` NÃO DEVEM ter atalho de uma letra (008).

### Key Entities *(include if feature involves data)*

- **Motor de OCR**: uma extensão instalada que transforma a imagem de uma página em texto. Tem
  nome, estado (pronto ou motivo), indicação de padrão e a versão da interface que implementa.
- **Texto de página**: passa a ter origem: camada de texto do PDF ou OCR (com o motor usado).
- **Texto guardado (cache)**: o texto de OCR de uma página, identificado por caminho do arquivo +
  número da página + motor (uma entrada por combinação). Registra também tamanho e data de
  modificação do arquivo e resolução (para conferir a validade) e a data do último uso (para o
  descarte). Contém dados pessoais.
- **Falha de OCR**: uma página que precisava de OCR e não pôde ser reconhecida, com o motivo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: No teste de aprovação com ~20 páginas escaneadas reais, o motor padrão permite
  encontrar o funcionário em pelo menos 90% das páginas em que ele aparece.
- **SC-002**: Uma segunda busca com `--ocr` sobre a mesma pasta, sem arquivos alterados, é pelo
  menos 10 vezes mais rápida na parte de OCR que a primeira.
- **SC-003**: Sem `--ocr`, o tempo de uma busca não piora mais que 5% em relação à versão 0.2.0.
- **SC-004**: Uma busca com `--ocr` sobre o arquivo inteiro conclui num computador comum de
  escritório (8 GB de memória) sem esgotar a memória.
- **SC-005**: Em 100% das execuções, nada é alterado ou criado na pasta de entrada (herdado da 001).
- **SC-006**: Para 100% das páginas encontradas, o relatório indica se vieram do OCR.
- **SC-007**: Um usuário sem nenhum motor instalado entende, só pela mensagem de erro, o que
  instalar para usar `--ocr`.
- **SC-008**: O espaço em disco do texto guardado nunca passa de 1 GB após o término de uma
  execução, por mais buscas que sejam feitas.
- **SC-009**: Em páginas escaneadas com o conteúdo girado 90° no sentido horário, o motor padrão
  encontra o nome com a mesma taxa de acerto que em páginas sem giro; num arquivo em que a maioria
  das páginas tem a mesma orientação, em média no máximo 1,2 OCR por página na primeira passada.

## Assumptions

- O idioma do OCR é português; uma opção para escolher outro idioma fica fora desta etapa.
- O OCR do Windows depende do idioma português instalado no Windows (normalmente presente num
  Windows em português).
- A configuração permanente do motor (`spdf config`) é a etapa 009; aqui, a escolha é por
  execução e o teto do texto guardado é fixo em 1 GB (configurável a partir da 009).
- Tesseract está fora do escopo; nada impede que um terceiro o ofereça como extensão.
- O teste de aprovação (SC-001) é rodado pelo usuário no escritório, com um script fornecido pelo
  projeto; apenas as métricas (acertos, tempo por página) são compartilhadas.
- O texto guardado contém dados pessoais de funcionários; fica sem cifragem no perfil local do
  usuário, considerado protegido pela conta do Windows, e pode ser apagado a qualquer momento com
  `spdf clear-cache`.
- O OCR leva da ordem de segundos por página; a primeira busca com OCR sobre muitos escaneados
  pode levar bastante tempo, e o reaproveitamento torna as seguintes rápidas.
