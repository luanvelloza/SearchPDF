# Feature Specification: Busca aproximada (`--fuzzy`)

**Feature Branch**: `feat/003-fuzzy-search`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Texto da etapa 003 do roadmap: Adicionar busca aproximada ao `spdf extract` com `--fuzzy` (desligado por padrão) e `--fuzzy-threshold N` (0–100, padrão 85). A tolerância vale apenas para palavras com letras; sequências numéricas (CPF, matrícula) exigem correspondência exata. Diferenças de espaçamento causadas por OCR ("Ma ria", "MariaJose") devem ser toleradas. Páginas encontradas só de forma aproximada vão para a subpasta `aproximados\` do resultado, com a mesma regra de nomes da pasta principal (`<nome original>-<termo>.pdf`); um mesmo PDF pode gerar um arquivo de exatas e outro de aproximadas. O relatório indica tipo (exato/aproximado), trecho encontrado e porcentagem de similaridade. O resumo destaca a quantidade de aproximados e recomenda revisão. Decisões já tomadas em conversa: (1) a 009 já entregou a configuração permanente; a 003 registra duas chaves novas: `fuzzy.enabled` (deixar a busca aproximada sempre ligada, desligada por padrão, como o `ocr.enabled`, com uma opção para desligar numa execução) e `fuzzy.threshold` (padrão 85), seguindo o guia "Como acrescentar uma chave de configuração" do CONTRIBUTING.md; (2) a pasta `aproximados\` fica dentro da pasta da execução (`spdf_<termo>_<data-hora>\aproximados\`) e só é criada se houver resultado aproximado; o relatório continua único. Propostas a confirmar na clarificação: página encontrada das duas formas conta como exata; com --per-page, aproximados também vão para aproximados\; com --dry-run a tabela marca as aproximadas com a porcentagem; nome da subpasta (aproximados ou outro)."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (003), [ADR 0007](../../docs/adr/0007-busca-aproximada-separada.md),
> `docs/CLI.md`, `specs/009-config/` (chaves de configuração), Constituição (Princípios I e III).

## Clarifications

### Session 2026-12-03 (decisões tomadas em conversa antes da spec)

- Q: A busca aproximada pode ficar sempre ligada pela configuração? → A: Sim. Chave
  `fuzzy.enabled` (desligada por padrão), como o `ocr.enabled` da 009, com uma opção para
  desligá-la numa execução. O limiar também é configurável (`fuzzy.threshold`, padrão 85).
- Q: Onde ficam os resultados aproximados? → A: Na subpasta `aproximados\`, **dentro** da pasta da
  execução (`spdf_<termo>_<data-hora>\aproximados\`), criada só se houver resultado aproximado.
  O `relatorio.csv` continua único, na pasta da execução.
- Q: Uma diferença só de espaço ("MariaJose", "Ma ria Jose") conta como exata ou aproximada? → A:
  Aproximada, com 100% de similaridade (vai para `aproximados\`). Tudo que não é o texto como
  buscado passa por revisão (ADR 0007); o 100% mostra que a única diferença foi o espaço.

### Session 2026-12-03 (`/speckit-clarify`)

- Q: Você confirma as quatro propostas (página exata e aproximada conta só como exata; com
  `--per-page` os aproximados vão para `aproximados\`; no `--dry-run` as aproximadas são marcadas
  com a porcentagem; a subpasta se chama `aproximados`)? → A: Sim, as quatro, como estão (FR-006,
  FR-011, FR-014, FR-009).
- Q: Basta o nome inteiro atingir o limiar, ou cada palavra também precisa ser parecida? → A: Os
  dois: o nome inteiro atinge o limiar **e** cada palavra com letras tem poucas letras
  diferentes, proporcionais ao tamanho (até 1 em palavras de até 5 letras, até 2 nas maiores).
  Barra sobrenomes diferentes ("Silva" / "Souza") e aceita erros típicos de OCR (FR-003a).
- `/speckit-analyze` (2026-12-03): termo só com números não mostra linha de "não se aplica"
  (evita um aviso a cada busca por CPF com `fuzzy.enabled`); a regra de dígitos entra já na
  primeira entrega (US1).
- Q: Os conectivos de nomes ("de", "da", "do", "das", "dos", "e") têm tratamento especial? → A: Na
  busca aproximada, são opcionais: podem faltar, sobrar ou estar trocados sem reprovar o trecho;
  as demais palavras seguem a tolerância por palavra. A busca exata não muda (FR-003b).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Encontrar o funcionário mesmo com o nome mal lido (Priority: P1)

O OCR às vezes lê "MARlA JOSE" (um "l" no lugar do "I"), "Mraia Jose" ou "Luis" no lugar de
"Luiz", e a página com o funcionário não é encontrada. O analista quer, ao pedir `--fuzzy`, que
essas páginas também apareçam, **separadas** das encontradas com certeza, para revisá-las antes
de usar.

**Why this priority**: é o valor central da etapa. Sem ele, páginas lidas com erro pelo OCR ficam
fora de toda busca, e o usuário pode concluir que o funcionário não aparece.

**Independent Test**: numa pasta com uma página contendo "MARIA JOSÉ DA SILVA" e outra com
"MARlA JOSE DA SlLVA", executar com e sem `--fuzzy` e verificar que só com `--fuzzy` a segunda
página aparece, e que ela vai para `aproximados\`.

**Acceptance Scenarios**:

1. **Given** um PDF cuja página 3 contém "MARlA JOSE DA SlLVA", **When** o usuário executa
   `spdf e -t "maria jose da silva" -i D:\RH --fuzzy`, **Then** a página 3 entra num PDF gerado em
   `spdf_<termo>_<data-hora>\aproximados\`, e o relatório a indica como `aproximado`, com o trecho
   lido e a porcentagem de similaridade.
2. **Given** a mesma pasta, **When** o usuário executa sem `--fuzzy`, **Then** o resultado é o da
   versão 0.4.0: a página 3 não é encontrada e nenhuma pasta `aproximados\` é criada.
3. **Given** um PDF com a página 1 contendo "MARIA JOSÉ" (exato) e a página 5 contendo
   "MARlA JOSE" (aproximado), **When** o usuário executa com `--fuzzy`, **Then** são gerados dois
   arquivos com o mesmo nome: `<nome>-<termo>.pdf` na pasta principal, só com a página 1, e
   `aproximados\<nome>-<termo>.pdf`, só com a página 5.
4. **Given** uma página que contém "MARIA JOSÉ" exatamente e também um trecho parecido, **When** o
   usuário executa com `--fuzzy`, **Then** a página conta só como **exata** e não se repete em
   `aproximados\`.
5. **Given** uma busca com resultados aproximados, **When** a execução termina, **Then** o resumo
   mostra a quantidade de páginas aproximadas, em quantos PDFs, e recomenda revisar
   `aproximados\` (ex.: `⚠ 2 páginas aproximadas em 1 PDF, revisar em aproximados\`).

---

### User Story 2 - Números nunca são aproximados (Priority: P1)

O analista busca por CPF ou matrícula. Um dígito diferente é outra pessoa, e uma página de outra
pessoa anexada por engano num processo trabalhista é um problema sério. Ele quer ter certeza de
que, mesmo com `--fuzzy`, números só são encontrados quando são iguais.

**Why this priority**: é a principal proteção contra falsos positivos perigosos (ADR 0007). Sem
ela, a busca aproximada não pode ser usada com segurança.

**Independent Test**: buscar `"123.456.789-09"` com `--fuzzy` numa pasta com uma página contendo
`123.456.789-09` e outra contendo `123.456.789-08`; só a primeira deve aparecer, como exata.

**Acceptance Scenarios**:

1. **Given** páginas com `123.456.789-09` e `123.456.789-08`, **When** o usuário busca
   `-t "123.456.789-09" --fuzzy`, **Then** só a página com `...-09` aparece, como exata.
2. **Given** um termo com letras e números (`"maria jose 4471"`), **When** a página contém
   "MARlA JOSE 4471", **Then** ela aparece como aproximada; **When** contém "MARIA JOSE 4472",
   **Then** ela **não** aparece, por mais parecidas que sejam as letras.
3. **Given** uma palavra que mistura letras e dígitos no termo (ex.: matrícula `"A1234"`),
   **When** a página contém `A1235`, **Then** ela não aparece: toda palavra com dígito exige
   correspondência exata.

---

### User Story 3 - Tolerar espaços quebrados pelo OCR (Priority: P2)

O OCR às vezes separa uma palavra ("Ma ria Jose") ou junta duas ("MariaJose"). O analista quer
que essas páginas também sejam encontradas com `--fuzzy`.

**Why this priority**: é um erro de OCR frequente, mas menos comum que a troca de letras.

**Independent Test**: páginas com "Ma ria Jose", "MariaJose" e "Maria  José" (espaço duplo);
com `--fuzzy`, as três aparecem.

**Acceptance Scenarios**:

1. **Given** uma página com "Ma ria Jose" e outra com "MariaJose", **When** o usuário busca
   `-t "maria jose" --fuzzy`, **Then** as duas páginas aparecem.
2. **Given** uma página com "Maria  José" (espaço duplo ou quebra de linha), **When** o usuário
   busca sem `--fuzzy`, **Then** ela aparece como exata, como já acontece desde a 001.
3. **Given** uma página em que a **única** diferença é o espaçamento ("MariaJose"), **When** o
   usuário busca com `--fuzzy`, **Then** ela é classificada como **aproximada**, com 100% de
   similaridade, e vai para `aproximados\`: a pasta principal só tem o texto como buscado.

---

### User Story 4 - Ajustar o rigor e deixar a busca aproximada sempre ligada (Priority: P2)

Com o tempo, o analista descobre o limiar que funciona no seu arquivo e quer gravá-lo. Como quase
toda busca dele envolve escaneados, também quer deixar o `--fuzzy` sempre ligado, podendo
desligar numa busca específica.

**Why this priority**: elimina opções repetidas no dia a dia; o padrão (desligado, 85) continua
servindo quem não precisa.

**Independent Test**: gravar `fuzzy.enabled = true` e `fuzzy.threshold = 90`; uma busca sem
opções usa a busca aproximada com 90; com a opção de desligar, nenhum aproximado aparece.

**Acceptance Scenarios**:

1. **Given** nada configurado, **When** o usuário executa com `--fuzzy --fuzzy-threshold 90`,
   **Then** só entram como aproximadas as páginas com similaridade ≥ 90%.
2. **Given** `fuzzy.enabled = true` gravado, **When** o usuário executa sem `--fuzzy`, **Then** a
   busca aproximada é aplicada e o resumo informa que ela foi ligada pela configuração, citando
   como desligá-la naquela execução (também com `--quiet`).
3. **Given** `fuzzy.enabled = true`, **When** o usuário executa com `--no-fuzzy`, **Then** nenhum
   resultado aproximado aparece e a configuração não muda.
4. **Given** `fuzzy.threshold = 90` gravado, **When** o usuário executa com `--fuzzy
   --fuzzy-threshold 80`, **Then** vale 80 nessa execução.
5. **Given** a busca aproximada desligada e sem `fuzzy.enabled`, **When** o usuário informa só
   `--fuzzy-threshold 90`, **Then** a execução é recusada com código 2 (a opção exige a busca
   aproximada ligada), como as opções `--ocr-*` da 009.
6. **Given** `spdf config set fuzzy.threshold 150`, **When** o comando roda, **Then** é recusado
   com código 2 e a mensagem mostra a faixa aceita.

---

### User Story 5 - Ver o que foi aproximado sem gerar nada (Priority: P3)

Antes de gerar os PDFs, o analista quer usar `--dry-run` para ver onde o termo apareceria,
sabendo quais páginas são aproximadas.

**Why this priority**: conveniência; o resultado completo já traz a mesma informação.

**Independent Test**: `--dry-run --fuzzy` lista as páginas e marca as aproximadas com a
porcentagem; nada é gravado.

**Acceptance Scenarios**:

1. **Given** resultados exatos e aproximados, **When** o usuário executa com `--dry-run --fuzzy`,
   **Then** a tabela mostra as páginas exatas como hoje e as aproximadas marcadas, por exemplo
   `p. 5 (aprox. 89%)`, e nenhum arquivo ou pasta é criado.

---

### Edge Cases

- **Termo só com números** (CPF, matrícula) com `--fuzzy`: o resultado é idêntico ao sem
  `--fuzzy` (só exatos); nenhuma pasta `aproximados\` é criada e **nenhuma linha** é mostrada
  no resumo, porque números são sempre exatos (regra já documentada). Assim, quem deixa
  `fuzzy.enabled` ligado não vê um aviso a cada busca por CPF.
- **Termo de uma letra ou muito curto** (ex.: `"jo"`): palavras curtas toleram pouca diferença; um
  termo com menos de 3 letras no total não recebe tolerância (só exatos), para não trazer quase
  toda página como aproximada. O resumo avisa que a busca aproximada não se aplicou ao termo.
- **Conectivo ausente ou trocado** ("Maria José Silva", "Maria José de Silva" buscando
  "maria jose da silva"): com `--fuzzy`, aparece como aproximado; sem `--fuzzy`, não aparece.
- **Sobrenome diferente** ("Maria José da Silva" / "Maria José da Souza"): não aparece, mesmo que
  o nome inteiro fique perto do limiar, porque "Silva" / "Souza" excede a tolerância por palavra.
- **Nomes parecidos de pessoas diferentes** ("José" / "Josué", "Mario" / "Maria"): podem aparecer
  como aproximados acima do limiar. É o risco aceito pelo ADR 0007, mitigado pela separação em
  `aproximados\` e pela recomendação de revisão.
- **`--fuzzy` com `--exact` ou `--regex`**: recusado com código 2 (não combinam). Com a busca
  aproximada ligada **só pela configuração** e `--exact` ou `--regex` digitados, a opção digitada
  vence: a busca aproximada fica desligada nessa execução, e o resumo informa isso numa linha.
- **Mesma página encontrada em mais de um trecho aproximado**: entra uma vez, com o trecho de
  maior similaridade no relatório.
- **Nome repetido dentro de `aproximados\`** (dois `ponto.pdf` de meses diferentes): a mesma regra
  ` (2)`, ` (3)` da pasta principal, com numeração própria da subpasta.
- **`--per-page`**: os PDFs de uma página das aproximadas vão para `aproximados\`, com o mesmo
  padrão de nome (`<nome>-<termo>-p047.pdf`).
- **Páginas lidas por OCR**: a busca aproximada vale para o texto da camada e para o texto do OCR;
  a coluna `via_ocr` continua indicando de onde veio o texto.
- **Nenhum resultado exato, só aproximados**: a pasta principal fica só com o `relatorio.csv` e a
  subpasta `aproximados\`; o código de saída é o de "encontrou" (0), e o resumo deixa claro que
  só houve aproximados.
- **Interrupção (Ctrl+C)**: os aproximados já processados são exportados como os exatos, com as
  mesmas regras de "execução interrompida" da 001.
- **Pasta de entrada**: nada muda — nenhuma gravação na entrada; a subpasta fica dentro da pasta
  da execução, que já é validada fora da entrada.

## Requirements *(mandatory)*

### Functional Requirements

**Busca aproximada**

- **FR-001**: O sistema DEVE oferecer a opção `--fuzzy` no `spdf extract` (e no atalho `spdf e`),
  desligada por padrão. Sem ela e sem `fuzzy.enabled`, o resultado DEVE ser idêntico ao da versão
  0.4.0.
- **FR-002**: Com a busca aproximada ligada, uma página DEVE ser encontrada como **aproximada**
  quando um trecho dela tiver similaridade com o termo igual ou maior que o limiar em vigor
  (`--fuzzy-threshold`, padrão 85, faixa 0–100), e ela não for encontrada como exata.
- **FR-003**: A comparação aproximada DEVE partir da mesma normalização da busca tolerante da 001
  (sem diferença de maiúsculas, acentos e espaços repetidos) e tolerar troca, falta, sobra e
  inversão de letras.
- **FR-003a**: Além do limiar sobre o nome inteiro, cada palavra com letras do termo DEVE
  corresponder a uma palavra do trecho com no máximo 1 letra diferente (troca, falta ou sobra), se
  tiver até 5 letras, ou no máximo 2, se tiver mais; uma inversão de duas letras vizinhas conta
  como 1 diferença. Um trecho em que alguma palavra exceda essa tolerância NÃO é aceito (ex.:
  "Silva" / "Souza"). Para isso, as palavras são comparadas depois de alinhar os espaços quebrados
  pelo OCR (FR-005).
- **FR-003b**: Na busca aproximada, os conectivos "de", "da", "do", "das", "dos" e "e" DEVEM ser
  opcionais, no termo e no trecho: podem faltar, sobrar ou estar trocados entre si ("Maria José
  Silva", "Maria José de Silva" para o termo "maria jose da silva") sem reprovar o trecho, e não
  contam na tolerância por palavra (FR-003a). Um trecho que só difere do termo nos conectivos é
  classificado como aproximado. Na busca exata (sem `--fuzzy`), os conectivos continuam
  obrigatórios, como desde a 001. Um termo formado só por conectivos não recebe tolerância.
- **FR-004**: Toda palavra do termo que contenha pelo menos um dígito DEVE ter correspondência
  exata (após a normalização) no trecho; caso contrário, o trecho não é aceito, qualquer que seja
  a similaridade das demais palavras.
- **FR-005**: A comparação aproximada DEVE tolerar espaços inseridos ou removidos pelo OCR dentro
  e entre as palavras com letras ("Ma ria", "MariaJose"). Um trecho que difere do termo só no
  espaçamento DEVE ser classificado como aproximado, com 100% de similaridade.
- **FR-006**: Uma página encontrada como exata DEVE contar só como exata, mesmo que também tenha
  trechos aproximados.
- **FR-007**: Termos com menos de 3 letras no total NÃO DEVEM receber tolerância. Se o termo tiver
  alguma letra (ex.: `"jo"`), o resumo DEVE informar que a busca aproximada não se aplicou; se for
  só números e pontuação (CPF, matrícula), nenhuma linha é mostrada.
- **FR-008**: A busca aproximada DEVE valer tanto para o texto da camada quanto para o texto do OCR
  (002).

**Saída**

- **FR-009**: As páginas encontradas só de forma aproximada DEVEM ir para PDFs gerados na subpasta
  `aproximados\` da pasta da execução, com a mesma regra de nomes e de numeração de repetidos da
  pasta principal; a numeração de repetidos é independente em cada pasta.
- **FR-010**: A subpasta `aproximados\` DEVE ser criada só se houver pelo menos um resultado
  aproximado, e nunca fora da pasta da execução (Princípio I).
- **FR-011**: Com `--per-page`, os PDFs de uma página das aproximadas DEVEM ir para
  `aproximados\`, com o mesmo padrão de nome do `--per-page`.
- **FR-012**: O `relatorio.csv` DEVE continuar único, na pasta da execução, com duas colunas novas
  **acrescentadas no fim** (as 6 colunas anteriores mantêm posição e significado): `tipo`
  (`exato` ou `aproximado`) e `similaridade` (porcentagem inteira, `100%` para as exatas). As
  colunas existem sempre, com ou sem `--fuzzy`; nas linhas de não verificado, ficam vazias. O
  `arquivo_gerado` das aproximadas inclui o prefixo `aproximados\`.
- **FR-013**: Quando houver aproximados, o resumo DEVE mostrar a quantidade de páginas e de PDFs
  aproximados e recomendar a revisão de `aproximados\`, também com `--quiet`. A linha de
  encontrados exatos DEVE deixar claro que conta só exatos quando a busca aproximada estiver
  ligada.
- **FR-014**: Com `--dry-run`, a tabela DEVE marcar as páginas aproximadas com a porcentagem
  (ex.: `p. 5 (aprox. 89%)`), sem gravar nada.
- **FR-015**: Os códigos de saída NÃO mudam: encontrar só aproximados conta como "encontrou" (0).

**Opções e configuração**

- **FR-016**: O sistema DEVE oferecer `--fuzzy-threshold N` (inteiro de 0 a 100) e `--no-fuzzy`
  (desliga a busca aproximada numa execução, mesmo com `fuzzy.enabled`). `--fuzzy` com
  `--no-fuzzy` DEVE ser erro de uso (código 2). `--fuzzy-threshold` exige a busca aproximada
  ligada (por `--fuzzy` ou por `fuzzy.enabled`) e, sem ela ou com `--no-fuzzy`, DEVE ser erro de
  uso (código 2), com mensagens no mesmo estilo das opções `--ocr-*`.
- **FR-017**: `--fuzzy` com `--exact` ou com `--regex` DEVE ser erro de uso (código 2). Com a busca
  aproximada ligada só pela configuração, `--exact` ou `--regex` digitados DEVEM desligá-la naquela
  execução, com uma linha informativa no resumo.
- **FR-018**: A configuração permanente (009) DEVE ganhar as chaves `fuzzy.enabled` (sim/não,
  padrão não) e `fuzzy.threshold` (0 a 100, padrão 85), com prioridade linha de comando →
  configuração → padrão. Valores gravados NÃO contam como opções informadas sem a busca aproximada
  ligada.
- **FR-019**: Quando a busca aproximada for ligada pela configuração (e não por `--fuzzy`), o resumo
  DEVE dizer isso numa linha, mesmo com `--quiet`, citando `--no-fuzzy`.

**Documentação**

- **FR-020**: `docs/CLI.md` (opções, regras, exemplo de resultado e relatório, chaves do
  `spdf config`), `README.md` e `docs/ROADMAP.md` DEVEM ser atualizados; o exemplo de relatório
  do `CLI.md` passa a mostrar as colunas na ordem real (novas no fim).

### Key Entities

- **Resultado de página (Match)**: página encontrada, trecho, se veio do OCR, e agora o **tipo**
  (exato/aproximado) e a **similaridade** (0–100).
- **Limiar**: similaridade mínima para aceitar um trecho aproximado; vem da linha de comando, da
  configuração ou do padrão.
- **Pasta de aproximados**: subpasta da execução com os PDFs das páginas só aproximadas.
- **Chaves de configuração** `fuzzy.enabled` e `fuzzy.threshold`: declaradas no mecanismo da 009.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Num conjunto de teste com nomes lidos com erro típico de OCR (troca de uma ou duas
  letras, letras invertidas, espaço inserido ou removido), pelo menos 90% das páginas em que o
  nome aparece são encontradas com `--fuzzy` e o limiar padrão.
- **SC-002**: Em 100% dos casos testados, um número (CPF, matrícula) com qualquer dígito diferente
  **não** é encontrado, com ou sem `--fuzzy`.
- **SC-003**: Em 100% das execuções com `--fuzzy`, nenhuma página aproximada aparece na pasta
  principal, e toda página aproximada aparece no relatório com tipo, trecho e similaridade.
- **SC-004**: Sem `--fuzzy` (e sem `fuzzy.enabled`), a busca não fica mais que 5% mais lenta que a
  versão 0.4.0, e o resultado é idêntico.
- **SC-005**: Com `--fuzzy`, uma busca sobre cerca de 1 milhão de páginas com texto termina em até
  30 minutos num computador comum de escritório (a mesma meta da 001).
- **SC-006**: No teste de aprovação com páginas reais do escritório (como o da 002, só métricas
  saem da máquina), a busca aproximada recupera pelo menos 80% das páginas que a busca exata perdeu
  por erro de OCR, e todo falso positivo aparece só em `aproximados\`.
- **SC-007**: Em 100% das execuções, nada é criado ou alterado na pasta de entrada (herdado da 001).

## Assumptions

- A similaridade é uma porcentagem de 0 a 100 calculada sobre o termo normalizado e o trecho
  candidato; o método exato fica para o plano, que deve justificar a escolha com medições.
- O limiar vale para o termo inteiro (a parte com letras); a tolerância por palavra (FR-003a) é um
  limite adicional, fixo, que não depende do limiar.
- "Palavra com dígito" é qualquer sequência sem espaço que contenha pelo menos um dígito; a
  pontuação dentro dela (pontos e traço do CPF) faz parte da comparação exata após a normalização.
- A faixa 0–100 do roadmap é mantida; limiares baixos trazem muitos falsos positivos, o que fica
  documentado e visível (separação em `aproximados\` e aviso de revisão).
- Os códigos de saída e o padrão de nomes da 001 não mudam.
- O `spdf find` (007) reaproveitará a busca aproximada; isso fica para a própria 007.
- A etapa incrementa o MINOR da versão (0.5.0), conforme a constituição.

## Out of Scope

- Busca aproximada em números (rejeitada pelo ADR 0007).
- Fonética ("Luiz" / "Luís" por som) e sinônimos/apelidos ("Zé" / "José").
- Busca aproximada com `--regex` ou `--exact`.
- `--merge` (melhoria futura sem número no roadmap) e o guia de exemplos.
