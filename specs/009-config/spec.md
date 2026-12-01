# Feature Specification: Configuração permanente (`spdf config`)

**Feature Branch**: `feat/009-config`

**Created**: 2026-11-26

**Status**: Draft

**Input**: User description: "Texto da etapa 009 do roadmap: Adicionar configuração permanente ao `spdf`. As preferências ficam num arquivo TOML no perfil do usuário (`%APPDATA%\spdf\config.toml`), nunca na entrada. Novo subcomando `spdf config` para listar a configuração em vigor (indicando o que é padrão e o que foi alterado), ler e alterar uma chave e voltar uma chave ou tudo ao padrão. Chaves iniciais: motor de OCR padrão (`windows`/`rapidocr`) e teto do cache de OCR (padrão 1 GB). A ordem de prioridade é: opção na linha de comando, depois a configuração, depois o padrão do programa. Valores inválidos são recusados com mensagem clara ao alterar; um arquivo corrompido ou com chave desconhecida gera aviso e o programa segue com os padrões, sem travar. Novas etapas devem poder registrar suas próprias chaves sem mudar o mecanismo."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (009), `docs/CLI.md`, `specs/002-ocr-cache/spec.md` (origem
> das duas chaves iniciais), Constituição (Princípios II e III).

## Clarifications

### Session 2026-11-26 (decisões tomadas em conversa antes da spec)

- Q: Fazer a 009 junto com a 003 (busca aproximada)? → A: Não. São etapas separadas; a 009 vem
  antes, para que a 003 já registre o `--fuzzy-threshold` como chave da configuração.
- Q: Onde fica o arquivo? → A: `%APPDATA%\spdf\config.toml` (perfil do usuário), separado do
  texto guardado do OCR, que continua em `%LOCALAPPDATA%\spdf`.
- Q: Quais opções já existentes viram chaves nesta etapa? → A: Além de `ocr.engine` e
  `ocr.cache_max`, as opções de OCR `--ocr-dpi`, `--ocr-rotate` e `--ocr-min-chars`, e uma chave
  para deixar o OCR sempre ligado. O OCR continua **desligado por padrão** no programa; ligá-lo
  sempre é uma escolha explícita do usuário pela configuração, que pode ser desfeita numa execução
  com `--no-ocr`. `--workers`, pasta de saída padrão e `--ocr-force` ficam fora desta etapa.

### Session 2026-12-01 (ajustes do `/speckit-plan`)

- Q: Um `ocr.engine` gravado que não está instalado deve cair no padrão com aviso (US5, cenário 3)
  ou recusar a busca (US1, cenário 6, FR-019)? → A: Recusar a busca com OCR, com instrução: não há
  troca automática de motor (decisão da 002). Só um nome mal formado é tratado como valor inválido.
  O exemplo da US5, cenário 3, passou a ser `ocr.dpi = 5000` ([research R7](research.md)).
- Q: O aviso de arquivo com problema aparece em "qualquer subcomando"? → A: Nos subcomandos que
  usam a configuração (`extract`, `check-ocr`, `config`). O `clear-cache` não a lê
  ([research R8](research.md)).

### Session 2026-12-01 (ajustes do `/speckit-analyze`)

- Q: As cópias `.bak` criadas pelo `reset --all` ficam para sempre no perfil? → A: Não. A
  constituição (Princípio II) exige que arquivos auxiliares possam ser apagados por um comando. A
  listagem mostra as cópias existentes, e um `reset --all` com o arquivo legível ou ausente apaga a
  configuração **e** as cópias. Com o arquivo ilegível, ele guarda a nova cópia e avisa que o
  próximo `reset --all` a apagará.
- Q: Sem configuração, a mensagem "`<opção>` só pode ser usado junto com `--ocr`" muda? → A: Não.
  Sem `ocr.enabled`, vale o texto da 0.3.0 (FR-003). Só os casos novos (`--no-ocr`) têm texto novo.
- Q: E se não houver `%APPDATA%` nem pasta do usuário? → A: A configuração fica indisponível:
  as buscas seguem com os padrões e um aviso; `set` e `reset` saem com código 1.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Escolher o motor de OCR uma vez só (Priority: P1)

O analista descobriu que, no arquivo dele, o `rapidocr` lê melhor certos escaneados. Hoje ele
precisa digitar `--ocr-engine rapidocr` em toda busca e às vezes esquece. Ele quer gravar essa
escolha uma vez e que toda busca com `--ocr` passe a usá-la, podendo ainda trocar o motor numa
execução específica pela linha de comando.

**Why this priority**: é a necessidade que originou a etapa, adiada na 002. Sozinha já entrega
valor.

**Independent Test**: gravar `rapidocr` como motor padrão, executar uma busca com `--ocr` sem
`--ocr-engine` e verificar no relatório/resumo que o motor usado foi o `rapidocr`; executar de
novo com `--ocr-engine windows` e verificar que a linha de comando venceu.

**Acceptance Scenarios**:

1. **Given** nenhuma configuração gravada, **When** o usuário executa `spdf config set
   ocr.engine rapidocr`, **Then** a escolha é gravada, o programa confirma a alteração e mostra
   onde ela foi gravada.
2. **Given** `ocr.engine = rapidocr` gravado, **When** o usuário executa `spdf e -t "maria jose"
   -i D:\RH --ocr`, **Then** o OCR é feito com o `rapidocr`.
3. **Given** `ocr.engine = rapidocr` gravado, **When** o usuário executa a mesma busca com
   `--ocr-engine windows`, **Then** o OCR é feito com o `windows` e nada é alterado na
   configuração gravada.
4. **Given** `ocr.engine = rapidocr` gravado, **When** o usuário executa uma busca **sem**
   `--ocr`, **Then** nenhum OCR é feito e não há erro: a chave da configuração não liga o OCR
   nem conta como uma opção `--ocr-*` usada sem `--ocr`.
5. **Given** `ocr.engine = rapidocr` gravado, **When** o usuário executa `spdf check-ocr`,
   **Then** o `rapidocr` aparece como "(padrão)" e o código de saída reflete se ele está pronto.
6. **Given** `ocr.engine = rapidocr` gravado e o `rapidocr` desinstalado depois, **When** o
   usuário executa uma busca com `--ocr`, **Then** a execução é recusada com a mesma mensagem
   da 002 para motor não instalado, acrescida de que a escolha vem da configuração e de como
   mudá-la. Não há troca automática para outro motor.

---

### User Story 2 - Ver e desfazer o que foi configurado (Priority: P1)

O analista não lembra o que alterou. Ele quer uma lista com todas as preferências em vigor,
mostrando o valor, se é o padrão do programa ou se foi alterado por ele, e onde está o arquivo.
Quer também poder voltar uma preferência, ou todas, ao padrão.

**Why this priority**: sem ver e desfazer, uma preferência esquecida muda o resultado das buscas
sem que o usuário perceba (Princípio III).

**Independent Test**: alterar uma chave, listar e conferir a marcação de "alterado"; voltar a
chave ao padrão, listar de novo e conferir a marcação de "padrão".

**Acceptance Scenarios**:

1. **Given** só `ocr.engine` alterado, **When** o usuário executa `spdf config`, **Then** vê
   todas as chaves conhecidas, cada uma com valor em vigor, indicação "padrão" ou "alterado",
   uma descrição curta, e no final o caminho do arquivo de configuração.
2. **Given** a mesma situação, **When** o usuário executa `spdf config get ocr.engine`, **Then**
   vê só o valor em vigor (útil em scripts), com código 0.
3. **Given** `ocr.engine` alterado, **When** o usuário executa `spdf config reset ocr.engine`,
   **Then** a chave volta ao padrão e é removida do arquivo.
4. **Given** várias chaves alteradas, **When** o usuário executa `spdf config reset --all`,
   **Then** todas voltam ao padrão e o arquivo de configuração é apagado.
5. **Given** nenhuma configuração gravada, **When** o usuário executa `spdf config`, **Then** vê
   todas as chaves como "padrão" e a informação de que ainda não existe arquivo de configuração.

---

### User Story 3 - Ajustar o teto do texto guardado do OCR (Priority: P2)

O texto guardado do OCR tem teto fixo de 1 GB. Num notebook com pouco disco o analista quer
reduzir esse teto; numa máquina com muito arquivo escaneado, quer aumentá-lo para não refazer OCR.

**Why this priority**: útil, mas o padrão de 1 GB atende a maioria dos casos.

**Independent Test**: gravar um teto menor que o uso atual, executar uma busca com `--ocr` e
verificar que, ao final, o espaço ocupado está dentro do novo teto; `check-ocr` mostra o novo teto.

**Acceptance Scenarios**:

1. **Given** nenhuma configuração, **When** o usuário executa `spdf config set ocr.cache_max
   500MB`, **Then** o valor é gravado e `spdf check-ocr` passa a mostrar "de 500 MB".
2. **Given** 800 MB de texto guardado e o teto reduzido para 500 MB, **When** o usuário executa
   `spdf config set ocr.cache_max 500MB`, **Then** a alteração é aceita e o programa avisa que o
   excesso será descartado na próxima busca com OCR (ou imediatamente com `spdf clear-cache`).
3. **Given** o teto de 500 MB, **When** termina uma busca com `--ocr`, **Then** o texto guardado
   não passa de 500 MB, descartando as entradas usadas há mais tempo (mesma regra da 002).
4. **Given** qualquer situação, **When** o usuário executa `spdf config set ocr.cache_max abc`
   (ou um valor fora da faixa permitida), **Then** a alteração é recusada com código 2, a
   mensagem diz o formato e a faixa aceitos, e o arquivo não é alterado.

---

### User Story 4 - Fixar como o OCR lê o meu arquivo e deixá-lo sempre ligado (Priority: P2)

No arquivo do analista, quase toda busca precisa de OCR e as folhas são digitalizadas em pé com o
formulário deitado. Ele quer gravar uma vez `--ocr-rotate cw` (e, se precisar, a resolução e o
mínimo de caracteres) e quer que o OCR fique ligado em toda busca sem digitar `--ocr`. Numa busca
específica em que sabe que não há escaneados, quer desligar o OCR só naquela execução.

**Why this priority**: elimina as opções repetidas no uso diário do arquivo real; o padrão do
programa (OCR desligado) continua servindo quem não precisa disso.

**Independent Test**: gravar `ocr.enabled = true` e `ocr.rotate = cw`; executar uma busca sem
nenhuma opção de OCR e verificar que as páginas escaneadas foram lidas com a orientação fixa e
que o resumo diz que o OCR foi ligado pela configuração; executar com `--no-ocr` e verificar que
nenhum OCR foi feito.

**Acceptance Scenarios**:

1. **Given** `ocr.enabled = true` gravado, **When** o usuário executa `spdf e -t "maria jose"
   -i D:\RH` (sem `--ocr`), **Then** o OCR é aplicado às páginas que precisam (mesmo critério da
   002) e o resumo informa que o OCR está ligado pela configuração, citando como desligá-lo.
2. **Given** `ocr.enabled = true` gravado, **When** o usuário executa a mesma busca com
   `--no-ocr`, **Then** nenhum OCR é feito, o resultado é o de uma busca sem OCR e a
   configuração gravada não muda.
3. **Given** `ocr.enabled = true` gravado, **When** o usuário informa `--ocr-dpi 400` sem
   `--ocr`, **Then** a opção é aceita (o OCR está ligado pela configuração) e vale nessa execução.
4. **Given** `ocr.rotate = cw` gravado e o OCR desligado (padrão), **When** o usuário executa uma
   busca com `--ocr`, **Then** o OCR usa a orientação horária fixa, sem tentativas; **When**
   executa com `--ocr --ocr-rotate auto`, **Then** vale a detecção automática.
5. **Given** `ocr.rotate = cw` e `ocr.dpi = 400` gravados e o OCR desligado, **When** o usuário
   executa uma busca sem `--ocr`, **Then** nenhum OCR é feito e não há erro: chaves gravadas não
   contam como opções `--ocr-*` informadas sem `--ocr`.
6. **Given** `ocr.enabled = true` gravado e o motor em vigor indisponível, **When** o usuário
   executa uma busca, **Then** a execução é recusada como na 002, e a mensagem diz que o OCR foi
   ligado pela configuração e sugere `--no-ocr` ou `spdf config reset ocr.enabled`.
7. **Given** qualquer situação, **When** o usuário executa `spdf config set ocr.dpi 1000` ou
   `spdf config set ocr.rotate diagonal`, **Then** a alteração é recusada com código 2 e a
   mensagem mostra a faixa ou os valores aceitos (os mesmos da opção de linha de comando).

---

### User Story 5 - Arquivo com problema não trava o trabalho (Priority: P2)

O arquivo de configuração pode ter sido editado à mão, ficado corrompido ou ter vindo de uma
versão mais nova do `spdf` com chaves que esta versão não conhece. A busca não pode parar por isso.

**Why this priority**: uma busca urgente não pode depender de consertar um arquivo de preferências.

**Independent Test**: escrever um arquivo inválido à mão, executar uma busca e verificar que ela
roda com os padrões e mostra um aviso; executar `spdf config` e verificar que o problema é
explicado.

**Acceptance Scenarios**:

1. **Given** um arquivo de configuração que não pode ser lido (conteúdo inválido), **When** o
   usuário executa um subcomando que usa a configuração (`extract`, `check-ocr`, `config`), **Then** aparece um aviso de uma linha dizendo que a
   configuração foi ignorada, com o caminho do arquivo, e o subcomando segue com os padrões do
   programa e com o mesmo código de saída que teria sem o arquivo.
2. **Given** um arquivo com uma chave desconhecida e uma conhecida válida, **When** o usuário
   executa uma busca, **Then** a chave conhecida vale, a desconhecida é ignorada e aparece um
   aviso citando o nome dela.
3. **Given** um arquivo com uma chave conhecida com valor inválido (ex.: `ocr.dpi = 5000`
   escrito à mão), **When** o usuário executa uma busca, **Then** essa chave usa o padrão e
   aparece um aviso citando a chave, o valor e o motivo; as demais chaves válidas valem.
4. **Given** um arquivo que não pode ser lido, **When** o usuário executa `spdf config set` ou
   `spdf config reset <chave>`, **Then** a alteração é recusada (o arquivo não é sobrescrito, para
   não perder o que o usuário escreveu), com a sugestão de corrigir o arquivo ou usar
   `spdf config reset --all`.
5. **Given** um arquivo que não pode ser lido, **When** o usuário executa `spdf config reset
   --all`, **Then** o arquivo antigo é preservado com outro nome (`config.toml.bak`, sem
   sobrescrever um `.bak` existente) e todas as chaves voltam ao padrão; a mensagem informa onde
   ficou a cópia e que o próximo `spdf config reset --all` a apagará.
6. **Given** cópias `.bak` de um `reset --all` anterior e um arquivo legível (ou nenhum arquivo),
   **When** o usuário executa `spdf config reset --all`, **Then** a configuração e as cópias são
   apagadas, e a mensagem informa quantas cópias foram removidas. A listagem do `spdf config`
   mostra as cópias existentes enquanto elas estiverem lá.

---

### User Story 6 - Etapas futuras acrescentam suas preferências (Priority: P3)

Quem desenvolve a 003 (busca aproximada) ou outra etapa quer tornar uma opção configurável só
declarando a nova chave (nome, tipo, padrão, validação, descrição e opção de linha de comando
correspondente), sem mexer em leitura, gravação, listagem ou prioridade.

**Why this priority**: não entrega valor direto ao analista agora, mas evita retrabalho em toda
etapa seguinte.

**Independent Test**: num teste automatizado, declarar uma chave fictícia e verificar que ela
aparece no `spdf config`, aceita `set`/`get`/`reset`, recusa valores inválidos e obedece à ordem
de prioridade, sem nenhuma outra alteração.

**Acceptance Scenarios**:

1. **Given** uma chave nova declarada por uma etapa, **When** o usuário executa `spdf config`,
   **Then** ela aparece com seu padrão e descrição.
2. **Given** a chave nova com uma opção de linha de comando correspondente, **When** o usuário
   informa a opção e também tem um valor gravado, **Then** vale a linha de comando.

---

### Edge Cases

- **Pasta `%APPDATA%\spdf` não existe:** o `set` cria a pasta e o arquivo; as demais operações
  funcionam sem criá-los.
- **Sem permissão para gravar o arquivo** (ou disco cheio): o `set`/`reset` falha com mensagem
  clara, código 1, e o arquivo anterior fica intacto (gravação atômica: nunca deixa um arquivo
  pela metade).
- **Duas execuções gravando ao mesmo tempo:** a última gravação vence, mas o arquivo nunca fica
  corrompido.
- **Chave com nome errado no `set`/`get`/`reset`** (ex.: `ocr.engin`): recusado com código 2, com
  sugestão da chave mais parecida e a lista das chaves válidas.
- **`set` de um motor de terceiros:** aceito se o motor estiver instalado (descoberto pelo
  programa). Um nome que não corresponde a nenhum motor instalado é recusado com a lista dos
  motores disponíveis.
- **`set` de um motor instalado mas que não está pronto** (ex.: OCR do Windows sem o idioma
  português): a alteração é aceita com aviso, com a mesma explicação do `check-ocr`.
- **`set` com o mesmo valor do padrão:** equivale a voltar ao padrão; a chave é removida do
  arquivo e a listagem mostra "padrão". Assim, uma mudança futura
  no padrão do programa alcança quem nunca escolheu outro valor.
- **Arquivo vazio:** tratado como "nada alterado", sem aviso.
- **Arquivo editado à mão com comentários:** a leitura funciona; um `set`/`reset` posterior pode
  não preservar os comentários, e isso é documentado.
- **`--quiet`:** os avisos sobre a configuração continuam aparecendo (uma linha cada), porque
  afetam o resultado.
- **Variável `%APPDATA%` ausente** (ambiente atípico): usa a pasta de perfil padrão do Windows
  para dados de aplicativo do usuário; se nem isso existir, segue com os padrões e avisa, e `set`
  e `reset` saem com código 1.
- **Pasta de entrada:** nenhuma operação de configuração lê ou grava qualquer coisa na pasta de
  entrada; a configuração não guarda caminhos de entrada nem termos buscados.

## Requirements *(mandatory)*

### Functional Requirements

**Arquivo e prioridade**

- **FR-001**: O sistema DEVE guardar as preferências do usuário num único arquivo de
  configuração em formato TOML, em `%APPDATA%\spdf\config.toml`, fora de qualquer pasta de
  entrada.
- **FR-002**: Para toda chave configurável, o valor em vigor DEVE ser decidido nesta ordem: (1) a
  opção correspondente na linha de comando, se informada; (2) o valor gravado na configuração, se
  válido; (3) o padrão do programa.
- **FR-003**: Sem arquivo de configuração, o comportamento de todos os subcomandos DEVE ser
  idêntico ao da versão 0.3.0.
- **FR-004**: O arquivo DEVE guardar só as chaves alteradas pelo usuário. Gravar um valor igual ao
  padrão DEVE equivaler a voltar a chave ao padrão.
- **FR-005**: Toda gravação no arquivo DEVE ser atômica: em caso de falha, o arquivo anterior
  permanece íntegro.

**Subcomando `spdf config`**

- **FR-006**: `spdf config` (sem argumentos) DEVE listar todas as chaves conhecidas com valor em
  vigor, a indicação "padrão" ou "alterado", uma descrição curta e, no final, o caminho do arquivo
  (ou a informação de que ele ainda não existe) e os avisos de leitura, se houver.
- **FR-007**: `spdf config get <chave>` DEVE imprimir apenas o valor em vigor da chave.
- **FR-008**: `spdf config set <chave> <valor>` DEVE validar o valor antes de gravar; valor
  inválido DEVE ser recusado com código 2, uma mensagem com o formato e os valores aceitos, e sem
  alterar o arquivo. Ao gravar, DEVE confirmar o novo valor e o caminho do arquivo.
- **FR-009**: `spdf config reset <chave>` DEVE voltar a chave ao padrão; `spdf config reset
  --all` DEVE voltar todas ao padrão, apagando o arquivo de configuração e as cópias de segurança
  existentes (exceto no caso do FR-015).
- **FR-010**: Chave desconhecida em `get`/`set`/`reset` DEVE ser recusada com código 2, sugerindo
  a chave mais parecida e listando as válidas.
- **FR-011**: Códigos de saída do `spdf config`: `0` sucesso; `1` falha ao ler ou gravar o
  arquivo (permissão, disco cheio, arquivo ilegível no `set`/`reset <chave>`); `2` erro de uso
  (chave desconhecida, valor inválido, argumentos faltando).
- **FR-012**: O `spdf config` NÃO DEVE ter atalho de uma letra nesta etapa (os atalhos `f` e `i`
  continuam reservados pela 008).

**Arquivo com problema**

- **FR-013**: Se o arquivo não puder ser lido como TOML, todo subcomando que usa a configuração
  (`extract`, `check-ocr`, `config`) DEVE seguir com os
  padrões do programa e mostrar um aviso de uma linha com o caminho do arquivo; o código de saída
  DEVE ser o mesmo que seria sem o arquivo.
- **FR-014**: Uma chave desconhecida no arquivo DEVE ser ignorada com aviso citando o nome; uma
  chave conhecida com valor inválido DEVE usar o padrão, com aviso citando chave, valor e motivo.
  As demais chaves válidas DEVEM valer.
- **FR-015**: Com o arquivo ilegível, `set` e `reset <chave>` DEVEM ser recusados (código 1) sem
  alterar o arquivo; `reset --all` DEVE preservar o arquivo antigo como cópia de segurança, sem
  sobrescrever uma cópia já existente, e informar o caminho dela e que o próximo `reset --all` a
  apagará. As cópias existentes DEVEM aparecer na listagem do `spdf config` (Princípio II: todo
  arquivo auxiliar pode ser apagado por um comando do programa).
- **FR-016**: Os avisos de configuração DEVEM aparecer também com `--quiet` e DEVEM ir para o log
  quando `--log` for usado.

**Chaves iniciais**

- **FR-017**: Chave `ocr.engine` — motor de OCR usado quando `--ocr` é informado sem
  `--ocr-engine`. Padrão `windows`. Valores aceitos no `set`: o nome de qualquer motor instalado.
  Motor instalado mas não pronto: aceito com aviso. A chave NÃO liga o OCR e NÃO conta como opção
  `--ocr-*` usada sem `--ocr`.
- **FR-018**: O `spdf check-ocr` DEVE marcar como "(padrão)" o motor em vigor (configuração ou
  padrão do programa), e seu código de saída DEVE refletir se esse motor está pronto.
- **FR-019**: Se o motor vindo da configuração não estiver disponível numa busca com OCR (inclusive
  um nome bem formado gravado à mão que não corresponde a nenhum motor instalado), a
  execução DEVE ser recusada como na 002 (sem troca automática de motor), e a mensagem DEVE dizer
  que a escolha veio da configuração e como alterá-la.
- **FR-020**: Chave `ocr.cache_max` — teto do espaço do texto guardado do OCR. Padrão 1 GB.
  Aceita um número com unidade `MB` ou `GB` (ex.: `500MB`, `2GB`, `1.5GB`), de 100 MB a 100 GB.
  A listagem mostra o valor na mesma forma legível usada pelo `check-ocr`.
- **FR-021**: Ao final de uma busca com OCR, o texto guardado DEVE respeitar o teto em vigor,
  descartando as entradas usadas há mais tempo (regra da 002). O `check-ocr` DEVE mostrar o teto
  em vigor. Ao reduzir o teto abaixo do uso atual, o `set` DEVE avisar que o excesso será
  descartado na próxima busca com OCR.
- **FR-022**: Chaves `ocr.dpi`, `ocr.rotate` e `ocr.min_chars`, correspondentes a `--ocr-dpi`,
  `--ocr-rotate` e `--ocr-min-chars`, com os mesmos padrões (300, `auto`, 50) e as mesmas regras
  de validação dessas opções (DPI de 72 a 600; orientação `auto`, `cw`, `ccw`, `180` ou `none`;
  mínimo de caracteres inteiro ≥ 0). Elas só têm efeito quando o OCR está ligado numa execução e
  NÃO contam como opções `--ocr-*` usadas sem OCR ligado.
- **FR-022a**: Chave `ocr.enabled` (sim/não), padrão **não**. Com `sim`, toda busca aplica OCR
  como se `--ocr` tivesse sido informado. O programa continua com o OCR desligado por padrão
  (Princípio IV); ligar sempre é escolha explícita do usuário.
- **FR-022b**: Uma nova opção `--no-ocr` DEVE desligar o OCR numa execução, vencendo
  `ocr.enabled`. Informar `--ocr` e `--no-ocr` juntos DEVE ser erro de uso (código 2).
- **FR-022c**: A regra da 002 "opções `--ocr-*` e `--no-cache` exigem `--ocr`" passa a ser
  "exigem o OCR ligado nessa execução", seja por `--ocr`, seja por `ocr.enabled`. Com `--no-ocr`,
  essas opções continuam sendo erro de uso. Com o OCR desligado e sem `ocr.enabled`, a mensagem
  continua a da 0.3.0 (FR-003).
- **FR-022d**: Quando o OCR estiver ligado pela configuração (e não por `--ocr`), o resumo DEVE
  dizer isso numa linha, mesmo com `--quiet`, citando `--no-ocr` para desligá-lo naquela execução.
  Se o motor não estiver disponível, a mensagem de recusa DEVE dizer que o OCR veio da configuração
  e sugerir `--no-ocr` ou `spdf config reset ocr.enabled`.

**Extensibilidade e proteção**

- **FR-023**: Uma nova chave DEVE poder ser acrescentada declarando apenas nome, tipo, padrão,
  validação, descrição e (opcionalmente) a opção de linha de comando correspondente; listagem,
  `get`/`set`/`reset`, validação, avisos e prioridade DEVEM funcionar para ela sem outras mudanças.
- **FR-024**: As chaves DEVEM ser agrupadas por seção com nomes em inglês no formato
  `seção.nome` (ex.: `ocr.engine`), coerente com as opções do console em inglês.
- **FR-025**: Nenhuma operação de configuração PODE ler, criar ou alterar nada dentro de uma pasta
  de entrada (Princípio I). A configuração NÃO DEVE guardar termos buscados nem resultados.
- **FR-026**: A documentação de referência (`docs/CLI.md`) DEVE descrever o `spdf config`, as
  chaves, a ordem de prioridade e o local do arquivo; o `docs/ROADMAP.md` DEVE marcar a 009 como
  implementada.

### Key Entities

- **Chave de configuração**: nome (`seção.nome`), tipo, valor padrão, regra de validação,
  descrição curta e, opcionalmente, a opção de linha de comando que a substitui numa execução.
- **Arquivo de configuração**: o conjunto das chaves alteradas pelo usuário; pode não existir.
- **Valor em vigor**: para uma chave numa execução, o resultado da ordem de prioridade (linha de
  comando → arquivo → padrão), com a indicação de onde veio.
- **Aviso de configuração**: problema encontrado ao ler o arquivo (arquivo ilegível, chave
  desconhecida, valor inválido), mostrado ao usuário sem interromper o subcomando.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue trocar o motor padrão de OCR e confirmar a troca com no máximo
  2 comandos (`set` e `config` ou `check-ocr`).
- **SC-002**: Em 100% dos casos testados de arquivo inválido (conteúdo ilegível, chave
  desconhecida, valor inválido, arquivo vazio), as buscas terminam com o mesmo resultado e o mesmo
  código de saída que teriam sem o arquivo de configuração (ou com as chaves válidas aplicadas), e
  um aviso é mostrado quando há problema.
- **SC-003**: Em 100% das combinações testadas de linha de comando, configuração e padrão, o valor
  usado segue a ordem de prioridade.
- **SC-004**: Sem arquivo de configuração, toda a suíte de testes da versão 0.3.0 continua
  passando sem alteração de resultado.
- **SC-005**: Uma chave nova (fictícia, em teste) passa a ser listada, alterada, validada e
  respeitada sem nenhuma alteração fora da sua própria declaração.
- **SC-006**: Ler a configuração acrescenta menos de 50 ms ao início de qualquer subcomando.
- **SC-007**: Em 100% das execuções, nada é criado ou alterado na pasta de entrada (herdado da 001).
- **SC-008**: Uma falha simulada no meio da gravação nunca deixa o arquivo de configuração
  corrompido.
- **SC-009**: Com `ocr.enabled = true`, 100% das buscas informam no resumo que o OCR foi ligado
  pela configuração, e `--no-ocr` produz o mesmo resultado de uma busca sem OCR da versão 0.3.0.

## Assumptions

- A configuração é por usuário do Windows (perfil). Não há configuração por máquina nem por
  projeto/pasta nesta etapa.
- `%APPDATA%` (perfil "Roaming") pode ser sincronizado entre computadores numa rede corporativa;
  isso é aceitável porque o arquivo não contém dados pessoais nem conteúdo de documentos, só
  preferências. O texto guardado do OCR, que contém dados pessoais, continua em `%LOCALAPPDATA%`.
- O arquivo pode ser editado à mão por quem quiser; o caminho oficial é o `spdf config`.
  Comentários escritos à mão podem não ser preservados após um `set`/`reset`.
- Não há variáveis de ambiente como camada extra de prioridade nesta etapa.
- Os valores e mensagens de `spdf config` seguem o idioma das demais mensagens do programa
  (português); nomes de chaves e opções são em inglês.
- A etapa incrementa o MINOR da versão (0.4.0), conforme a constituição.

## Out of Scope

- Configuração por pasta/projeto, perfis nomeados ou importação/exportação de configuração.
- Interface gráfica para editar preferências.
- Chaves para `--workers`, pasta de saída padrão e `--ocr-force`: ficam para quando houver
  necessidade.
- Chaves da 003 (`--fuzzy-threshold`) e de outras etapas futuras: elas serão acrescentadas pelas
  próprias etapas usando o mecanismo desta.
- Instalação e atualização do programa (etapa 005).
