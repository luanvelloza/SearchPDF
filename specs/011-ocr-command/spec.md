# Feature Specification: Comando `spdf ocr` (motores, cache e preenchimento do cache)

**Feature Branch**: `feat/011-ocr-command`

**Created**: 2026-12-07

**Status**: Draft

**Input**: User description: "Criar o comando `spdf ocr`, que agrupa os utilitários do OCR no padrão do `spdf config`: `spdf ocr` sozinho mostra os motores e o uso do cache, com as páginas guardadas de cada motor (substitui `check-ocr`), `spdf ocr clear` apaga o texto guardado (substitui `clear-cache`, com o mesmo comportamento) e, com `--ocr-engine MOTOR`, apaga só o texto desse motor, compactando o arquivo para liberar o espaço de fato, e o novo `spdf ocr fill` passa o OCR nas páginas escaneadas das pastas indicadas só para preencher o cache, sem termo e sem gravar nada além dele, com as mesmas opções de origem e de OCR e a mesma configuração do `extract` e do `find`. Os nomes antigos saem sem apelidos (o programa ainda não foi publicado). O `fill` avisa antes de começar se o teto do cache não comporta o volume, mostra quantas páginas passaram pelo OCR e quantas já estavam guardadas, e com Ctrl+C mantém o que já foi feito."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (011), `docs/CLI.md` (`check-ocr`, `clear-cache`, opções de OCR e
> `spdf config`), `specs/002-ocr-cache/` (motores e cache), `specs/009-config/` (configuração) e
> `specs/010-extract-from-csv/` (motor do OCR na lista).

## Clarifications

### Session 2026-12-05 (decisões registradas no roadmap, depois dos testes da 003 e da 007)

- Q: Por que preencher o cache? → A: O OCR é a parte demorada. Passar o OCR quando houver tempo
  (por exemplo, à noite) faz as buscas seguintes só lerem o texto guardado.
- Q: Por que agrupar? → A: `check-ocr` e `clear-cache` viram subcomandos de `spdf ocr`, no padrão
  do `spdf config`; o `--help` principal fica com quatro comandos grandes (`extract`, `find`,
  `config`, `ocr`).
- Q: Nome `ocr` ou `cache`? → A: `ocr`: o cache guarda só texto de OCR.
- Q: Apelidos para os nomes antigos? → A: Não: o programa ainda não foi publicado.
- Q: Subcomandos em português ou inglês? → A: Inglês, como os demais (`clear`, `fill`).

### Session 2026-12-07 (conversa depois dos testes da 010 com dois motores)

- Q: O cache é um só para os dois motores? → A: Sim: um arquivo, com um registro por arquivo +
  página + motor. Trocar de motor não apaga nada, e um motor nunca usa o texto do outro.
- Q: Dá para limpar só um motor? → A: Hoje não; a 011 acrescenta `spdf ocr clear --ocr-engine
  MOTOR`, com o mesmo nome de opção do `extract`, do `find` e do `fill`. Sem a opção, `ocr clear`
  continua apagando tudo, o certo para privacidade.
- Q: Por que limpar por motor? → A: Principalmente ao atualizar um motor (versão nova, outro pacote
  de idioma), para refazer o OCR dele sem perder o dos outros; e para recuperar o espaço de um
  motor abandonado. Apagar só os registros não diminui o arquivo: ele precisa ser compactado.

### Session 2026-12-07 (`/speckit-specify`)

- Q: Depois do aviso de que o teto do cache não comporta o volume, o `fill` segue, recusa ou pede
  confirmação? → A: **Recusa** (código 2), sugerindo aumentar `ocr.cache_max` ou escolher menos
  pastas. O `fill` é feito para rodar sem ninguém olhando; seguir perderia trabalho em silêncio e
  perguntar travaria a execução agendada.
- Q: Um ou vários motores por `fill`? → A: **Um por execução** (o em vigor ou o de
  `--ocr-engine`), como no `extract` e no `find`. Para os dois motores, rodar duas vezes.
- Q: A versão do motor passa a invalidar o texto guardado? → A: **Não.** Ao atualizar um motor, o
  usuário usa `ocr clear --ocr-engine MOTOR` ou `fill --no-cache`; o resumo do `fill` lembra a
  regra.
- Q: E um aviso único de "motor atualizado" (sem invalidar nada)? → A: **Não.** O RapidOCR só muda
  quando o próprio usuário atualiza o spdf (vem com ele), então o aviso só repetiria o que ele
  acabou de fazer; o motor do Windows não informa versão, e usar a versão do Windows avisaria todo
  mês sem motivo. Se uma versão do spdf trouxer um motor que lê bem diferente, o CHANGELOG dessa
  versão sugere `spdf ocr clear --ocr-engine MOTOR`.

### Session 2026-12-07 (`/speckit-clarify`)

- Q: Na conferência do teto antes do `fill`, o volume estimado é comparado com o teto inteiro ou
  com o espaço que sobra? → A: **Com o teto inteiro.** Recusa só se o volume estimado do próprio
  `fill` passar do teto. Se for preciso abrir espaço, sai o texto usado há mais tempo (de outras
  pastas ou motores), como sempre, e o programa avisa antes de começar quanto vai sair.
- Q: O `fill` aceita `--dry-run` para mostrar a estimativa sem fazer o OCR? → A: **Sim.** Mostra os
  PDFs, as páginas que passariam pelo OCR, as já guardadas, o volume estimado e se cabe no teto
  (ou quanto texto antigo sairia) e o tempo estimado; não faz o OCR do volume, só o da amostra de
  tempo; código 2 se não couber no teto.
- Q: O `fill` mostra uma estimativa de tempo antes de começar? → A: **Sim, por amostra.** Antes de
  começar (e no `--dry-run`), o `fill` faz o OCR de uma pequena amostra das páginas que ia ler,
  mede a velocidade e mostra "Tempo estimado: cerca de ..."; durante a execução, a barra mostra o
  tempo restante com a velocidade real, como no `extract`. O texto da amostra fica guardado no
  cache e essas páginas contam como feitas, inclusive no `--dry-run` (como o `extract --dry-run`,
  que não gera arquivos de resultado mas guarda o OCR que fez).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Preencher o cache com antecedência (Priority: P1)

Um analista tem uma pasta de RH com milhares de PDFs escaneados. Antes de um prazo, ele roda
`spdf ocr fill -i D:\RH` no fim do expediente. Na manhã seguinte, cada `spdf find` e `spdf extract
--ocr` nessa pasta termina em segundos, porque as páginas escaneadas já foram lidas e só o texto
guardado é consultado.

**Why this priority**: É a funcionalidade nova que muda o uso do dia a dia: hoje o OCR acontece na
primeira busca, com o usuário esperando, e o único jeito de antecipar é buscar um termo que não
existe.

**Independent Test**: Rodar `spdf ocr fill` numa pasta com PDFs escaneados e, depois, `spdf find`
com `--ocr` e o mesmo motor na mesma pasta: o `find` informa que todas as páginas de OCR vieram
do cache e nenhuma passou pelo OCR de novo.

**Acceptance Scenarios**:

1. **Given** uma pasta com PDFs escaneados e o cache vazio, **When** o usuário roda `spdf ocr fill
   -i PASTA`, **Then** cada página que o `extract --ocr` mandaria para o OCR passa pelo OCR e tem o
   texto guardado; nenhum PDF nem pasta é criado; o resumo mostra quantas páginas passaram pelo
   OCR.
2. **Given** o `fill` já feito na pasta, **When** o usuário roda `spdf find -t TERMO -i PASTA --ocr`
   com o mesmo motor, DPI e orientação, **Then** nenhuma página passa pelo OCR de novo e o resumo
   informa as reaproveitadas do cache.
3. **Given** o `fill` já feito, **When** o usuário roda o `fill` de novo na mesma pasta, **Then**
   nenhuma página passa pelo OCR; o resumo mostra todas como já guardadas.
4. **Given** um `fill` em andamento, **When** o usuário aperta Ctrl+C, **Then** o texto das páginas
   já lidas fica guardado, o resumo mostra o que foi feito até ali e avisa que foi interrompido; ao
   rodar de novo, só as páginas que faltavam passam pelo OCR.
5. **Given** `ocr.engine = rapidocr` gravado na configuração, **When** o usuário roda o `fill` sem
   `--ocr-engine`, **Then** o OCR usa o RapidOCR; com `--ocr-engine windows`, usa o Windows (a
   opção digitada vence).
6. **Given** uma pasta só com PDFs que têm camada de texto, **When** o usuário roda o `fill`,
   **Then** nenhuma página passa pelo OCR e o resumo diz que nenhuma página precisava de OCR
   (código 0).
7. **Given** o motor escolhido não está pronto (não instalado, sem o idioma português), **When** o
   usuário roda o `fill`, **Then** o programa recusa antes de começar, com a mesma mensagem do
   `extract --ocr` (código 2).
8. **Given** um volume de páginas a ler maior do que o teto do cache comporta, **When** o usuário
   roda o `fill`, **Then** o programa recusa antes de começar (código 2), com o volume estimado e o
   teto em vigor, e sugere aumentar `ocr.cache_max` ou escolher menos pastas; nenhuma página
   passa pelo OCR.
9. **Given** um volume estimado que cabe no teto, mas não no espaço livre (o cache já tem texto de
   outras pastas), **When** o usuário roda o `fill`, **Then** o programa avisa antes de começar
   quanto texto antigo vai sair (o usado há mais tempo) e segue.
10. **Given** uma pasta com PDFs escaneados, **When** o usuário roda `spdf ocr fill -i PASTA
    --dry-run`, **Then** o programa mostra os PDFs, as páginas que passariam pelo OCR, as já
    guardadas, o volume estimado, se cabe no teto e o tempo estimado; só as páginas da amostra
    passam pelo OCR, e o texto delas fica guardado.
11. **Given** um `fill` prestes a começar, **When** a conferência do teto passa, **Then** o programa
    faz o OCR de uma pequena amostra, mostra "Tempo estimado: cerca de ..." e segue; as páginas da
    amostra contam como feitas, e a barra mostra o tempo restante durante a execução.

---

### User Story 2 - Ver os motores e o uso do cache por motor (Priority: P2)

O analista quer saber quais motores estão prontos e quanto texto cada um guardou, por exemplo
depois de testar o RapidOCR. Ele roda `spdf ocr` e vê, além do que o `check-ocr` mostrava, quantas
páginas cada motor tem guardadas.

**Why this priority**: Substitui o `check-ocr` (que sai na 011) e responde à dúvida que surgiu nos
testes da 010: o que é de cada motor no cache.

**Independent Test**: Com páginas guardadas pelos dois motores, `spdf ocr` mostra os motores, o
total, o teto e uma linha por motor com as páginas guardadas; `spdf check-ocr` não existe mais.

**Acceptance Scenarios**:

1. **Given** um cache com páginas do `windows` e do `rapidocr`, **When** o usuário roda `spdf ocr`,
   **Then** aparecem os motores e a situação de cada um (como no `check-ocr`), o total guardado, o
   teto, o caminho do arquivo, o aviso de dados pessoais (citando `spdf ocr clear`) e, abaixo do
   total, uma linha por motor com as páginas guardadas e o espaço aproximado.
2. **Given** um motor que guardou texto e depois foi desinstalado, **When** o usuário roda `spdf
   ocr`, **Then** a linha desse motor no uso do cache continua aparecendo.
3. **Given** o motor em vigor pronto, **When** o usuário roda `spdf ocr`, **Then** o código é 0; se
   ele não estiver pronto, o código é 1 (como no `check-ocr`).
4. **Given** a 011 instalada, **When** o usuário digita `spdf check-ocr` ou `spdf clear-cache`,
   **Then** o programa responde que o comando não existe (código 2), sem apelido.

---

### User Story 3 - Apagar o texto guardado, todo ou de um motor (Priority: P3)

Depois de atualizar o RapidOCR, o analista quer que as páginas lidas pela versão antiga sejam
lidas de novo, sem perder as horas de OCR do motor do Windows. Ele roda `spdf ocr clear
--ocr-engine rapidocr`. Em outro momento, por privacidade, ele apaga tudo com `spdf ocr clear`.

**Why this priority**: O `ocr clear` sem opção só troca o nome do `clear-cache`; a limpeza por
motor é um complemento pequeno e de uso eventual.

**Independent Test**: Com páginas dos dois motores, `spdf ocr clear --ocr-engine rapidocr` deixa
zero páginas do `rapidocr`, mantém todas as do `windows` e diminui o arquivo no disco; `spdf ocr
clear` apaga tudo.

**Acceptance Scenarios**:

1. **Given** um cache com texto, **When** o usuário roda `spdf ocr clear`, **Then** todo o texto
   guardado é apagado e o programa informa o espaço liberado, exatamente como o `clear-cache`.
2. **Given** um cache com páginas dos dois motores, **When** o usuário roda `spdf ocr clear
   --ocr-engine rapidocr`, **Then** só as páginas do `rapidocr` são apagadas, as do `windows`
   continuam valendo, o arquivo é compactado e o programa informa as páginas apagadas e o espaço
   liberado de fato no disco.
3. **Given** um motor sem nada guardado, **When** o usuário roda `spdf ocr clear --ocr-engine
   MOTOR`, **Then** o programa informa "Nenhum texto guardado do motor MOTOR" (código 0).
4. **Given** um nome que não é motor conhecido nem aparece no cache, **When** o usuário roda `spdf
   ocr clear --ocr-engine xyz`, **Then** o programa recusa com os nomes válidos (código 2) e nada é
   apagado.
5. **Given** o cache vazio, **When** o usuário roda `spdf ocr clear`, **Then** o programa informa
   "Nenhum texto guardado." (código 0).

---

### Edge Cases

- **PDFs com senha, corrompidos ou ilegíveis** no `fill`: pulados e listados no resumo como não
  verificados (código 3), como no `extract`.
- **Falha no OCR de uma página**: contada e informada no resumo (código 3); nada de errado é
  guardado, e a página é tentada de novo no próximo `fill`.
- **Arquivos só na nuvem (OneDrive)**: baixados e verificados por padrão, com o aviso de quantos
  arquivos e bytes serão baixados antes de começar; com `--skip-cloud`, pulados e listados.
- **Nenhum PDF na pasta**: o resumo informa (código 1), como no `extract`.
- **Pasta de entrada inexistente**: erro de uso (código 2).
- **`--no-cache` no `fill`**: refaz o OCR das páginas mesmo que já estejam guardadas e substitui o
  texto (por exemplo, depois de atualizar um motor).
- **PDF alterado depois do `fill`**: o texto guardado deixa de valer (tamanho ou data mudaram), como
  hoje; o próximo `fill` ou busca refaz o OCR dessa página.
- **Outra execução do `spdf` usando o cache ao mesmo tempo** (por exemplo, um `find` durante o
  `fill`): as duas continuam funcionando; nenhuma página guardada é perdida.
- **`ocr clear` durante um `fill`**: o `fill` segue e volta a guardar as páginas que ler depois da
  limpeza.
- **Teto do cache atingido no meio do `fill`** (a estimativa ficou abaixo do real): o descarte
  automático de sempre vale (sai o que foi usado há mais tempo), e o resumo avisa que o teto foi
  atingido e quantas páginas deste `fill` saíram.
- **Opções de busca ou de saída no `fill`** (`-t`, `-o`, `--fuzzy`, `--exact`, `--regex`,
  `--per-page`, `--csv`, `--from-csv`, `--no-ocr` e as demais da lista do contrato
  `contracts/cli-ocr.md`): erro de uso (código 2), com a explicação de que o `fill` só lê e
  guarda o texto do OCR; `--ocr` recebe a explicação de que o OCR já é sempre ligado.
- **`--log` dentro da pasta de entrada**: recusado, como no `extract` (Princípio I).
- **Cache inacessível** (arquivo bloqueado ou sem permissão no perfil): o programa avisa antes de
  começar o `fill` (código 2) e nada é lido.

## Requirements *(mandatory)*

### Functional Requirements

**Comando e nomes**

- **FR-001**: O programa DEVE ter o comando `spdf ocr`, com os subcomandos `clear` e `fill`, no
  padrão do `spdf config`. O `--help` principal DEVE listar os comandos `extract`, `find`,
  `config` e `ocr` (e os atalhos de sempre).
- **FR-002**: Os comandos `check-ocr` e `clear-cache` DEVEM deixar de existir, sem apelidos; toda
  mensagem do programa e toda a documentação que os citava DEVEM passar a citar `spdf ocr` e
  `spdf ocr clear`.

**`spdf ocr` (situação)**

- **FR-003**: `spdf ocr` sem subcomando DEVE mostrar o mesmo que o `check-ocr` mostrava (motores,
  situação de cada um, motor em vigor e de onde ele vem, total guardado, teto em vigor, caminho do
  arquivo, aviso de dados pessoais) e, abaixo do total, uma linha por motor com texto guardado,
  com as páginas e o espaço aproximado de cada um.
- **FR-004**: A linha de um motor no uso do cache DEVE aparecer enquanto houver texto guardado dele,
  mesmo que o motor não esteja mais instalado.
- **FR-005**: `spdf ocr` DEVE sair com código 0 se o motor em vigor estiver pronto e 1 caso
  contrário, como o `check-ocr`.

**`spdf ocr clear`**

- **FR-006**: `spdf ocr clear` sem opção DEVE apagar todo o texto guardado e informar o espaço
  liberado, com o mesmo comportamento e as mesmas mensagens do `clear-cache`.
- **FR-007**: `spdf ocr clear --ocr-engine MOTOR` DEVE apagar só o texto guardado por esse motor,
  manter o dos demais, compactar o arquivo do cache e informar as páginas apagadas e o espaço
  liberado no disco.
- **FR-008**: O `--ocr-engine` do `clear` DEVE aceitar o nome de um motor conhecido (instalado ou
  não) ou de um motor que tenha texto guardado; outro nome DEVE ser recusado com os nomes válidos
  (código 2), sem apagar nada. Um motor sem texto guardado DEVE dar a mensagem "Nenhum texto
  guardado do motor MOTOR" (código 0).
- **FR-009**: O `clear` NÃO DEVE exigir que o motor esteja instalado ou pronto.

**`spdf ocr fill`**

- **FR-010**: `spdf ocr fill` DEVE aceitar as mesmas opções de origem do `extract` e do `find`
  (`-i`, `--include`, `--exclude`, `-n`, `--skip-cloud`), as mesmas de OCR (`--ocr-engine`,
  `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate`, `--no-cache`) e as de execução
  (`-w`, `-q`, `-v`, `--log`, `--dry-run`), com os mesmos padrões, a mesma configuração (`spdf config`) e a
  regra de que a opção digitada vence. O OCR é sempre ligado no `fill`: não precisa de `--ocr`.
- **FR-011**: O `fill` NÃO DEVE aceitar opções de termo, de busca ou de saída (ver Edge Cases):
  essas opções DEVEM dar erro de uso (código 2) explicando que o `fill` só guarda o texto do OCR.
- **FR-012**: O `fill` DEVE escolher as páginas que passam pelo OCR com o mesmo critério do
  `extract --ocr` (sem texto, menos de `--ocr-min-chars` caracteres ou, com `--ocr-force`, ≥ 80%
  imagem) e DEVE guardar o texto exatamente como o `extract` e o `find` guardariam, para que uma
  busca seguinte com o mesmo motor, DPI e orientação reaproveite tudo.
- **FR-013**: Uma página com texto guardado válido DEVE ser pulada e contada como "já guardada";
  com `--no-cache`, DEVE passar pelo OCR de novo e o texto novo DEVE substituir o antigo.
- **FR-013a**: Com `--dry-run`, o `fill` DEVE mostrar a estimativa (PDFs, páginas que passariam
  pelo OCR, páginas já guardadas, volume estimado, se cabe no teto ou quanto texto antigo sairia,
  tempo estimado) sem fazer o OCR do volume e sem gravar nada além do texto da amostra de tempo
  (FR-013b); o código de saída DEVE seguir a conferência do teto (2 se não couber) e, fora isso,
  os códigos do FR-018.
- **FR-013b**: Depois da conferência do teto e antes do OCR do volume (e no `--dry-run`), o `fill`
  DEVE fazer o OCR de uma pequena amostra das páginas que ia ler, medir a velocidade e mostrar o
  tempo estimado ("cerca de ..."), como referência aproximada. O texto da amostra DEVE ser
  guardado e essas páginas DEVEM contar como feitas. Durante a execução, a barra de progresso DEVE
  mostrar o tempo restante com a velocidade real, como no `extract`. Sem páginas para o OCR, não
  há amostra nem estimativa de tempo.
- **FR-014**: O `fill` NÃO DEVE gravar nada além do cache (e do `--log`, se pedido): nenhum PDF,
  pasta de saída ou relatório; os arquivos de entrada DEVEM ficar intactos (Princípio I).
- **FR-015**: Antes de começar, o `fill` DEVE conferir se o motor está pronto (código 2 com a mesma
  mensagem do `extract --ocr`), avisar os arquivos do OneDrive que serão baixados (Princípio V) e
  recusar (código 2) se o volume estimado do próprio `fill` passar do que o teto do cache mantém
  (o teto inteiro, não o espaço livre; o descarte deixa o cache em 90% do teto, plano R5),
  mostrando a estimativa e o teto e sugerindo aumentar
  `ocr.cache_max` ou escolher menos pastas. Se o volume couber no teto mas não no espaço livre, o
  `fill` DEVE avisar antes de começar quanto texto antigo vai sair (o usado há mais tempo) e
  seguir.
- **FR-016**: O `fill` DEVE mostrar o progresso ao vivo, como o `extract`, e, no fim, um resumo com:
  PDFs lidos, páginas que passaram pelo OCR agora, páginas já guardadas, páginas que não precisavam
  de OCR, falhas de OCR, arquivos não verificados (listados), tempo, uso do cache depois da
  execução e o lembrete de que o texto vale enquanto o arquivo, o caminho, o motor, o DPI e a
  orientação não mudarem.
- **FR-017**: Com Ctrl+C, o texto das páginas já lidas DEVE ficar guardado, o resumo DEVE mostrar o
  que foi feito e avisar a interrupção (código 3); rodar de novo DEVE pular as páginas já
  guardadas. Interrompido ainda no levantamento, nenhuma página passa pelo OCR e o resumo mostra
  o que foi levantado até ali.
- **FR-018**: Códigos de saída do `fill`: 0 se todos os arquivos foram verificados (mesmo sem
  nenhuma página para o OCR); 1 se nenhum PDF foi encontrado; 2 erro de uso; 3 se algum arquivo
  não pôde ser verificado, alguma página falhou no OCR ou a execução foi interrompida.
- **FR-019**: Cada execução do `fill` DEVE usar um único motor: o de `--ocr-engine` ou, sem a
  opção, o em vigor na configuração. Uma lista de motores em `--ocr-engine` DEVE ser recusada como
  no `extract` (código 2).

**Validade do texto guardado**

- **FR-020**: O texto guardado DEVE continuar valendo enquanto o arquivo (caminho, tamanho e data),
  o motor, o DPI e a orientação não mudarem, como hoje. A versão do motor NÃO DEVE invalidar o
  texto guardado: depois de atualizar um motor, o usuário usa `ocr clear --ocr-engine MOTOR` ou
  `fill --no-cache`.

**Documentação**

- **FR-021**: `docs/CLI.md`, `README.md`, `docs/ARQUITETURA.md` e as ADRs que citam os nomes
  antigos DEVEM ser atualizados na mesma entrega, com os exemplos de `spdf ocr`, `ocr clear` e
  `ocr fill`.

### Key Entities *(include if feature involves data)*

- **Uso do cache por motor**: nome do motor, páginas guardadas, espaço aproximado; um por motor
  com texto guardado.
- **Estimativa do preenchimento**: PDFs, páginas para o OCR, páginas já guardadas, volume
  estimado, cabe no teto ou quanto texto antigo sairia, velocidade da amostra e tempo estimado.
- **Resumo do preenchimento**: PDFs lidos, páginas que passaram pelo OCR, já guardadas, sem
  necessidade de OCR, falhas de OCR, arquivos não verificados, interrompido ou não, tempo, uso do
  cache no fim.
- **Texto guardado** (já existe): arquivo, página, motor, validade (tamanho, data, DPI,
  orientação), texto.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Depois de um `fill` completo numa pasta, um `find` e um `extract --ocr` nessa pasta,
  com o mesmo motor, DPI e orientação, fazem OCR em **0** páginas (100% das páginas escaneadas vêm
  do cache).
- **SC-002**: Um segundo `fill` na mesma pasta, sem mudanças, faz OCR em **0** páginas e termina
  em no máximo o dobro do tempo de um `find` sem OCR na mesma pasta.
- **SC-003**: Interrompido com Ctrl+C e rodado de novo, o `fill` nunca faz o OCR de uma mesma página
  duas vezes; a soma das páginas lidas nas duas execuções é igual à de uma execução sem
  interrupção.
- **SC-004**: `ocr clear --ocr-engine X` deixa **0** páginas de X, mantém **100%** das páginas dos
  outros motores e diminui o arquivo no disco.
- **SC-005**: Os arquivos de entrada têm o mesmo hash antes e depois de qualquer `fill`.
- **SC-005a**: A amostra de tempo leva no máximo 1 minuto e nenhuma página dela passa pelo OCR de
  novo no mesmo `fill` nem no `fill` seguinte a um `--dry-run`.
- **SC-006**: Nenhuma mensagem do programa nem página da documentação cita `check-ocr` ou
  `clear-cache` (fora do histórico do CHANGELOG e das specs antigas).

## Assumptions

- O cache continua sendo um único arquivo no perfil do usuário, com um registro por arquivo +
  página + motor, o mesmo teto (`ocr.cache_max`) e o mesmo descarte do que foi usado há mais tempo
  (002, 009).
- O `fill` não depende de `ocr.enabled`: o OCR é a razão de ser do comando.
- O `spdf ocr` e o `ocr clear` não recebem `-i`: tratam do cache inteiro.
- Os nomes antigos saem sem apelido e sem mensagem especial: o programa ainda não foi publicado
  (memória do projeto; ADR 0010 de apelidos).
- As regras do `fill`, do uso por motor e do `clear` por motor ficam fora da camada de CLI, para a
  futura interface gráfica usar as mesmas regras.
- A versão do programa passa a 0.8.0 (comando novo; a remoção dos nomes antigos não exige versão
  maior antes da 1.0).
