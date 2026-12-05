# Feature Specification: Modo pesquisa (`spdf find`)

**Feature Branch**: `feat/007-find`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description: "Etapa 007 do roadmap, com as decisões da conversa de 2026-12-04: Adicionar o subcomando `spdf find` (atalho `f`, já reservado), inspirado na pesquisa avançada do Adobe Acrobat (Ctrl+Shift+F): percorre os PDFs de uma pasta e LISTA onde o termo aparece, sem gerar PDFs e sem exigir pasta de saída. Aceita as mesmas opções de origem (-i, --include, --exclude, -n, --skip-cloud), busca (--exact, --regex), OCR e busca aproximada do `extract`, e respeita a mesma configuração permanente (009): o padrão é sem OCR e sem fuzzy; se `ocr.enabled` ou `fuzzy.enabled` estiverem ligados, o find segue; `--no-ocr` e `--no-fuzzy` desligam numa busca. Resultado no console: uma tabela bonita (biblioteca Rich, já instalada), com UMA LINHA POR PÁGINA encontrada: arquivo (caminho completo do PDF) e página; com a busca aproximada ligada, também tipo e similaridade, com as aproximadas destacadas; marca de página lida por OCR. Mostra todas as linhas; quando o resultado for grande (algumas centenas de linhas), sugere usar --csv. CSV opcional com `--csv ARQUIVO` (destino obrigatório, nunca dentro da pasta de entrada, nunca sobrescreve: cria "lista (2).csv" e avisa o nome usado), com colunas estáveis pensadas para a etapa 010 (`spdf extract --from-csv`, que vai consumir esse CSV): termo, arquivo, pagina e, quando fizer sentido, tipo, similaridade, via_ocr. Uma opção de modo "só arquivos" lista apenas os PDFs (uma linha por PDF), parando no primeiro resultado de cada PDF, para ser mais rápido. Mesmos códigos de saída do extract. Não conta ocorrências por página (decidido retirar). O `extract --dry-run` continua existindo. A etapa 010 (extract --from-csv) está fora do escopo, mas o formato do CSV deve servir a ela."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (007 e 010), `docs/CLI.md`, ARQUITETURA §6, ADRs 0006 e 0010,
> `specs/003-fuzzy-search/` e `specs/009-config/`.

## Clarifications

### Session 2026-12-04 (decisões tomadas em conversa antes da spec)

- Q: Qual é o objetivo do `find`? → A: Ser a "pesquisa avançada do Acrobat" (Ctrl+Shift+F) no
  terminal: listar onde o termo aparece, uma linha por página, sem gerar PDFs.
- Q: Conta ocorrências por página? → A: Não (retirado do roadmap).
- Q: CSV? → A: Opcional, com `--csv ARQUIVO` e destino obrigatório; nunca sobrescreve (cria
  `lista (2).csv` e avisa). O formato serve à etapa 010 (`spdf extract --from-csv`), que fica
  **fora** desta etapa e é a próxima depois dela.
- Q: Modo "só arquivos"? → A: Mantido, como opção.
- Q: Resultado muito grande? → A: Mostra tudo no console e sugere `--csv`.
- Q: Configuração? → A: A mesma do `extract` (009): padrão sem OCR e sem busca aproximada;
  `ocr.enabled` e `fuzzy.enabled` valem também aqui; `--no-ocr` e `--no-fuzzy` desligam numa busca.
- Q: E o `extract --dry-run`? → A: Continua existindo.
- Q: No modo "só arquivos" (`--files-only`), o que o CSV traz na coluna `pagina`? → A: Vazia
  (uma linha por PDF). O CSV fica explicitamente como lista de arquivos e não induz a etapa 010
  a extrair só a primeira página; no console, a tabela continua mostrando a primeira página
  encontrada, como informação.

### Session 2026-12-04 (`/speckit-clarify`)

- Q: Os resultados aparecem à medida que são encontrados ou só no final? → A: Os dois: durante a
  busca, uma contagem ao vivo ("37 páginas em 12 PDFs até agora"); ao terminar, a tabela única
  ordenada. Se a busca for interrompida (Ctrl+C), a tabela e o CSV trazem tudo o que já foi
  encontrado, para aproveitar o trabalho feito (FR-006a).
- Q: No modo "só arquivos" com a busca aproximada ligada, a leitura de um PDF para na primeira
  página encontrada de qualquer tipo ou só na primeira exata? → A: Na primeira página encontrada,
  exata ou aproximada (o modo continua rápido); o PDF aparece com o tipo dessa página. Para saber
  onde estão todas as páginas, existe o modo completo (FR-019).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver onde o funcionário aparece, sem gerar nada (Priority: P1)

Antes de extrair páginas, o analista quer saber **onde** o funcionário aparece: em quais PDFs e
em quais páginas. Hoje ele abre o Acrobat, usa a pesquisa avançada numa pasta e espera. Com o
`spdf find`, digita o nome e recebe, no terminal, uma tabela com o caminho de cada PDF e a página
de cada ocorrência, sem criar nenhum arquivo.

**Why this priority**: é o valor central da etapa; sozinha já substitui a pesquisa do Acrobat.

**Independent Test**: numa pasta com o nome em páginas de vários PDFs, `spdf find -t "maria jose"
-i D:\RH` lista uma linha por página encontrada, com o caminho completo e a página, e nada é
gravado no disco.

**Acceptance Scenarios**:

1. **Given** o nome nas páginas 1 e 4 de `folha.pdf` e na página 3 de outro `folha.pdf`,
   **When** o usuário executa `spdf find -t "maria jose" -i D:\RH`, **Then** o console mostra uma
   tabela com 3 linhas (uma por página), cada uma com o caminho completo do PDF e o número da
   página, em ordem de caminho e de página, e um resumo com o total de páginas e de PDFs.
2. **Given** a mesma pasta, **When** a execução termina, **Then** nenhum arquivo ou pasta foi
   criado (nem pasta de resultado, nem relatório), e nenhuma pasta de saída foi pedida.
3. **Given** nenhum PDF com o termo, **When** o usuário executa o `find`, **Then** aparece
   "Nenhuma página encontrada" e o código de saída é 1.
4. **Given** um PDF com senha na pasta, **When** o usuário executa o `find`, **Then** o resumo
   lista o arquivo como não verificado, com o motivo, e o código de saída é 3 (como no `extract`).
5. **Given** o atalho, **When** o usuário executa `spdf f -t "maria jose" -i D:\RH`, **Then** o
   resultado é idêntico ao de `spdf find`.

---

### User Story 2 - Guardar a lista num CSV (Priority: P1)

O analista quer guardar a lista para abrir no Excel, mandar para alguém ou, na etapa seguinte,
usá-la para extrair só as páginas listadas (010). Ele informa onde gravar o arquivo.

**Why this priority**: é o elo com a etapa 010 e o que torna o resultado reaproveitável.

**Independent Test**: `spdf find ... --csv C:\Processos\lista.csv` grava um CSV com uma linha por
página (termo, arquivo, página e colunas complementares) que abre corretamente no Excel em
português; rodar de novo cria `lista (2).csv`.

**Acceptance Scenarios**:

1. **Given** 3 páginas encontradas, **When** o usuário executa com `--csv C:\Processos\lista.csv`,
   **Then** o arquivo é criado com um cabeçalho e uma linha por página, com as colunas `termo`,
   `arquivo` (caminho completo), `pagina`, `tipo`, `similaridade`, `via_ocr` e `situacao`, e o
   resumo informa o caminho gravado.
2. **Given** `lista.csv` já existe, **When** o usuário executa o mesmo comando, **Then** é criado
   `lista (2).csv` (depois `lista (3).csv`...), o arquivo existente não é alterado, e o resumo
   informa o nome realmente usado.
3. **Given** `--csv` apontando para dentro da pasta de entrada, **When** o usuário executa,
   **Then** a execução é recusada antes de começar, com código 2 e a explicação (Princípio I).
4. **Given** `--csv` sem caminho, **When** o usuário executa, **Then** é erro de uso (código 2).
5. **Given** um PDF não verificado (ex.: com senha), **When** o CSV é gravado, **Then** ele tem
   uma linha para esse arquivo com a página vazia e `situacao` = "não verificado: <motivo>",
   como no `relatorio.csv` do `extract`.
6. **Given** nenhuma página encontrada e nenhuma falha, **When** o usuário executa com `--csv`,
   **Then** o CSV é gravado só com o cabeçalho, e o código de saída é 1.
7. **Given** `--csv D:\Listas` (pasta existente, ou caminho digitado com `\` no fim), **When** o
   usuário executa com o termo "maria jose", **Then** a lista é gravada em
   `D:\Listas\lista-maria-jose.csv` (depois `lista-maria-jose (2).csv`...). *(Acrescentado
   depois do teste local de 2026-12-05: passar uma pasta derrubava o programa depois da busca.)*
8. **Given** a lista não pode ser gravada depois da busca (sem permissão, disco cheio),
   **When** a execução termina, **Then** a tabela é mostrada mesmo assim, o resumo diz por que a
   lista não foi gravada e o código de saída é 3 (Princípio III).

---

### User Story 3 - Busca aproximada e OCR no `find` (Priority: P2)

O analista quer que o `find` encontre também páginas escaneadas e nomes mal lidos, do mesmo
jeito que o `extract`, e que a configuração permanente (009) valha aqui também.

**Why this priority**: sem isso, o `find` mostraria menos que o `extract` faria; mas a busca
exata já entrega valor sozinha.

**Independent Test**: com `--ocr --fuzzy`, as páginas escaneadas e as aproximadas aparecem na
tabela, identificadas; com `fuzzy.enabled` gravado, aparecem sem `--fuzzy`; com `--no-fuzzy`, não.

**Acceptance Scenarios**:

1. **Given** uma página com "MARlA JOSE DA SlLVA", **When** o usuário executa
   `spdf find -t "maria jose da silva" -i D:\RH --fuzzy`, **Then** a tabela ganha as colunas
   **Tipo** e **Similaridade**, e essa página aparece como `aproximado` com a porcentagem,
   destacada visualmente das exatas.
2. **Given** a busca aproximada desligada, **When** o usuário executa o `find`, **Then** a tabela
   mostra só **Arquivo** e **Página** (sem as colunas de tipo e similaridade).
3. **Given** uma página escaneada encontrada pelo OCR, **When** o usuário executa com `--ocr`,
   **Then** a linha tem uma marca de "via OCR", e o resumo mostra quantas páginas passaram pelo
   OCR, como no `extract`.
4. **Given** `fuzzy.enabled = true` e `ocr.enabled = true` gravados, **When** o usuário executa
   `spdf find` sem opções, **Then** OCR e busca aproximada são aplicados, e o resumo diz que
   vieram da configuração; **When** executa com `--no-ocr --no-fuzzy`, **Then** nenhum dos dois.
5. **Given** as mesmas regras do `extract`, **When** o usuário combina opções inválidas
   (`--fuzzy --exact`, `--ocr --no-ocr`, `--ocr-dpi` sem OCR...), **Then** as mesmas mensagens
   de erro e o código 2.

---

### User Story 4 - Saber só quais arquivos têm o termo, mais rápido (Priority: P2)

Às vezes o analista só quer saber **quais PDFs** têm o funcionário, sem as páginas. Ele quer uma
opção que pare de ler cada PDF na primeira página encontrada, para ir mais rápido.

**Why this priority**: acelera bastante a consulta em pastas grandes, mas é uma variação do P1.

**Independent Test**: com a opção de "só arquivos", a tabela tem uma linha por PDF, e a execução
lê menos páginas que a busca completa no mesmo conjunto.

**Acceptance Scenarios**:

1. **Given** o nome nas páginas 1 e 4 de `folha.pdf`, **When** o usuário executa com
   `--files-only`, **Then** a tabela tem uma linha para `folha.pdf`, com a página da **primeira**
   ocorrência, e o resumo conta PDFs (não páginas).
2. **Given** um PDF de 500 páginas com o nome na página 2, **When** o usuário executa com
   `--files-only`, **Then** as páginas 3 a 500 não são lidas (nem passam pelo OCR).
3. **Given** `--files-only --csv lista.csv`, **When** o CSV é gravado, **Then** ele tem uma
   linha por PDF, com a coluna `pagina` **vazia**, `situacao=ok` e as demais colunas preenchidas;
   assim fica explícito que é uma lista de arquivos, e não de páginas.

---

### Edge Cases

- **Muitos resultados** (centenas ou milhares de linhas): a tabela mostra todas; acima de 200
  linhas, o resumo sugere usar `--csv` para trabalhar com a lista.
- **Caminhos longos**: a tabela não corta o caminho de forma a torná-lo ambíguo; caminhos muito
  longos quebram linha dentro da célula. O CSV sempre tem o caminho completo.
- **Terminal que não suporta cores ou links**: a tabela continua legível (as aproximadas também
  são identificadas pela coluna Tipo, não só pela cor).
- **Saída redirecionada para arquivo** (`spdf find ... > lista.txt`): o texto continua legível,
  sem caracteres de controle de cor.
- **Arquivos só na nuvem do OneDrive**: mesmo comportamento do `extract` (baixados por padrão,
  com aviso; `--skip-cloud` pula e lista como não verificados).
- **Interrupção (Ctrl+C)**: mostra a tabela com tudo o que já foi encontrado, lista os arquivos
  não processados como "execução interrompida" e grava o CSV com o que houver, se pedido; código 3.
  Assim o usuário aproveita o resultado parcial de uma busca longa (FR-006a).
- **Mesmo PDF exato e aproximado**: páginas diferentes do mesmo PDF podem aparecer uma como
  exata e outra como aproximada; uma página que é exata nunca aparece como aproximada (003). Com
  `--files-only`, vale o tipo da primeira página encontrada (FR-019).
- **CSV com caracteres especiais** (ponto e vírgula, aspas no trecho ou no caminho): campos
  escapados corretamente; o CSV abre no Excel sem colunas deslocadas.
- **Pasta do CSV não existe**: é criada, como a pasta de saída do `extract`.
- **`--csv` e `--log` iguais ou dentro da entrada**: recusados antes de começar.
- **`--csv` com um arquivo no lugar de uma pasta do caminho**, ou **`--log` apontando para uma
  pasta**: recusados antes de começar (código 2), para não perder a busca.
- **Falha ao gravar a lista depois da busca**: a tabela continua aparecendo; o resumo diz o
  motivo e o código é 3.
- **Pasta de entrada**: nada é criado ou alterado nela (Princípio I); o `find` só lê.

## Requirements *(mandatory)*

### Functional Requirements

**Comando e opções**

- **FR-001**: O sistema DEVE oferecer o subcomando `spdf find` e o atalho `spdf f` (reservado
  pela 008), com resultado idêntico.
- **FR-002**: O `find` DEVE aceitar as mesmas opções de origem (`-t`, `-i`, `--include`,
  `--exclude`, `-n`, `--skip-cloud`), de busca (`--exact`, `--regex`), de OCR (`--ocr`,
  `--no-ocr`, `--ocr-*`, `--no-cache`), de busca aproximada (`--fuzzy`, `--no-fuzzy`,
  `--fuzzy-threshold`) e de execução (`-w`, `-q`, `-v`, `--log`) do `extract`, com as mesmas
  regras de validação e mensagens.
- **FR-003**: O `find` NÃO DEVE ter as opções de saída de PDF do `extract` (`-o`, `--per-page`,
  `--no-report`, `--dry-run`) e NÃO DEVE criar pasta de resultado nem PDFs.
- **FR-004**: O `find` DEVE respeitar a configuração permanente (009) da mesma forma que o
  `extract`: padrão sem OCR e sem busca aproximada; `ocr.enabled`, `fuzzy.enabled` e as demais
  chaves valem aqui; a opção digitada vence a configuração; os avisos de configuração e as linhas
  "ligado pela configuração" aparecem igual.
- **FR-005**: Os códigos de saída DEVEM ser os mesmos do `extract`: 0 (encontrou), 1 (não
  encontrou), 2 (erro de uso), 3 (algum arquivo ou página não verificado, ou execução
  interrompida).

**Resultado no console**

- **FR-006**: O resultado DEVE ser uma tabela com **uma linha por página encontrada**, com as
  colunas **Arquivo** (caminho completo do PDF) e **Página**, ordenada por caminho e página. O
  termo buscado aparece no título da tabela.
- **FR-006a**: Durante a busca, o progresso DEVE mostrar uma contagem ao vivo do que já foi
  encontrado (páginas e PDFs). Ao terminar, a tabela é mostrada de uma vez, ordenada. Se a busca
  for interrompida (Ctrl+C), a tabela DEVE mostrar todas as páginas encontradas até ali, o CSV
  (se pedido) DEVE ser gravado com elas, e os arquivos ainda não processados aparecem como
  "execução interrompida" no resumo e no CSV (código 3).
- **FR-007**: Com a busca aproximada ligada, a tabela DEVE ter também as colunas **Tipo**
  (`exato`/`aproximado`) e **Similaridade** (porcentagem), e as linhas aproximadas DEVEM ser
  destacadas visualmente; sem ela, essas colunas não aparecem.
- **FR-008**: Páginas encontradas pelo texto do OCR DEVEM ter uma marca de "via OCR" na linha.
- **FR-009**: Depois da tabela, um resumo DEVE mostrar PDFs verificados, páginas e PDFs
  encontrados (separando exatas e aproximadas quando a busca aproximada estiver ligada), as
  linhas de OCR e de configuração do `extract` e os arquivos não verificados com o motivo.
- **FR-010**: A tabela DEVE mostrar todas as linhas; acima de 200 linhas, o resumo DEVE sugerir
  `--csv`.
- **FR-011**: Com `--quiet`, a barra de progresso e as linhas por arquivo somem, mas a tabela e o
  resumo continuam (são o resultado do comando).
- **FR-012**: Com a saída redirecionada ou num terminal sem cor, a tabela DEVE continuar legível
  e sem caracteres de controle.

**CSV**

- **FR-013**: Com `--csv ARQUIVO`, o sistema DEVE gravar a lista no arquivo informado (destino
  obrigatório; se for uma pasta, a lista ganha o nome `lista-<termo>.csv` dentro dela, com a
  mesma regra de termo dos nomes de PDF), em UTF-8 com BOM e separador `;` (como o `relatorio.csv`), com o cabeçalho
  `termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao` e uma linha por página encontrada.
  As colunas existem **sempre**, para o formato não variar conforme as opções: sem busca
  aproximada, `tipo=exato` e `similaridade=100%`.
- **FR-014**: O CSV DEVE trazer também uma linha por arquivo (ou página de OCR) não verificado,
  com `pagina` vazia quando for o arquivo inteiro e `situacao` = "não verificado: <motivo>"; as
  linhas encontradas têm `situacao` = `ok`.
- **FR-015**: O CSV NÃO PODE ficar dentro da pasta de entrada; isso DEVE ser recusado antes de
  começar (código 2). A pasta do CSV é criada se não existir.
- **FR-016**: O CSV NUNCA DEVE sobrescrever um arquivo existente: com o nome ocupado, usar
  `<nome> (2).csv`, `<nome> (3).csv`..., e o resumo DEVE informar o caminho realmente gravado.
- **FR-017**: O formato do CSV (nomes e ordem das colunas, codificação, separador) é um
  **contrato estável** para a etapa 010 (`spdf extract --from-csv`); colunas futuras só podem ser
  acrescentadas no fim.

**Modo "só arquivos"**

- **FR-018**: Com `--files-only`, o sistema DEVE listar uma linha por PDF que contém o termo, com
  a página da primeira ocorrência, e DEVE parar de ler cada PDF na primeira página encontrada
  (sem ler nem passar pelo OCR as páginas seguintes). O resumo conta PDFs.
- **FR-019**: Com a busca aproximada ligada e `--files-only`, a leitura de um PDF DEVE parar na
  primeira página encontrada, **exata ou aproximada** (dentro da página, vale a regra da 003: a
  exata vence a aproximada). A linha traz o tipo e a similaridade dessa página; um PDF com uma
  aproximada antes de uma exata aparece como aproximado.
- **FR-020**: Com `--files-only --csv`, o CSV DEVE ter uma linha por PDF com a coluna `pagina`
  **vazia** (as demais colunas preenchidas, `situacao=ok`), para não ser confundido com uma lista
  de páginas pela etapa 010. No console, a tabela mostra a página da primeira ocorrência.

**Proteção e documentação**

- **FR-021**: O `find` NÃO DEVE criar nem alterar nada na pasta de entrada (Princípio I); fora o
  CSV pedido, o `--log` e o texto guardado do OCR, nada é gravado.
- **FR-022**: `docs/CLI.md` (seção do `find` e visão geral), `README.md` e `docs/ROADMAP.md`
  DEVEM ser atualizados; o `extract --dry-run` continua documentado e inalterado.

### Key Entities

- **Linha de resultado**: termo, caminho completo do PDF, página, tipo, similaridade, via OCR,
  situação.
- **Lista (CSV)**: conjunto das linhas de resultado e de não verificados, num formato estável
  que a etapa 010 vai ler.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para a mesma pasta e as mesmas opções, as páginas listadas pelo `find` são
  exatamente as que o `extract` encontraria (100% de coincidência), inclusive com OCR e busca
  aproximada.
- **SC-002**: Uma busca com o `find` sobre ~1 milhão de páginas com texto termina em até 30
  minutos num computador comum de escritório (a mesma meta do `extract`).
- **SC-003**: Com `--files-only`, numa pasta em que o termo aparece no início dos PDFs, a busca é
  pelo menos 3 vezes mais rápida que a busca completa.
- **SC-004**: Em 100% das execuções, nada é criado na pasta de entrada, e nenhum arquivo além do
  CSV pedido e do log é gravado.
- **SC-005**: O CSV gerado abre no Excel em português com as colunas no lugar certo, inclusive com
  `;` e aspas nos caminhos ou trechos, e nunca sobrescreve um arquivo existente.
- **SC-006**: Um usuário que conhece a pesquisa avançada do Acrobat consegue fazer a mesma
  consulta com o `find` usando só o exemplo do `--help`.

## Assumptions

- O nome da opção de "só arquivos" é `--files-only` (inglês, como as demais).
- O limite para sugerir `--csv` é 200 linhas.
- O caminho na tabela pode ser um link clicável nos terminais que suportam (ex.: Windows
  Terminal), abrindo o PDF; nos demais, é texto comum. Abrir direto na página não é garantido.
- O `find` reaproveita a varredura, a extração, a comparação e a configuração do `extract`; só o
  resultado final muda (ARQUITETURA §6).
- A etapa incrementa o MINOR da versão (0.6.0, sobre a 0.5.0 da 003, ainda não mesclada).

## Out of Scope

- `spdf extract --from-csv` (etapa 010, a próxima).
- Contagem de ocorrências por página.
- Vários termos numa mesma execução.
- Interface gráfica (futura janela).
- Abrir o PDF na página encontrada.
