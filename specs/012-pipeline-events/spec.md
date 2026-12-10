# Feature Specification: Eventos e cancelamento nos pipelines

**Feature Branch**: `feat/012-pipeline-events`

**Created**: 2026-12-09

**Status**: Ready for implementation

**Input**: User description: "Separar a apresentação dos pipelines: o `extract`, o `find`, o `extract --from-csv` e o `ocr fill` passam a informar o andamento, as estimativas, cada arquivo processado e o resumo a um ouvinte, em vez de escrever direto no console, e aceitam um pedido de cancelamento e uma confirmação antes das etapas longas. O console atual passa a ser um desses ouvintes, e a saída da linha de comando continua exatamente a mesma. Nenhuma funcionalidade nova para o usuário. Os avisos são dados simples, que podem virar JSON, para que uma interface futura em qualquer tecnologia (013) possa consumi-los."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (012 e 013), `docs/CLI.md` (saídas, `-q`, `-v`, `--dry-run`,
> `--log`, códigos de saída), `docs/ARQUITETURA.md` (pipeline e camadas),
> `specs/011-ocr-command/` (`ocr fill`: estimativa, amostra e Ctrl+C) e ADR 0015 (segundo
> executável previsto para a janela).

## Clarifications

### Session 2026-12-07 (decisões registradas no roadmap)

- Q: Por que separar a apresentação agora? → A: É a preparação da janela (013). Hoje os pipelines
  escrevem direto no terminal e tratam o Ctrl+C por dentro; uma janela não tem terminal nem
  Ctrl+C.
- Q: Muda alguma coisa para quem usa a linha de comando? → A: **Não.** A saída continua idêntica,
  letra por letra, e os testes atuais conferem as mensagens.
- Q: As regras de busca mudam? → A: **Não.** Os filtros e as regras continuam os mesmos; muda só a
  ligação entre o processamento e quem apresenta o resultado.
- Q: Precisa de ADR? → A: Sim, uma ADR própria.

### Session 2026-12-09 (conversa sobre a 013)

- Q: A janela da 013 pode ser feita em outra tecnologia? → A: A escolha fica aberta para a 013. Por
  isso, os avisos desta etapa são **dados simples, que podem virar JSON** sem perder nada: uma
  janela em Python os recebe direto, e uma em outra tecnologia poderia recebê-los convertidos.
- Q: Esta etapa já cria uma opção para mostrar os avisos em JSON? → A: **Não.** Seria uma
  funcionalidade nova; a conversão é garantida por teste, e a opção, se for útil, entra junto com
  quem a usar (013 ou depois).

### Session 2026-12-09 (`/speckit-clarify`)

- Q: Ao pedir para parar (botão na 013 ou Ctrl+C), o programa espera terminar o arquivo em
  andamento, como hoje, ou para depois da página em andamento? → A: **Para depois da página em
  andamento** (no OCR; sem OCR, depois do arquivo, que é rápido), para o botão e para o Ctrl+C, e
  **avisa na hora** que o pedido foi recebido (a janela mostra "parando..."; a linha de comando
  não muda). Um PDF parado no meio (ex.: na página 59 de 100) aparece como interrompido, nunca
  como "sem resultado"; o texto das páginas já lidas fica guardado, e a execução seguinte lê só as
  que faltam.
- Q: No `extract`, no `find` e no `extract --from-csv` com OCR, o andamento é informado também por
  página ou só por arquivo? → A: **Por arquivo e, com OCR, também por página** (qual arquivo, qual
  página, de quantas). O terminal ignora o andamento por página e continua igual. Como desenhar
  (uma barra de arquivos com uma linha por arquivo em andamento, por exemplo) é decisão da 013.
- Q: A pergunta antes de baixar arquivos só na nuvem entra nesta etapa, ou só a do `ocr fill`? →
  A: **As duas nesta etapa:** a do `ocr fill` (depois da estimativa) e a da nuvem (antes de
  baixar, nos quatro comandos). Usam o mesmo mecanismo; o "não" da nuvem tem o efeito do
  `--skip-cloud`.

## User Scenarios & Testing *(mandatory)*

Os "usuários" desta etapa são três: quem usa a linha de comando (que não pode perceber
diferença), o mantenedor (que ganha pipelines testáveis sem capturar a tela) e a futura janela
(013), que precisa acompanhar, cancelar e confirmar.

### User Story 1 - A linha de comando continua exatamente igual (Priority: P1)

Quem usa o `spdf` no terminal roda os mesmos comandos de sempre e vê as mesmas mensagens, na mesma
ordem, com os mesmos números, as mesmas tabelas, os mesmos arquivos gerados e os mesmos códigos de
saída. Nada indica que a apresentação passou a ser um ouvinte.

**Why this priority**: É a condição para a etapa existir: uma refatoração que muda a saída quebra
a confiança de quem já usa o programa e os scripts que dependem dele.

**Independent Test**: Rodar um conjunto de referência de execuções (os quatro pipelines, em cada
modo de saída, com e sem OCR, com falhas, nuvem e interrupção) na 0.9.0 e na versão nova, e
comparar a saída, os arquivos gerados e os códigos.

**Acceptance Scenarios**:

1. **Given** uma pasta de exemplo com PDFs com texto, escaneados, protegidos e corrompidos,
   **When** o usuário roda `extract`, `find`, `extract --from-csv` e `ocr fill` em cada modo de
   saída (normal, `-q`, `-v`, `--dry-run`, `--log`), **Then** a saída de cada comando é igual à da
   0.9.0, caractere por caractere, e os códigos de saída são os mesmos.
2. **Given** as mesmas execuções, **When** elas terminam, **Then** os PDFs gerados, o
   `relatorio.csv`, a lista do `find --csv`, o log e o cache do OCR têm o mesmo conteúdo da 0.9.0
   (salvo datas e tempos), e a pasta de entrada não muda.
3. **Given** uma execução longa, **When** o usuário aperta Ctrl+C, **Then** as mensagens, o resumo
   e o código são os de hoje: o que terminou fica, o resto aparece como interrompido e o código é 3.
   Só a espera diminui: a execução para depois da página em andamento, não do arquivo (FR-010a).

---

### User Story 2 - Outro apresentador acompanha uma execução (Priority: P2)

Um apresentador diferente do terminal (nos testes, um ouvinte de teste; na 013, a janela) recebe,
em ordem, tudo o que acontece numa execução: o início, o andamento, as estimativas, cada arquivo
terminado, os avisos e o resumo final. Com esses avisos ele consegue mostrar tudo o que o
terminal mostra, sem ler a tela e sem repetir regras do programa.

**Why this priority**: É o objetivo da etapa: sem isso a janela teria que imitar o terminal ou
duplicar as regras.

**Independent Test**: Rodar os quatro pipelines com um ouvinte de teste e, só a partir dos avisos
recebidos, montar um resumo igual ao do terminal; converter cada aviso em JSON e de volta e obter
o mesmo aviso.

**Acceptance Scenarios**:

1. **Given** uma execução do `extract` com um ouvinte de teste, **When** ela termina, **Then** o
   ouvinte recebeu, em ordem, o início (com o total de arquivos), um aviso por arquivo terminado
   (encontrado, sem resultado ou com falha), os avisos (ex.: arquivos na nuvem) e o resumo, com os
   mesmos números e o mesmo código de saída do terminal.
2. **Given** um `ocr fill` com um ouvinte de teste, **When** ele passa pelo levantamento, pela
   estimativa, pela amostra e pelo OCR, **Then** o ouvinte recebe o andamento do levantamento por
   arquivo, a estimativa de volume, o tempo estimado, o andamento do OCR por página e o resumo.
3. **Given** qualquer aviso recebido, **When** ele é convertido em JSON e lido de volta, **Then** o
   resultado é igual ao aviso original.
4. **Given** uma execução sem nenhum ouvinte de apresentação (só o resultado final interessa),
   **When** ela termina, **Then** o resultado é o mesmo de uma execução acompanhada.

---

### User Story 3 - Cancelar sem Ctrl+C (Priority: P3)

Quem acompanha uma execução por outro meio que não o terminal (um botão Parar, na 013) pede o
cancelamento a qualquer momento. O efeito é o mesmo do Ctrl+C: o programa para de começar trabalho
novo, mantém o que terminou, lista o resto como interrompido e termina com o código 3, sem deixar
processos para trás.

**Why this priority**: Sem cancelamento, uma janela não consegue parar um `ocr fill` de horas; é o
segundo requisito da 013 depois do acompanhamento.

**Independent Test**: Pedir o cancelamento no meio de cada pipeline (com vários processos) e
comparar o resultado com o de um Ctrl+C no mesmo ponto.

**Acceptance Scenarios**:

1. **Given** um `extract -w 4` em andamento, **When** o cancelamento é pedido, **Then** os PDFs já
   gerados ficam, os arquivos não terminados aparecem como interrompidos no resumo e no relatório,
   o código é 3 e nenhum processo do `spdf` sobra.
2. **Given** um `ocr fill` em andamento, **When** o cancelamento é pedido, **Then** o texto já lido
   fica guardado e um `fill` seguinte continua de onde parou, como depois de um Ctrl+C.
3. **Given** um cancelamento já pedido, **When** ele é pedido de novo, **Then** nada muda: a
   execução termina uma vez só, com um resumo só.
4. **Given** um `ocr fill` lendo a página 59 de um PDF escaneado de 100 páginas, **When** o
   cancelamento é pedido, **Then** a execução para depois dessa página, o ouvinte recebe na hora o
   aviso de que está parando, o PDF aparece como interrompido, e um `fill` ou um `extract --ocr`
   seguinte lê só as páginas 60 a 100, reaproveitando as 59 guardadas.

---

### User Story 4 - Confirmar antes das etapas longas (Priority: P4)

Antes de uma etapa longa ou custosa, o programa faz uma pergunta ao apresentador, com as
informações para decidir. A linha de comando responde "sim" sozinha, como acontece hoje; a janela
(013) poderá perguntar à pessoa.

**Why this priority**: Torna a janela mais segura (a pessoa vê a estimativa antes de horas de OCR,
ou o volume antes de baixar arquivos da nuvem), mas a janela ainda funciona sem isso, respondendo
"sim" como a linha de comando.

**Independent Test**: Com um ouvinte de teste que responde "não", rodar um `ocr fill` e uma busca
numa pasta com arquivos só na nuvem e conferir que o resultado é o do `--dry-run` e o do
`--skip-cloud`, respectivamente.

**Acceptance Scenarios**:

1. **Given** um `ocr fill`, **When** a estimativa e a amostra de tempo terminam, **Then** o
   programa pergunta se deve continuar, informando páginas, volume e tempo estimados; na linha de
   comando, a resposta é "sim" sem esperar e sem mudar a saída.
2. **Given** a mesma pergunta respondida com "não", **When** a execução termina, **Then** o
   resultado é o mesmo de um `ocr fill --dry-run` (o texto da amostra fica guardado), com o código
   correspondente.
3. **Given** uma busca numa pasta com arquivos só na nuvem, **When** o programa vai baixá-los,
   **Then** pergunta antes, informando quantos arquivos e quantos bytes; respondido "não", o
   resultado é o mesmo de `--skip-cloud` (os arquivos aparecem como não verificados).
4. **Given** uma execução com `--skip-cloud` ou `--dry-run`, **When** ela roda, **Then** a pergunta
   correspondente não é feita, porque não há etapa a confirmar.

---

### Edge Cases

- **Cancelamento antes de começar** (durante a descoberta dos arquivos): nenhum arquivo é
  processado; os arquivos já descobertos aparecem como interrompidos; código 3.
- **Cancelamento durante uma pergunta de confirmação:** vale como "não" seguido de cancelamento: a
  execução termina como interrompida (código 3), sem começar a etapa perguntada.
- **Cancelamento depois do fim:** não tem efeito.
- **Cancelamento e Ctrl+C juntos:** uma interrupção só, com um resumo só.
- **Ouvinte com erro** (falha ao apresentar um aviso): a execução para como numa interrupção, sem
  processos sobrando e sem tocar a entrada; a causa vai para o log e aparece numa mensagem.
- **Ouvinte lento:** nenhum aviso se perde nem chega fora de ordem; a execução pode esperar o
  ouvinte, mas o resultado não muda.
- **`-q` e `-v`:** os avisos são sempre os mesmos; é o console que decide o que mostrar em cada
  modo, como hoje.
- **Saída redirecionada para arquivo ou sem terminal** (ex.: agendador de tarefas): a saída
  continua igual à da 0.9.0 nesse caso também, inclusive sem barras de andamento.
- **Avisos com caminhos e termos com acentos, espaços ou mais de 260 caracteres:** continuam
  iguais depois de convertidos em JSON e lidos de volta.
- **Execução recusada antes de começar** (erro de uso, código 2): a mensagem e o código são os de
  hoje; nenhum aviso de andamento é emitido.

## Requirements *(mandatory)*

### Functional Requirements

**Avisos**

- **FR-001**: O `extract`, o `find`, o `extract --from-csv` e o `ocr fill` DEVEM informar a um
  ouvinte, e não mais escrever diretamente no terminal:
  - o início, com o que será processado;
  - o andamento: por arquivo no `extract`, no `find` e no `extract --from-csv`, e também por
    página quando a página passa pelo OCR (arquivo, página e total de páginas do arquivo); por
    arquivo no levantamento e por página no OCR do `ocr fill`. Com vários processos (`-w`), há
    andamento de vários arquivos ao mesmo tempo, cada aviso identificando o seu arquivo;
  - as estimativas: volume de arquivos na nuvem; volume, teto e tempo no `ocr fill`;
  - cada arquivo terminado, com o resultado ou a falha;
  - os avisos durante a execução (ex.: linhas inválidas da lista, páginas que não conferem mais);
  - o resumo final, com o código de saída.
- **FR-002**: Tudo o que o terminal mostra hoje nesses quatro comandos DEVE vir dos avisos: nenhuma
  informação da saída pode ter outra origem.
- **FR-003**: Os avisos DEVEM ser entregues em ordem, um de cada vez, ao ouvinte da execução.
- **FR-004**: Cada aviso DEVE ser um dado simples, com um tipo nomeado e campos de texto, números,
  valores sim/não, listas desses valores e registros compostos deles (ex.: o resumo, com cada PDF
  e cada página encontrada), que possa ser convertido em JSON e lido de volta sem perder nada. Os tipos e os campos DEVEM ser documentados, como contrato para a 013.
- **FR-005**: Os avisos DEVEM ficar dentro do programa: nada é enviado para fora da máquina nem
  gravado em arquivo novo por causa deles (Princípio II). O log (`--log`) continua com as linhas
  de hoje; ganha linhas só nas situações novas desta etapa: PDF parado no meio
  (`interrupted ... page=N of=M`) e erro no ouvinte.

**Linha de comando**

- **FR-006**: A apresentação no terminal DEVE passar a ser um ouvinte, e a saída de cada comando
  DEVE continuar idêntica à da 0.9.0 em todos os modos (normal, `-q`, `-v`, `--dry-run`, `--log`,
  com e sem terminal), com os mesmos códigos de saída.
- **FR-007**: Nenhum comando, opção, mensagem ou arquivo novo DEVE aparecer para o usuário, salvo
  a mensagem de erro do ouvinte (FR-017), que não aparece em uso normal da linha de comando; o
  `--help` de todos os comandos fica igual.
- **FR-008**: As regras de busca, de OCR, de extração e de relatório NÃO DEVEM mudar: as mesmas
  páginas são encontradas e os mesmos arquivos são gerados.

**Cancelamento**

- **FR-009**: Uma execução DEVE aceitar um pedido de cancelamento a qualquer momento, vindo de
  fora do processamento (ex.: de um botão).
- **FR-010**: O cancelamento DEVE ter o mesmo efeito do Ctrl+C: não começa trabalho novo, mantém o
  que terminou (PDFs gerados, texto guardado no cache), lista o que faltou como interrompido no
  resumo e no relatório, termina com o código 3 e não deixa processos do `spdf` para trás.
- **FR-010a**: O cancelamento e o Ctrl+C DEVEM parar **depois da página em andamento** em cada
  processo, quando há OCR, e depois do arquivo em andamento, quando não há (a leitura sem OCR é
  rápida). Não é preciso esperar o fim de um PDF escaneado longo.
- **FR-010b**: Um PDF parado no meio DEVE aparecer como **interrompido** no resumo e no
  relatório, nunca como "sem resultado" e nunca com os resultados parciais tratados como
  completos (Princípio III). No `extract`, nenhum PDF parcial desse arquivo é gerado. O texto das
  páginas já lidas pelo OCR DEVE ficar guardado, e a execução seguinte DEVE ler só as páginas que
  faltam.
- **FR-010c**: Assim que o pedido de cancelamento for recebido, o ouvinte DEVE receber um aviso de
  que a execução está parando, antes do resumo. O terminal não mostra nada novo por causa desse
  aviso.
- **FR-011**: O Ctrl+C no terminal DEVE continuar com as mesmas mensagens, o mesmo resumo e o
  mesmo código de hoje; só fica mais rápido (FR-010a).
- **FR-012**: Pedidos repetidos de cancelamento, ou cancelamento e Ctrl+C juntos, DEVEM resultar em
  uma única interrupção.

**Confirmação**

- **FR-013**: O programa DEVE perguntar ao ouvinte antes de duas etapas, com as informações para
  decidir:
  - no `ocr fill`, depois da estimativa e da amostra de tempo, antes do OCR das páginas restantes
    (páginas, volume e tempo estimados);
  - em qualquer um dos quatro comandos, antes de baixar arquivos que estão só na nuvem (quantidade
    e bytes).
- **FR-014**: A linha de comando DEVE responder "sim" a toda pergunta, sem esperar e sem mudar a
  saída.
- **FR-015**: A resposta "não" DEVE ter o efeito de uma opção que já existe:
  - no `ocr fill`, o de `--dry-run`;
  - nos arquivos da nuvem, o de `--skip-cloud`.
- **FR-016**: Com `--dry-run` ou `--skip-cloud`, a pergunta correspondente NÃO DEVE ser feita.

**Integridade**

- **FR-017**: Um erro no ouvinte DEVE encerrar a execução como uma interrupção: sem processos
  sobrando, sem tocar a entrada e com a causa no log e numa mensagem.
- **FR-018**: A parte que processa NÃO DEVE depender da apresentação no terminal, e isso DEVE ser
  verificado por teste automático de arquitetura (Princípio VI).
- **FR-019**: A entrada continua somente leitura em todas as situações desta etapa: cancelamento,
  resposta "não" e erro do ouvinte (Princípio I, com o teste de hash da entrada).

### Key Entities

- **Aviso:** algo que aconteceu numa execução: tipo (início, andamento, estimativa, arquivo
  terminado, aviso, pergunta, resumo) e os dados correspondentes. Só dados simples, convertíveis
  em JSON.
- **Ouvinte:** quem recebe os avisos de uma execução e responde às perguntas. Hoje: o terminal e o
  ouvinte de teste; na 013, a janela.
- **Pedido de cancelamento:** um sinal, que pode vir de fora do processamento, para a execução
  parar como num Ctrl+C. Vale uma vez por execução.
- **Pergunta de confirmação:** um aviso que espera resposta sim ou não, com o tipo (continuar o
  OCR, baixar da nuvem) e as informações da decisão.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos testes existentes passam sem mudar nenhuma mensagem esperada.
- **SC-002**: Num conjunto de referência com pelo menos 30 execuções (os quatro comandos × os
  modos de saída, com e sem OCR, com falhas, nuvem e interrupção), a saída e os códigos são
  idênticos aos da 0.9.0 em 100% delas, salvo datas e tempos.
- **SC-003**: A partir só dos avisos recebidos por um ouvinte de teste, é possível montar o resumo
  de 100% das execuções do conjunto de referência, com os mesmos números do terminal.
- **SC-004**: 100% dos tipos de aviso voltam iguais depois de convertidos em JSON e lidos de novo.
- **SC-005**: Depois de um pedido de cancelamento, o resultado é igual ao de um Ctrl+C no mesmo
  ponto (mesmos arquivos mantidos, mesmas linhas de interrompido, código 3), e nenhum processo do
  `spdf` sobra 15 segundos depois do fim.
- **SC-005a**: Num `ocr fill` com o motor do Windows sobre PDFs escaneados de 100 páginas, a
  execução termina em até 5 segundos depois do pedido de cancelamento (ou do Ctrl+C), e o aviso
  de que está parando chega ao ouvinte em até 1 segundo.
- **SC-005b**: Em 100% dos casos testados, um PDF parado no meio aparece como interrompido, e a
  execução seguinte faz OCR só nas páginas que faltavam.
- **SC-006**: Com um ouvinte que responde "não", o resultado é igual ao do `--dry-run` (no `ocr
  fill`) e ao do `--skip-cloud` (na nuvem) em 100% dos casos testados. A única diferença é o registro de que a
  pergunta foi recusada (`declined`), que só a janela usa.
- **SC-007**: O tempo total de uma busca grande (benchmark existente) não aumenta mais de 5% em
  relação à 0.9.0.

## Assumptions

- **Escopo:** os quatro pipelines longos. O `spdf config`, o `spdf ocr` (situação) e o
  `spdf ocr clear` ficam como estão: já devolvem dados prontos para quem apresenta, são rápidos e
  não precisam de andamento nem de cancelamento.
- **Sem opção de JSON nesta etapa:** a conversão é garantida por teste; uma opção como
  `--events json` só entra junto com quem a usar (Session 2026-12-09).
- **Tempo para parar:** depois da página em andamento (FR-010a). O tempo de uma página depende do
  motor: a meta de 5 s (SC-005a) é medida com o motor do Windows; com o RapidOCR, uma página pode
  levar mais.
- **Erro do ouvinte:** termina como interrupção (código 3), por ser o caso mais próximo dos que
  existem; não cria código de saída novo.
- **Perguntas:** a linha de comando nunca pergunta nada à pessoa; o `ocr fill` continua podendo
  rodar sem ninguém olhando (decisão da 011).
- **Versão:** sem mudança visível para o usuário; o número da versão é decidido no plano.
- **Depende de:** nada novo. A 013 depende desta etapa.
