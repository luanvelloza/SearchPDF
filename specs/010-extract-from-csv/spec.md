# Feature Specification: Extrair a partir da lista do `find` (`spdf extract --from-csv`)

**Feature Branch**: `feat/010-extract-from-csv`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Adicionar `spdf extract --from-csv ARQUIVO`, que lê a lista gerada pelo `spdf find --csv` (colunas `termo`, `arquivo`, `pagina` e as opcionais `tipo`, `similaridade`, `via_ocr`), possivelmente editada à mão, e gera os PDFs só com as páginas listadas, sem varrer pastas. Antes de extrair, reconfere o termo em cada página listada e avisa as que não conferem mais; linhas inválidas são puladas e contadas no resumo. Mantém as regras do `extract`: nomes, subpasta `aproximados\`, relatório, nunca sobrescrever, saída fora das pastas de origem e os mesmos códigos de saída."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (010), contrato da lista em
> [`specs/007-find/contracts/lista-csv.md`](../007-find/contracts/lista-csv.md), `docs/CLI.md`
> (`extract` e `find`), `specs/001-extract-pages/`, `specs/003-fuzzy-search/` e `specs/009-config/`.

## Clarifications

### Session 2026-12-04 (decisões tomadas na conversa da 007, registradas no roadmap)

- Q: Para que serve a 010? → A: Revisar a lista do `find` (por exemplo, apagar no Excel os
  aproximados que não são a pessoa certa) e depois extrair **só essas páginas**, sem vasculhar as
  pastas de novo.
- Q: E se o PDF mudou depois do `find`? → A: Reconferir o termo nas páginas listadas e avisar as
  que não conferem mais, em vez de extrair às cegas (Princípio III).
- Q: Linhas inválidas (arquivo inexistente, página fora do PDF, coluna faltando)? → A: Pular com
  aviso e contar no resumo, como os arquivos não verificados.
- Q: Pasta de saída? → A: Continua não podendo ficar dentro das pastas dos PDFs de origem.

### Session 2026-12-05 (`/speckit-specify`)

- Q: Como a reconferência sabe se a lista veio de uma busca tolerante, `--exact` ou `--regex`?
  → A: O `find` passa a gravar a coluna `modo` (`tolerante`, `exato` ou `regex`) **no fim** da
  lista, como o contrato da 007 permite, e a 010 lê essa coluna. Em listas sem ela, vale o modo
  digitado no `extract --from-csv` (`--exact`/`--regex`), e, sem opção, o tolerante.
- Q: E as linhas que o próprio usuário acrescenta à mão na planilha? → A: O modo é da lista
  inteira, como o termo. Uma linha com `modo` em branco usa o modo das demais linhas; `tipo` em
  branco é tratado como exato (com a busca aproximada valendo só se estiver ligada por opção ou
  configuração); `via_ocr` em branco segue a regra de OCR do `extract`. Modos diferentes na mesma
  lista, ou uma opção digitada que contradiz a coluna, são recusados antes de começar (código 2).
- Q: O que fazer com a página que não confere mais? → A: Pular, avisar no resumo e no relatório
  e terminar com código 3. Nunca extrair às cegas (Princípio III).
- Q: E se o usuário acrescentar à mão uma linha com o termo de outra pessoa? → A: A execução
  inteira é recusada antes de começar (código 2), mostrando os termos e quantas linhas tem cada
  um; nada é extraído. Pular só as linhas diferentes foi descartado, porque as páginas da outra
  pessoa ficariam esquecidas num aviso do resumo (FR-011).

### Session 2026-12-05 (`/speckit-plan` e `/speckit-analyze`)

- Q: E se o usuário digitar `--no-ocr` ou `--no-fuzzy` com uma lista que tem páginas lidas por OCR
  ou aproximadas? → A: A opção digitada vence a lista (regra geral do projeto). Essas páginas são
  reconferidas sem OCR ou sem busca aproximada e, se não conferirem, o motivo cita a opção.
- Q: E se a lista pedir OCR (`via_ocr=sim`) e o motor não estiver pronto? → A: Recusar antes de
  começar (código 2), sugerindo `--no-ocr`.
- Q: E uma linha de "PDF inteiro" (`--files-only`) cujo PDF não tem mais o termo? → A: É uma
  página que não confere, para o arquivo inteiro: aparece no resumo e no relatório, código 3.

### Session 2026-12-07 (testes com casos reais, antes do merge)

Caso real: lista gerada com `find --ocr --ocr-engine rapidocr --fuzzy`; o `extract --from-csv`
sem opções reconferiu as páginas com o motor padrão (`windows`), que leu os vales pior, e 6 de 9
páginas "não conferiram mais", sem o PDF ter mudado. Com `--ocr --ocr-engine rapidocr`, as 9
conferiram.

- Q: Como a reconferência sabe qual motor leu a página? → A: A coluna `via_ocr` da lista passa a
  trazer o **nome do motor** que leu a página (`windows`, `rapidocr`) ou `não`, no lugar de
  `sim`/`não`. Sem coluna nova. A página é reconferida com esse motor, sem precisar de `--ocr`.
- Q: E listas com `via_ocr=sim`? → A: Não há tolerância: o programa ainda não foi publicado e
  ninguém usa listas antigas. `sim` (ou um motor desconhecido) torna a linha inválida.
- Q: E o `--ocr-engine` digitado? → A: Vale com `--from-csv` mesmo sem `--ocr` e vence a lista em
  todas as páginas de OCR. Uma página que não conferir com outro motor tem o motivo "lida com
  <motor da lista> na lista; reconferida com <motor usado>", para não parecer que o PDF mudou.
- Q: O `relatorio.csv` muda junto? → A: Sim: o `via_ocr` do relatório também traz o nome do motor,
  para os dois arquivos falarem a mesma língua. A tabela do `find` no console mantém o `✓`.
- Q: Lista com motores diferentes entre as linhas? → A: Aceita: cada página é reconferida com o
  seu motor (diferente de termo e modo, que valem para a lista toda).
- Q: E o resumo? → A: Separar exatas e aproximadas sempre que houver uma página aproximada, mesmo
  sem `--fuzzy` (antes, as linhas `aproximado` iam para `aproximados\` sem o aviso no resumo).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Extrair só as páginas que ficaram na lista revisada (Priority: P1)

O analista rodou `spdf find --fuzzy --csv` e abriu a lista no Excel. Apagou as linhas dos
aproximados que eram de outra pessoa e salvou. Agora quer os PDFs só com as páginas que sobraram,
sem esperar uma nova varredura de todas as pastas.

**Why this priority**: é o valor central da etapa; sozinha já fecha o ciclo "pesquisar → revisar
→ extrair".

**Independent Test**: com uma lista de 5 páginas em 3 PDFs, da qual o usuário apagou 2 linhas,
`spdf extract --from-csv C:\Processos\lista.csv -o C:\Processos` gera os PDFs só com as 3
páginas restantes, com o mesmo layout de pasta, nomes e relatório do `extract` comum, sem ler
outros PDFs.

**Acceptance Scenarios**:

1. **Given** uma lista do `find` com as páginas 1 e 4 de `folha.pdf` e a página 30 de
   `ponto_abril.pdf` (aproximada), **When** o usuário executa
   `spdf extract --from-csv lista.csv -o C:\Processos`, **Then** é criada a pasta
   `spdf_<termo>_<data-hora>\` com `folha-<termo>.pdf` (páginas 1 e 4), `aproximados\ponto_abril-<termo>.pdf`
   (página 30) e o `relatorio.csv`, como faria o `extract` com as mesmas páginas encontradas.
2. **Given** a mesma lista com a linha da página 4 apagada no Excel, **When** o usuário executa o
   comando, **Then** `folha-<termo>.pdf` tem só a página 1.
3. **Given** a lista, **When** a execução termina, **Then** só os PDFs listados foram abertos
   (nenhuma pasta foi varrida) e, em cada um, só as páginas listadas foram lidas.
4. **Given** uma lista que veio do `find` sem edição e as mesmas opções, **When** o usuário
   compara com o resultado do `extract` comum, **Then** os PDFs gerados têm exatamente as mesmas
   páginas.
5. **Given** `--dry-run`, **When** o usuário executa com `--from-csv`, **Then** o console mostra
   o que seria extraído (depois da reconferência) e nada é gravado.
6. **Given** `--per-page`, **When** o usuário executa com `--from-csv`, **Then** sai um PDF por
   página listada, com a mesma regra de nomes do `extract --per-page`.

---

### User Story 2 - Não extrair às cegas: reconferir as páginas (Priority: P1)

Entre o `find` e a extração podem passar dias. Alguém pode ter trocado um PDF por outra versão.
O analista quer a garantia de que cada página extraída ainda contém o termo, e quer ser avisado
das que não contêm mais.

**Why this priority**: sem a reconferência, uma lista velha geraria PDFs com páginas de outra
pessoa, que podem acabar num processo. É o Princípio III aplicado à lista.

**Independent Test**: depois do `find`, substitui-se um PDF listado por outro sem o termo; a
extração pula as páginas dele, avisa no resumo e no relatório, e termina com código 3.

**Acceptance Scenarios**:

1. **Given** uma lista cujas páginas ainda contêm o termo, **When** o usuário extrai, **Then**
   todas são extraídas e o resumo diz que todas foram reconferidas.
2. **Given** um PDF listado que foi substituído e cuja página 4 não tem mais o termo, **When** o
   usuário extrai, **Then** a página 4 não é extraída, o resumo mostra
   "1 páginas não conferem mais com a lista (não extraídas)" com o arquivo e a página, o `relatorio.csv` tem uma
   linha com a situação correspondente, e o código de saída é 3.
3. **Given** uma página que veio do OCR (`via_ocr=rapidocr`), **When** o usuário extrai,
   **Then** a reconferência usa o OCR desse motor nessa página (aproveitando o texto guardado no
   cache, quando houver), mesmo sem `--ocr` e com outro motor como padrão.
4. **Given** uma página aproximada (`tipo=aproximado`), **When** o usuário extrai, **Then** a
   reconferência usa a busca aproximada nessa página, mesmo sem `--fuzzy`, e a página continua
   em `aproximados\`.
5. **Given** uma página que era aproximada no `find`, mas agora tem o termo exatamente, **When** o
   usuário extrai, **Then** ela vai para a pasta principal como exata (vale o que a reconferência
   encontrou).
6. **Given** uma lista de `spdf find --regex` (coluna `modo=regex`), **When** o usuário extrai
   sem digitar `--regex`, **Then** a reconferência usa o termo como expressão regular, e as
   páginas conferem.
7. **Given** uma lista sem a coluna `modo` (feita à mão), **When** o usuário extrai sem opção,
   **Then** a reconferência é tolerante; **When** extrai com `--regex`, **Then** o termo é tratado
   como expressão regular.

---

### User Story 3 - Uma lista editada à mão não derruba a extração (Priority: P2)

O analista mexeu na lista no Excel: apagou linhas, digitou um número de página errado, deixou uma
linha em branco, salvou de novo. Ele quer que os erros de uma linha não impeçam a extração das
demais, e que cada problema apareça claramente.

**Why this priority**: editar a lista à mão é o uso esperado; sem isso a função fica frágil. Mas a
extração de listas corretas (P1) já entrega valor sozinha.

**Independent Test**: uma lista com uma linha de arquivo inexistente, uma com página 999 num PDF
de 10 páginas, uma com página "abc" e uma linha em branco extrai as linhas boas, lista as ruins no
resumo com o número da linha e termina com código 3.

**Acceptance Scenarios**:

1. **Given** uma linha cujo arquivo não existe, **When** o usuário extrai, **Then** a linha é
   pulada, aparece no resumo como "linha 7: arquivo não encontrado" e no relatório, e o código de
   saída é 3.
2. **Given** uma linha com a página 999 num PDF de 10 páginas, **When** o usuário extrai,
   **Then** a linha é pulada com "linha 8: página 999 não existe (o PDF tem 10 páginas)".
3. **Given** uma linha com página "abc", zero ou negativa, **When** o usuário extrai, **Then** a
   linha é pulada como página inválida.
4. **Given** linhas totalmente em branco, **When** o usuário extrai, **Then** elas são ignoradas
   sem aviso.
5. **Given** a mesma página listada duas vezes, **When** o usuário extrai, **Then** ela entra uma
   vez só no PDF gerado, e o resumo informa as linhas repetidas.
6. **Given** a lista salva de novo pelo Excel em português ("CSV (separado por vírgulas)", que
   grava sem BOM e na codificação do Windows), **When** o usuário extrai, **Then** os caminhos com
   acentos são lidos corretamente.
7. **Given** a lista sem as colunas obrigatórias (`termo`, `arquivo`, `pagina`), **When** o
   usuário executa, **Then** a execução é recusada antes de começar, com código 2 e a lista das
   colunas que faltam.
8. **Given** uma linha acrescentada à mão só com `termo`, `arquivo` e `pagina` (demais colunas em
   branco) numa lista com `modo=tolerante`, **When** o usuário extrai, **Then** a página é
   reconferida no modo tolerante, como exata, e é extraída se tiver o termo.
9. **Given** uma linha acrescentada à mão de uma página escaneada, com `via_ocr` em branco e o OCR
   desligado, **When** o usuário extrai, **Then** a página não confere, e o motivo diz que ela não
   tem texto e sugere `--ocr` ou preencher `via_ocr` com o nome do motor.
10. **Given** uma lista com `modo=tolerante` em umas linhas e `modo=regex` em outras, ou com
    `modo=regex` e o usuário digitando `--exact`, **When** o usuário executa, **Then** a execução é
    recusada antes de começar, com código 2 e a explicação.

---

### User Story 4 - Aproveitar a lista de "só arquivos" (Priority: P3)

O analista usou `spdf find --files-only --csv` para saber rapidamente quais PDFs têm o
funcionário, revisou a lista de arquivos e agora quer extrair as páginas só desses PDFs.

**Why this priority**: amplia o uso, mas a lista completa por página (P1) cobre o caso principal.

**Independent Test**: com uma lista de 2 PDFs com a página vazia (`--files-only`), a extração
busca o termo em todas as páginas desses 2 PDFs (e só neles) e extrai as encontradas.

**Acceptance Scenarios**:

1. **Given** uma lista com `pagina` vazia e `situacao=ok` em 2 PDFs, **When** o usuário extrai,
   **Then** o termo é buscado em todas as páginas desses 2 PDFs, com as mesmas regras e opções do
   `extract`, e as páginas encontradas são extraídas.
2. **Given** uma lista com linhas `não verificado: ...` (ex.: PDF com senha), **When** o usuário
   extrai, **Then** essas linhas são ignoradas e o resumo informa quantas eram, sugerindo rodar o
   `find` de novo para esses arquivos.

---

### Edge Cases

- **Termos diferentes na mesma lista** (o usuário juntou duas listas): recusado antes de começar,
  com código 2, mostrando os termos encontrados; cada lista deve ter um termo só (o `extract` é
  um termo por execução). O mesmo vale para modos diferentes.
- **Linha acrescentada à mão**: basta `termo`, `arquivo` e `pagina`; as colunas em branco seguem
  as regras da FR-012a. Um valor desconhecido em `modo`, `tipo` ou `via_ocr` (ex.: `talvez`)
  torna a linha inválida.
- **Lista antiga** (gerada pela 0.6.0, sem a coluna `modo`): funciona; o modo vem da opção
  digitada ou é o tolerante.
- **Separador e codificação**: a lista pode estar em UTF-8 (com ou sem BOM) ou na codificação do
  Windows (o Excel em português grava assim), com `;` ou `,` como separador; o separador é
  reconhecido pelo cabeçalho.
- **Colunas extras ou em outra ordem** (ex.: o usuário acrescentou uma coluna "observação"): as
  colunas são reconhecidas pelo nome; as desconhecidas são ignoradas.
- **Mesmo arquivo escrito de jeitos diferentes** (`d:\rh\folha.pdf` e `D:\RH\folha.pdf`): é o
  mesmo arquivo (Windows não diferencia maiúsculas e minúsculas).
- **Caminho relativo** digitado à mão: resolvido a partir da pasta onde está a lista.
- **PDF listado com senha, corrompido ou que não é PDF**: não verificado, como no `extract`.
- **PDF listado só na nuvem do OneDrive**: baixado por padrão, com o aviso de volume;
  `--skip-cloud` pula e lista como não verificado (Princípio V).
- **Mesma página exata e aproximada?** Não acontece: dentro de uma página, a exata vence (003).
  Páginas diferentes do mesmo PDF podem sair uma na pasta principal e outra em `aproximados\`.
- **Linha de "só arquivos" e linhas de página do mesmo PDF**: o PDF inteiro é buscado (a linha de
  "só arquivos" já cobre as demais).
- **Lista vazia** (só o cabeçalho, ou só linhas não verificadas): "Nenhuma página para extrair",
  nenhuma pasta criada, código 1 (código 3 se houver linhas inválidas).
- **Todas as páginas deixaram de conferir**: nenhuma pasta é criada; o resumo lista as páginas;
  código 3.
- **A lista dentro da pasta de origem**: permitido; a lista só é lida.
- **Interrupção (Ctrl+C)**: o que já foi extraído fica gravado e os PDFs pendentes aparecem como
  "execução interrompida", como no `extract` (código 3).
- **Lista muito grande** (dezenas de milhares de linhas): processada normalmente; o progresso
  conta PDFs e páginas da lista.

## Requirements *(mandatory)*

### Functional Requirements

**Comando e opções**

- **FR-001**: O `spdf extract` (e o atalho `spdf e`) DEVE aceitar `--from-csv ARQUIVO`, que
  substitui a varredura de pastas: os PDFs e as páginas vêm da lista.
- **FR-002**: Com `--from-csv`, o termo vem da coluna `termo` da lista. `-t/--target`, `-i/--input`,
  `-n/--no-recursive`, `--include` e `--exclude` NÃO combinam com `--from-csv`: erro de uso
  (código 2) com mensagem clara.
- **FR-003**: Continuam valendo com `--from-csv` as opções de saída (`-o`, `--per-page`,
  `--no-report`, `--dry-run`), de execução (`-w`, `-q`, `-v`, `--log`), `--skip-cloud`, as de OCR
  (motor, DPI, rotação, `--no-cache`...) e as de busca aproximada (`--fuzzy-threshold`...), com as
  mesmas regras de validação e a mesma configuração permanente (009).
- **FR-004**: Os códigos de saída DEVEM ser os do `extract`: 0 (todas as páginas pedidas foram
  extraídas), 1 (a lista não tinha nenhuma página para extrair), 2 (erro de uso: lista inexistente,
  colunas obrigatórias faltando, termos diferentes, opção incompatível, saída dentro de uma pasta
  de origem, modos diferentes na lista, opção de modo que contradiz a lista, lista que pede OCR
  com o motor indisponível), 3 (alguma linha inválida, página que não confere mais, arquivo não verificado,
  falha de gravação ou execução interrompida).

**Leitura da lista**

- **FR-005**: O sistema DEVE ler a lista no formato do contrato da 007, com a coluna `modo` da
  FR-005a (cabeçalho `termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo`),
  reconhecendo as colunas pelo nome. `termo`, `arquivo` e `pagina` são obrigatórias; `tipo`,
  `similaridade`, `via_ocr`, `situacao` e `modo` são opcionais; colunas desconhecidas são
  ignoradas.
- **FR-005a**: O `spdf find --csv` DEVE passar a gravar a coluna `modo` **no fim** da lista, com
  `tolerante`, `exato` ou `regex` conforme a busca feita, em todas as linhas (inclusive nas não
  verificadas). O contrato da lista (`specs/007-find/contracts/lista-csv.md`) e `docs/CLI.md` são
  atualizados; as demais colunas não mudam de nome nem de posição.
- **FR-006**: O sistema DEVE aceitar a lista em UTF-8 (com ou sem BOM) e na codificação padrão do
  Windows, com separador `;` ou `,`, para que uma lista salva de novo pelo Excel em português
  funcione sem ajustes.
- **FR-007**: Linhas com `situacao` diferente de `ok` (não verificados do `find`) DEVEM ser
  ignoradas e contadas no resumo; uma lista sem a coluna `situacao` é tratada como só de linhas
  `ok`. Linhas totalmente em branco são ignoradas sem aviso.
- **FR-008**: Uma linha com `pagina` vazia e `situacao=ok` (lista do `find --files-only`) DEVE
  fazer o termo ser buscado em todas as páginas daquele PDF, com as mesmas regras do `extract`.
  Se o PDF não tiver mais o termo, ele é tratado como página que não confere (FR-016), para o
  arquivo inteiro.
- **FR-009**: Linhas inválidas DEVEM ser puladas, sem interromper as demais, e aparecer no resumo
  e no `relatorio.csv` com o número da linha na lista e o motivo: arquivo não encontrado, página
  que não é um número inteiro positivo, página além do fim do PDF, termo vazio.
- **FR-010**: Páginas repetidas na lista DEVEM entrar uma única vez; o resumo informa quantas
  linhas repetidas havia.
- **FR-011**: Todas as linhas `ok` DEVEM ter o mesmo termo (comparado como na busca tolerante);
  caso contrário, a execução DEVE ser recusada antes de começar (código 2), mostrando cada termo
  com a quantidade de linhas e sugerindo separar as linhas em listas diferentes.

**Reconferência**

- **FR-012**: Antes de extrair, o sistema DEVE reconferir cada página listada, lendo só essa
  página, com as regras de comparação do `extract` no **modo da lista**: o da coluna `modo`; sem a
  coluna (ou com ela em branco em todas as linhas), o digitado (`--exact` ou `--regex`); sem
  opção, o tolerante. O resumo mostra o modo usado e de onde veio.
- **FR-012a**: Linhas acrescentadas à mão podem trazer só `termo`, `arquivo` e `pagina`. Uma linha
  com `modo` em branco usa o modo das demais; `tipo` em branco é tratado como exato (a busca
  aproximada vale nela só se estiver ligada por opção ou configuração); `via_ocr` em branco segue
  a regra de OCR do `extract` (opção ou configuração); `via_ocr` com o nome de um motor
  (`windows`, `rapidocr`) pede o OCR desse motor. Um valor desconhecido nessas colunas torna
  a linha inválida (FR-009).
- **FR-012b**: A execução DEVE ser recusada antes de começar (código 2) quando a lista tiver
  modos diferentes entre as linhas, ou quando `--exact`/`--regex` contradisser a coluna `modo`.
  As mensagens dizem o que foi encontrado e como resolver.
- **FR-013**: Uma página com o nome de um motor em `via_ocr` DEVE ser reconferida com o OCR
  **desse motor** (usando o texto guardado no cache quando valer), mesmo sem `--ocr`; as demais
  seguem a regra de OCR do `extract` (opção ou configuração). Com `--no-ocr` digitado, nenhuma
  página passa pelo OCR, e as lidas por OCR na lista que não conferirem têm o motivo "o OCR foi
  desligado com --no-ocr". Linhas de motores diferentes na mesma lista são aceitas.
- **FR-013a**: `--ocr-engine` digitado DEVE valer com `--from-csv` mesmo sem `--ocr` e vencer o
  motor da lista em todas as páginas de OCR. Se uma página lida por outro motor na lista não
  conferir, o motivo DEVE dizer os dois motores ("lida com rapidocr na lista; reconferida com
  windows"). Um motor da lista que vai ser usado e não está pronto recusa a execução antes de
  começar (código 2).
- **FR-013b**: O `find --csv` DEVE gravar em `via_ocr` o nome do motor que leu a página, ou `não`;
  o `relatorio.csv` (do `extract` e do `extract --from-csv`) também.
- **FR-014**: Uma página com `tipo=aproximado` DEVE ser reconferida também com a busca
  aproximada, mesmo sem `--fuzzy`. Ela confere se a página ainda tiver o termo com similaridade
  igual ou maior que o limiar em vigor ou que a registrada na lista, o que for menor. Com
  `--no-fuzzy` digitado, não há busca aproximada, e as aproximadas que não conferirem têm o motivo
  "a busca aproximada foi desligada com --no-fuzzy".
- **FR-015**: O tipo, o trecho e a similaridade do resultado (pasta principal ou `aproximados\`,
  colunas do relatório) DEVEM vir da reconferência, e não da lista.
- **FR-016**: Uma página que não confere mais NÃO DEVE ser extraída. O resumo e o
  `relatorio.csv` DEVEM mostrar cada uma, com arquivo, página e motivo, e o código de saída é 3.
  Quando a página não tem texto e não passou pelo OCR, o motivo DEVE dizer isso e sugerir `--ocr`
  (ou o nome do motor em `via_ocr`).

**Resultado**

- **FR-017**: A pasta da execução, os nomes dos PDFs gerados (incluindo ` (2)` para nomes
  repetidos), a subpasta `aproximados\`, o `--per-page` e o `relatorio.csv` DEVEM seguir
  exatamente as regras do `extract`. O relatório mantém as mesmas colunas; linhas inválidas e
  páginas que não conferem aparecem com a situação correspondente.
- **FR-018**: O resumo DEVE mostrar, além do que o `extract` já mostra: a lista lida, quantas
  linhas ela tinha, quantas páginas foram reconferidas, quantas não conferem mais, quantas linhas
  foram puladas (inválidas, repetidas, não verificadas do `find`), cada uma com o motivo.
  Exatas e aproximadas DEVEM aparecer separadas sempre que houver uma página aproximada
  (com o aviso para revisar `aproximados\`), mesmo sem `--fuzzy`.
- **FR-019**: Se nenhuma página for extraída, nenhuma pasta de resultado é criada (como no
  `extract`).

**Proteção e documentação**

- **FR-020**: A pasta de saída NÃO PODE estar dentro da pasta de nenhum PDF listado; isso DEVE ser
  recusado antes de começar (código 2). A verificação final do `extract` (nenhum destino coincide
  com um PDF de origem) continua valendo.
- **FR-021**: Nada é criado ou alterado nas pastas dos PDFs listados nem na lista, que é aberta só
  para leitura (Princípio I).
- **FR-022**: `docs/CLI.md` (seção do `extract`, com um exemplo do ciclo `find` → revisar →
  `extract --from-csv`, e a coluna `modo` na seção do `find`), `README.md`, `docs/ROADMAP.md` e o
  contrato da lista da 007 DEVEM ser atualizados, incluindo como acrescentar uma linha à mão.

### Key Entities

- **Lista**: o arquivo CSV lido; tem um termo, uma codificação, um separador e linhas numeradas.
- **Linha da lista**: termo, arquivo, página (ou vazia para "o PDF inteiro"), tipo, similaridade,
  via OCR, situação e modo registrados pelo `find` (ou pelo usuário); pode ser válida, inválida,
  repetida ou ignorada.
- **Modo da lista**: tolerante, exato ou regex; um só por lista, como o termo.
- **Página pedida**: um par arquivo + página que sobrou depois da leitura da lista, com o que se
  esperava dela (tipo, via OCR, similaridade).
- **Resultado da reconferência**: para cada página pedida, se confere ou não, e com que tipo,
  trecho e similaridade; é o que decide o destino da página no resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para uma lista do `find` sem edição e as mesmas opções, os PDFs gerados têm
  exatamente as mesmas páginas que o `extract` comum geraria (100% de coincidência).
- **SC-002**: Uma lista de 1.000 páginas com texto é extraída em até 1 minuto num computador comum
  de escritório, independentemente do tamanho das pastas de origem, porque só as páginas listadas
  são lidas.
- **SC-003**: Em 100% dos casos de teste em que um PDF listado foi trocado depois do `find`, as
  páginas sem o termo são apontadas no resumo e no relatório, e o código de saída é 3.
- **SC-004**: Uma lista editada e salva de novo pelo Excel em português é lida corretamente,
  inclusive com acentos e `;` nos caminhos.
- **SC-005**: Uma linha inválida nunca impede a extração das demais, e 100% delas aparecem no
  resumo com o número da linha e o motivo.
- **SC-006**: Em 100% das execuções, nada é criado ou alterado nas pastas dos PDFs listados nem na
  lista.

## Assumptions

- `--from-csv` é uma opção do `extract`, e não um subcomando novo, como já estava no roadmap.
- Uma lista tem um termo só; juntar listas de pessoas diferentes fica fora desta etapa.
- A pasta de origem de cada PDF é a pasta onde ele está; a lista não guarda a pasta usada no
  `-i` do `find`. Por isso, a regra do Princípio I é "a saída não pode ficar dentro da pasta de
  nenhum PDF listado".
- O formato da lista é o do contrato da 007, com a coluna `modo` acrescentada no fim por esta
  etapa; outras colunas novas, se necessárias, também só no fim.
- A busca aproximada não é um modo: ela vem do `tipo` de cada linha (e, nas linhas sem tipo, da
  opção ou configuração), e só combina com o modo tolerante, como no `extract`.
- Caminhos relativos digitados à mão são resolvidos a partir da pasta da lista.
- A etapa incrementa o MINOR da versão (0.7.0).

## Out of Scope

- Vários termos (ou listas de pessoas diferentes) numa mesma execução.
- Extrair páginas sem reconferir (ex.: páginas acrescentadas à mão que não têm o termo, como a
  página seguinte de um funcionário que ocupa duas páginas; ver as melhorias sem número no
  roadmap).
- Gerar a lista em outro formato (Excel `.xlsx`) ou lê-la de outro lugar que não um arquivo CSV.
- Interface gráfica (futura janela).
