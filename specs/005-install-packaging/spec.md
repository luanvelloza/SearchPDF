# Feature Specification: Instalação e empacotamento

**Feature Branch**: `feat/005-install-packaging`

**Created**: 2026-12-08

**Status**: Draft

**Input**: User description: "Permitir que o `spdf` seja instalado e atualizado com um único comando em uma máquina Windows, ficando disponível como `spdf` em qualquer terminal, e gerar um executável empacotado que funcione sem Python instalado, com os motores de OCR incluídos. Incluir guia de instalação, atualização e remoção e o tratamento da pasta de scripts fora do PATH. Definir onde ficam a configuração e o cache de forma compatível com um futuro pacote MSIX da Microsoft Store, em que a linha de comando e uma interface de janela compartilhem os mesmos dados. Travar as versões de todas as dependências, diretas e indiretas, em versões exatas e conferidas, usadas no desenvolvimento, nos testes e no executável, com limites seguros para quem instala pelo Python; atualizar as dependências deve ser uma ação deliberada, validada pelos testes e com verificação de vulnerabilidades conhecidas. Gerar a lista de licenças das dependências."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (005, 012, 013 e 014), `README.md` (seção Instalação),
> `docs/CLI.md` (configuração e cache), `specs/002-ocr-cache/` (motores como plugins e cache) e
> `specs/009-config/` (arquivo de configuração).

## Clarifications

### Session 2026-12-07 (conversa sobre a interface e a Microsoft Store)

- Q: A 005 muda por causa do plano de publicar na Microsoft Store? → A: Sim, no foco: além da
  instalação para quem tem Python, ela entrega o executável empacotado e decide onde ficam a
  configuração e o cache de um jeito que sirva para o futuro pacote da Store (014), em que a
  linha de comando e a janela (013) usam os mesmos dados. A janela e a publicação ficam fora.
- Q: O `spdf` continua sendo usado no terminal? → A: Sim, sempre: a linha de comando é o uso
  principal; a janela será uma opção a mais para os colegas.
- Q: O executável é um arquivo único ou uma pasta? → A: **Uma pasta** com o programa e o que ele
  precisa. O arquivo único se descompacta numa pasta temporária a cada execução (partida lenta,
  mais desconfiança dos antivírus, sobras quando interrompido), e o pacote da Store também é uma
  pasta.
- Q: Plugins de OCR de terceiros funcionam no executável? → A: Não: o executável traz só os
  motores que vêm dentro dele. Plugins de terceiros continuam possíveis na instalação pelo Python.
- Q: E o aviso do Windows ao abrir um programa sem assinatura digital? → A: Fica documentado no
  guia; a assinatura vem com a Store (014).

### Session 2026-12-08 (conversa sobre a segurança e a estabilidade das dependências)

- Q: Há risco de instalar bibliotecas falsas ou adulteradas? → A: Sim (nomes parecidos, nomes
  inventados, versão nova publicada por uma conta invadida, dependências indiretas). A 005 trata
  isso com versões exatas e conferidas, verificação de vulnerabilidades conhecidas e conferência
  de qualquer dependência nova antes de aceitá-la.
- Q: Travar as versões das dependências? → A: Sim. Uma atualização de uma biblioteca pode quebrar
  o programa sem que nada mude no spdf. As versões exatas de todas as bibliotecas (diretas e
  indiretas) ficam registradas com a impressão digital de cada arquivo e são usadas no
  desenvolvimento, nos testes e no executável. Quem instala pelo Python recebe limites seguros.
- Q: Travar significa nunca atualizar? → A: Não. Atualizar é uma ação deliberada, revisável e
  validada pelos testes, de preferência só com versões publicadas há alguns dias.

### Session 2026-12-08 (`/speckit-specify`)

- Q: De onde vem a instalação pelo Python: do índice público de pacotes ou do repositório no
  GitHub? → A: **Direto do repositório no GitHub**, sem publicar no índice público por enquanto.
  O repositório está privado (será público no futuro): até lá, a instalação pelo Python exige o Git
  e acesso ao repositório, e o pacote do executável é distribuído por um canal interno (por
  exemplo, OneDrive ou Teams), com a impressão digital ao lado; quando o repositório for público,
  pela página de versões (releases) do GitHub.
- Q: Quais motores de OCR vão dentro do executável? → A: **Só o do Windows** (o padrão). Para não
  esconder as outras opções, o `spdf ocr` do executável mostra **uma única linha** dizendo que há
  outros motores e onde encontrá-los (o guia de instalação, ou a instalação pelo Python), sem
  repetir o aviso por motor nem em outros comandos. Uma edição completa pode vir depois, se houver
  pedido.
- Q: Como o executável chega ao colega e entra no PATH? → A: **Pacote compactado com um script de
  instalação e outro de remoção**, abertos com clique duplo, que acrescentam e tiram só a pasta do
  `spdf` do PATH do usuário, sem administrador. Motivos: a Microsoft Store pode ser bloqueada em
  máquinas corporativas (o pacote compactado pode ser a forma definitiva para alguns colegas), e
  editar o PATH à mão é arriscado para quem não é técnico.

### Session 2026-12-08 (`/speckit-clarify`)

- Q: Ao instalar o executável, o script copia o `spdf` para uma pasta fixa do perfil ou deixa o
  programa onde o `.zip` foi descompactado? → A: **Copia para uma pasta fixa do perfil**
  (`%LOCALAPPDATA%\Programs\spdf`). O `instalar` de uma versão nova substitui a anterior; o
  `remover` apaga a pasta do programa e a entrada no PATH; depois de instalar, o `.zip` e a pasta
  descompactada podem ser apagados.
- Q: A instalação pelo Python instala sempre uma versão marcada (tag, por exemplo `v0.9.0`) ou o
  que estiver na `main`? → A: **Sempre uma tag de versão.** O guia mostra o comando com a tag da
  versão mais recente; atualizar é rodar o comando com a tag nova. Commits na `main` (por exemplo,
  só de documentação) não chegam a quem instalou.
- Q: Com quais versões do Python a instalação pelo Python deve funcionar? → A: **Só Python 3.14 ou
  mais novo** (o que é testado; hoje o projeto declara 3.12+ sem testar). Um Python mais antigo é
  recusado na instalação com mensagem clara; o guia informa as versões testadas e indica o
  executável ou a instalação do 3.14. Ampliar a faixa depois exige testar cada versão acrescentada.
- Q: Quando as dependências são revisadas para atualização? → A: **Antes de cada versão nova do
  `spdf`**, na mesma rodada de testes e de verificação de vulnerabilidades, e **imediatamente**
  diante de um alerta de vulnerabilidade (que pode gerar uma versão de correção). A quarentena de 7
  dias vale nos dois casos, menos para a correção de segurança.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Instalar pelo Python com um comando (Priority: P1)

O mantenedor (e qualquer colega que já tenha Python) instala o `spdf` com um único comando, com os
motores de OCR que quiser. Ao abrir um terminal novo, digita `spdf find ...` de qualquer pasta, sem
clonar o repositório, criar ambiente ou ativar nada. Depois, atualiza e remove também com um
comando.

**Why this priority**: É o passo que tira o `spdf` da pasta do projeto: hoje ele só funciona com o
ambiente do projeto ativado. É também a base sobre a qual as outras histórias são verificadas.

**Independent Test**: Numa conta do Windows com Python e sem o `spdf`, seguir o guia: um comando
instala; num terminal novo, `spdf --version` e `spdf ocr` funcionam em qualquer pasta; o comando de
atualização mantém a configuração e o cache; o de remoção tira o comando `spdf`.

**Acceptance Scenarios**:

1. **Given** um Windows sem o `spdf` (com Python 3.14, ou só com a ferramenta de instalação, que
   instala o Python que faltar), **When** o usuário roda o comando de instalação
   do guia, **Then** num terminal novo `spdf --version` mostra a versão, em qualquer pasta, sem
   ativar ambiente.
2. **Given** o comando de instalação com os motores de OCR, **When** o usuário roda `spdf ocr`,
   **Then** os motores escolhidos aparecem como instalados; sem os motores, o programa funciona
   para PDFs com texto e `spdf ocr` diz o que falta (Princípio IV).
3. **Given** a pasta onde os comandos são instalados não está no PATH, **When** a instalação
   termina, **Then** o guia mostra como perceber isso e como corrigir com um comando, sem editar
   variáveis do Windows à mão.
4. **Given** uma versão anterior instalada, configuração gravada e texto do OCR guardado, **When**
   o usuário roda o comando do guia com a tag da versão nova, **Then** `spdf --version` mostra a
   versão nova e
   `spdf config` e `spdf ocr` mostram a mesma configuração e o mesmo texto guardado.
5. **Given** um commit novo na `main` sem versão nova (por exemplo, só de documentação), **When**
   quem já instalou roda qualquer comando, **Then** nada muda: só uma tag nova é uma atualização.
6. **Given** o `spdf` instalado, **When** o usuário roda o comando de remoção, **Then** o comando
   `spdf` deixa de existir e o guia explica que a configuração e o texto guardado ficam no perfil,
   e como apagá-los (`spdf ocr clear` antes de remover, ou apagar as pastas indicadas).
7. **Given** uma versão nova de uma biblioteca usada pelo `spdf`, fora da faixa testada, **When**
   alguém instala o `spdf` pelo Python, **Then** essa versão não é instalada; entra a mais nova
   dentro da faixa testada.

---

### User Story 2 - Dependências travadas, conferidas e atualizadas de propósito (Priority: P2)

O mantenedor quer ter certeza de que o `spdf` que ele testou é exatamente o que os colegas recebem,
e de que nenhuma biblioteca muda sozinha. Todas as bibliotecas, diretas e indiretas, ficam
registradas com a versão exata e a impressão digital de cada arquivo. Quando ele decide atualizar,
uma ação mostra o que mudou, os testes confirmam que nada quebrou e uma verificação aponta
vulnerabilidades conhecidas. A lista de licenças sai das mesmas versões.

**Why this priority**: É o que dá confiança ao executável (P3): ele precisa levar exatamente o que
foi testado. Também protege contra bibliotecas adulteradas e contra quebras por atualização.

**Independent Test**: Criar um ambiente de desenvolvimento novo a partir do registro de versões e
conferir que as versões são idênticas às registradas; alterar à mão a impressão digital de um
arquivo no registro e conferir que a instalação é recusada; rodar a atualização de uma biblioteca e
conferir que a mudança aparece para revisão, junto com o resultado dos testes e da verificação de
vulnerabilidades.

**Acceptance Scenarios**:

1. **Given** o registro de versões do projeto, **When** o mantenedor cria um ambiente de
   desenvolvimento novo, em qualquer máquina, **Then** todas as bibliotecas instaladas têm
   exatamente as versões registradas.
2. **Given** um arquivo baixado diferente do registrado (impressão digital não confere), **When** a
   instalação a partir do registro roda, **Then** ela é recusada com uma mensagem clara e nada é
   instalado.
3. **Given** uma versão nova de uma biblioteca, **When** o mantenedor roda a atualização, **Then**
   o registro muda numa alteração revisável que lista o que mudou (de qual versão para qual), e a
   alteração só é aceita com os testes passando.
4. **Given** uma biblioteca registrada com uma vulnerabilidade conhecida, **When** a verificação
   roda (antes de cada versão do `spdf`, ou quando o mantenedor pede), **Then** ela aponta a
   biblioteca, a vulnerabilidade e a versão que corrige.
5. **Given** as versões registradas, **When** o mantenedor gera a lista de licenças, **Then** ela
   cobre 100% das bibliotecas que vão com o `spdf` e aponta qualquer licença incompatível com a
   regra da constituição.

---

### User Story 3 - Usar o `spdf` sem Python (executável empacotado) (Priority: P3)

Uma colega do RH não tem Python e não quer instalar nada técnico. Ela baixa o pacote do `spdf`,
segue o guia e, em poucos minutos, roda `spdf find -t "MARIA DA SILVA" -i D:\RH --ocr` no terminal,
com o mesmo resultado que o mantenedor teria.

**Why this priority**: É o que leva o `spdf` aos colegas, e é a base do pacote da Store (014).
Depende das versões travadas (P2) para levar exatamente o que foi testado.

**Independent Test**: Num Windows limpo, sem Python (máquina virtual ou Windows Sandbox), seguir o
guia do executável e rodar `spdf --version`, `spdf ocr`, um `find`, um `extract` com `-w 4` e um
`ocr fill` numa pasta de exemplo; os resultados (páginas, arquivos gerados, códigos de saída) são
os mesmos da instalação pelo Python na mesma pasta.

**Acceptance Scenarios**:

1. **Given** um Windows 10 ou 11 sem Python, **When** a colega segue o guia do executável, **Then**
   `spdf --version` funciona num terminal novo, em qualquer pasta, sem instalar mais nada.
2. **Given** o executável, **When** a colega roda `spdf ocr`, **Then** o motor do Windows aparece
   pronto (se o idioma português estiver instalado, como hoje) e uma única linha informa que há
   outros motores e onde encontrá-los.
3. **Given** o executável, **When** a colega pede o RapidOCR (`--ocr-engine rapidocr`), **Then** o
   programa recusa antes de começar (código 2), dizendo que esse motor não vem no executável e onde
   encontrá-lo.
4. **Given** o pacote descompactado, **When** a colega dá clique duplo no script de instalação e
   abre um terminal novo, **Then** `spdf` funciona em qualquer pasta, mesmo depois de apagar o
   `.zip` e a pasta descompactada; rodar o script de novo não duplica nada; o script de remoção
   apaga a pasta do programa, tira o `spdf` do PATH e não mexe em mais nada (a configuração e o
   texto guardado ficam no perfil, como na instalação pelo Python).
5. **Given** a mesma pasta de PDFs e as mesmas opções, **When** o `find`, o `extract`, o
   `extract --from-csv` e o `ocr fill` rodam no executável e na instalação pelo Python, **Then** as
   páginas encontradas, os arquivos gerados, as mensagens e os códigos de saída são os mesmos.
6. **Given** o executável, **When** a colega roda uma busca com vários processos (`-w 4`) e aperta
   Ctrl+C no meio, **Then** o comportamento é o mesmo da instalação pelo Python: os processos
   trabalham em paralelo, nenhum processo fica aberto depois do fim e o resumo mostra o que foi
   feito.
7. **Given** o Windows avisa, na primeira execução, que o programa não tem assinatura, **When** a
   colega segue o guia, **Then** o guia mostra como conferir que o pacote baixado é o original e
   como seguir com segurança.
8. **Given** uma versão anterior do executável instalada, **When** a colega roda o script de
   instalação da versão nova, **Then** a versão nova substitui a anterior na mesma pasta,
   `spdf --version` mostra a versão nova, e a configuração e o texto do OCR guardado continuam
   valendo.
9. **Given** o executável, **When** a colega usa o `spdf` sem internet, **Then** tudo funciona,
   inclusive o OCR: nada é baixado na primeira execução.

---

### User Story 4 - Os mesmos dados em qualquer forma de instalação (Priority: P4)

O mantenedor usa a instalação pelo Python; um colega usa o executável; no futuro, outro usará o
pacote da Store, com a janela. Em cada máquina, a configuração e o texto guardado do OCR ficam num
lugar só, conhecido e documentado, e trocar de forma de instalação não perde nada.

**Why this priority**: Não muda nada visível hoje, mas mudar o lugar dos dados depois exigiria
migração; decidir agora evita retrabalho na 013 e na 014.

**Independent Test**: Gravar uma preferência (`spdf config set ...`) e preencher o cache com a
instalação pelo Python; remover; instalar o executável; `spdf config` e `spdf ocr` mostram a mesma
preferência e o mesmo texto guardado.

**Acceptance Scenarios**:

1. **Given** uma preferência gravada e texto guardado pela instalação pelo Python, **When** o
   usuário passa a usar o executável na mesma conta do Windows, **Then** a preferência e o texto
   guardado são os mesmos.
2. **Given** a decisão sobre o lugar dos dados, **When** alguém consulta a documentação, **Then**
   ela diz onde ficam a configuração e o cache em cada forma de instalação, inclusive a futura da
   Store, e como a linha de comando e a janela vão compartilhá-los.
3. **Given** um usuário que já usa o `spdf` hoje, **When** ele instala a versão da 005, **Then**
   nada precisa ser migrado: a configuração e o cache existentes continuam valendo.

---

### Edge Cases

- **Instalação antiga do projeto e instalação nova ao mesmo tempo** (o ambiente de
  desenvolvimento e a instalação pelo Python, ou esta e o executável): o guia explica como saber
  qual `spdf` está rodando e recomenda manter só uma forma de instalação para uso diário.
- **Python ausente ou mais antigo que o 3.14**, na instalação pelo Python: a instalação recusa
  com uma mensagem clara, que diz a versão exigida; o guia indica o executável ou a instalação do
  Python 3.14 como alternativa.
- **Perfil do Windows com espaço ou acento no nome** (`C:\Users\João Silva`): instalação,
  executável, configuração e cache funcionam.
- **Executável numa pasta sem permissão de gravação** (por exemplo, dentro de Arquivos de
  Programas): funciona, porque nada é gravado na pasta do programa.
- **Caminhos com mais de 260 caracteres e pastas do OneDrive**: o executável trata como a
  instalação pelo Python (Princípio V).
- **Antivírus bloqueia ou coloca o executável em quarentena**: o guia explica como conferir que o
  pacote é o original e o que fazer.
- **PATH do usuário já longo ou com a pasta do `spdf` de uma versão anterior**: o script de
  instalação não corta nem reordena as outras entradas e troca a entrada antiga pela nova, sem
  duplicar.
- **Pasta do programa apagada à mão, sem passar pela remoção**: o guia explica como tirar o `spdf`
  do PATH (ou rodar o script de remoção do pacote, que funciona mesmo sem a pasta); a configuração
  e o cache seguem no perfil.
- **`spdf` em uso durante a instalação de uma versão nova**: o script de instalação avisa que é
  preciso fechar o `spdf` e não deixa a pasta do programa pela metade (a versão anterior continua
  funcionando).
- **Interrupção durante a instalação ou a atualização**: rodar de novo conclui; a configuração e o
  cache não são afetados.
- **Biblioteca com vulnerabilidade conhecida descoberta depois de uma versão do `spdf`**: a
  verificação aponta; a correção sai numa versão nova do `spdf` com a biblioteca atualizada.
- **Dependência nova sugerida (por pessoa ou por IA)**: só entra depois de conferidos nome, autor,
  origem e licença, registrados no plano da funcionalidade que a acrescenta.
- **Registro de versões sem a versão de uma biblioteca para Windows**: a geração do executável é
  recusada, em vez de usar uma versão não registrada.

## Requirements *(mandatory)*

### Functional Requirements

**Instalação pelo Python**

- **FR-001**: O `spdf` DEVE poder ser instalado num Windows com Python por um único comando
  documentado, isolado dos demais programas Python da máquina, com a escolha dos motores de OCR
  (nenhum, o do Windows, o RapidOCR ou os dois), sem clonar o repositório nem criar ambiente à mão.
  A instalação vem direto do repositório no GitHub (sem publicar no índice público de pacotes),
  sempre de uma tag de versão (`vX.Y.Z`), nunca da `main`; enquanto o repositório for privado, o
  guia informa que é preciso o Git e acesso ao repositório.
- **FR-001a**: A instalação pelo Python DEVE exigir Python 3.14 ou mais novo (as versões testadas);
  com um Python mais antigo, DEVE ser recusada antes de instalar qualquer coisa, com uma mensagem
  que diga a versão exigida. Os testes do projeto DEVEM rodar em cada versão do Python que o guia
  declara como testada.
- **FR-002**: Depois da instalação, `spdf` DEVE funcionar em qualquer terminal novo e em qualquer
  pasta, sem ativar ambiente.
- **FR-003**: Se a pasta dos comandos instalados não estiver no PATH, o guia DEVE mostrar como
  perceber e como corrigir com um comando.
- **FR-004**: Atualizar DEVE ser um único comando (o de instalação, com a tag da versão nova), que
  mantém a configuração e o texto guardado. O guia e o `CHANGELOG.md` DEVEM mostrar a tag mais
  recente, e `spdf --version` DEVE corresponder à tag instalada.
- **FR-005**: Remover DEVE ser um único comando. O guia DEVE explicar que a configuração e o texto
  guardado ficam no perfil (com dados pessoais, no caso do cache) e como apagá-los (Princípio II).
- **FR-006**: Os motores de OCR DEVEM continuar opcionais nessa forma de instalação (Princípio IV);
  os plugins de terceiros continuam possíveis.
- **FR-007**: A instalação pelo Python DEVE limitar cada dependência direta a uma faixa testada,
  para que uma versão nova fora dela não seja instalada automaticamente.

**Dependências travadas e conferidas**

- **FR-008**: O projeto DEVE manter, versionado junto com o código, um registro com a versão exata
  e a impressão digital de cada arquivo de todas as bibliotecas, diretas e indiretas, incluindo as
  dos motores de OCR e as de desenvolvimento.
- **FR-009**: O ambiente de desenvolvimento, os testes e a geração do executável DEVEM usar só as
  versões do registro; um arquivo cuja impressão digital não confere DEVE ser recusado.
- **FR-010**: Atualizar as dependências DEVE ser uma ação deliberada e documentada, que produz uma
  alteração revisável (o que mudou, de qual versão para qual) e só é aceita com todos os testes
  passando. A revisão das atualizações disponíveis DEVE acontecer antes de cada versão nova do
  `spdf` e imediatamente diante de um alerta de vulnerabilidade numa biblioteca registrada. Por
  padrão, só entram versões publicadas há pelo menos 7 dias, salvo uma correção de segurança.
- **FR-011**: Uma verificação de vulnerabilidades conhecidas DEVE poder ser rodada sobre o registro
  a qualquer momento e DEVE ser rodada antes de cada versão do `spdf`; uma vulnerabilidade sem
  correção ou justificativa registrada impede a versão.
- **FR-012**: A lista de licenças de todas as bibliotecas que vão com o `spdf` DEVE ser gerada a
  partir do registro, incluída no executável e no repositório, e DEVE apontar qualquer licença
  incompatível com a regra da constituição (MIT; copyleft fraco só indireto e não modificado).
- **FR-013**: O guia de contribuição DEVE descrever como aceitar uma dependência nova: conferir
  nome, autor, origem, licença e se ela é mesmo necessária, e registrar isso no plano da
  funcionalidade.

**Executável empacotado**

- **FR-014**: O projeto DEVE gerar um pacote do `spdf` que funcione num Windows 10 ou 11 de 64 bits
  sem Python, com todos os comandos e o mesmo comportamento, mensagens e códigos de saída da
  instalação pelo Python.
- **FR-015**: O executável DEVE ser uma pasta com o programa e o que ele precisa (não um arquivo
  único que se descompacta a cada execução) e NÃO PODE gravar nada na própria pasta nem deixar
  sobras em pastas temporárias.
- **FR-016**: O executável DEVE incluir o motor de OCR do Windows (o padrão), pronto para uso sem
  internet: nada é baixado na primeira execução.
- **FR-017**: O executável DEVE ser entregue como um pacote compactado com um script de instalação e
  outro de remoção, abertos com clique duplo, sem exigir permissão de administrador. A instalação
  DEVE copiar o programa para uma pasta fixa do perfil (`%LOCALAPPDATA%\Programs\spdf`),
  substituindo a versão anterior, e acrescentar só essa pasta ao PATH do usuário, sem alterar as
  demais entradas nem o PATH do sistema. A remoção DEVE apagar essa pasta e tirar só essa entrada.
  Rodar a instalação duas vezes NÃO PODE duplicar a entrada, e o `spdf` NÃO PODE depender do
  `.zip` nem da pasta descompactada depois de instalado.
- **FR-018**: O processamento em paralelo (`-w`) e o Ctrl+C DEVEM funcionar no executável como na
  instalação pelo Python, sem processos que sobrem depois do fim.
- **FR-019**: O executável DEVE ser gerado só a partir das versões do registro (FR-008), num
  ambiente novo, por um procedimento documentado e repetível; duas gerações do mesmo commit levam
  as mesmas versões.
- **FR-020**: Cada pacote publicado DEVE vir acompanhado da sua impressão digital, e o guia DEVE
  mostrar como conferi-la antes de usar o pacote e como seguir diante do aviso do Windows sobre
  programa sem assinatura.
- **FR-021**: No executável, `spdf ocr` DEVE listar os motores incluídos e mostrar **uma única
  linha** informando que há outros motores e onde encontrá-los (o guia de instalação ou a
  instalação pelo Python). Essa linha NÃO PODE se repetir por motor nem aparecer em outros
  comandos. O guia DEVE informar que outros motores e plugins de terceiros exigem a instalação pelo
  Python.
- **FR-021a**: No executável, pedir um motor não incluído (`--ocr-engine rapidocr` ou
  `ocr.engine = rapidocr` na configuração) DEVE ser recusado como hoje se recusa um motor não
  instalado (código 2), com a mesma indicação de onde encontrar outros motores.

**Dados (configuração e cache)**

- **FR-022**: A configuração e o texto guardado do OCR DEVEM ficar nas mesmas pastas do perfil do
  usuário em qualquer forma de instalação desta etapa, de modo que trocar de forma de instalação
  não perca nada; os usuários atuais NÃO PODEM precisar de migração.
- **FR-023**: A decisão sobre o lugar dos dados no futuro pacote da Store, em que a linha de comando
  e a janela compartilham a configuração e o cache, DEVE ser tomada nesta etapa e registrada em
  ADR, junto com o que acontece com quem já usa outra forma de instalação na mesma máquina.
- **FR-024**: A geração do pacote DEVE prever um segundo ponto de entrada, sem janela de console,
  reservado para a futura interface (013), sem entregá-la.

**Documentação e versão**

- **FR-025**: O guia de instalação, atualização e remoção DEVE cobrir as duas formas (pelo Python e
  executável), em português, com o executável escrito para quem não usa o terminal no dia a dia; o
  `README.md` DEVE apontar para ele.
- **FR-026**: `docs/ARQUITETURA.md`, `docs/CLI.md` (lugar dos dados) e `CONTRIBUTING.md`
  (dependências e geração do executável) DEVEM ser atualizados; as decisões de empacotamento e de
  lugar dos dados DEVEM ter ADR.
- **FR-027**: A versão do programa DEVE passar a 0.9.0, com a entrada no `CHANGELOG.md`.

### Key Entities *(include if feature involves data)*

- **Registro de versões**: para cada biblioteca (direta ou indireta), nome, versão exata, origem e
  impressão digital de cada arquivo; versionado com o código.
- **Faixa testada**: para cada dependência direta, a menor e a maior versão aceitas na instalação
  pelo Python.
- **Pacote do executável**: versão do `spdf`, motores incluídos, lista de licenças, impressão
  digital do pacote.
- **Relatório de vulnerabilidades**: biblioteca, versão, vulnerabilidade, versão que corrige,
  justificativa quando houver.
- **Lista de licenças**: biblioteca, versão, licença, se é direta ou indireta.
- **Lugar dos dados**: pasta da configuração e pasta do cache em cada forma de instalação (pelo
  Python, executável, futura Store).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Num Windows com Python 3.14, ou só com a ferramenta de instalação (que instala o
  Python que faltar), a instalação pelo Python leva **1** comando e, num terminal
  novo, `spdf --version` funciona em qualquer pasta; atualizar e remover levam **1** comando cada.
- **SC-002**: Num Windows limpo, sem Python, uma pessoa seguindo o guia do executável roda o
  primeiro `spdf find` em até **10 minutos**, sem instalar nada além do `spdf`.
- **SC-003**: Na mesma pasta de exemplo, o executável e a instalação pelo Python produzem **100%**
  dos mesmos resultados (páginas, arquivos gerados, códigos de saída) no `find`, no `extract`, no
  `extract --from-csv` e no `ocr fill`, inclusive com `-w 4`.
- **SC-004**: Dois ambientes criados a partir do registro, em máquinas diferentes, têm **100%** das
  bibliotecas nas mesmas versões; um arquivo com impressão digital diferente é recusado em
  **100%** das tentativas.
- **SC-005**: Depois de atualizar o `spdf` (pelo Python ou pelo executável) ou de trocar de forma de
  instalação, **100%** da configuração e do texto guardado continuam valendo.
- **SC-006**: Com o executável, `spdf --version` responde em até **2 segundos** a partir da segunda
  execução, e nenhuma sobra fica em pastas temporárias depois de qualquer comando.
- **SC-007**: Em cada versão publicada do `spdf`: **0** vulnerabilidades conhecidas sem correção ou
  justificativa, **100%** das bibliotecas na lista de licenças e **0** licenças incompatíveis.
- **SC-008**: Os arquivos de entrada têm o mesmo hash antes e depois de qualquer comando rodado
  pelo executável, e nada é criado na pasta de entrada (Princípios I e VI).
- **SC-009**: O executável funciona sem internet em **100%** dos comandos, inclusive com o OCR.

## Assumptions

- Plataforma: Windows 10 e 11 de 64 bits (x64). Outras plataformas e processadores ARM ficam fora.
- Fora do escopo: a janela (013), o pacote e a publicação na Microsoft Store, a assinatura digital
  e a atualização automática (014). Um pacote da Store de teste, instalado só localmente, pode
  servir para validar a decisão sobre o lugar dos dados, se for barato; não é entrega.
- Enquanto o repositório for privado, o pacote do executável é distribuído por um canal interno
  (por exemplo, OneDrive ou Teams); quando for público, como anexo de uma versão (release) no
  GitHub. Nos dois casos, com a impressão digital ao lado.
- O executável tem uma edição só, com o motor do Windows. Uma edição completa (com o RapidOCR) fica
  para depois, se houver pedido; nada nesta etapa a impede.
- "Um único comando" na instalação pelo Python supõe que a ferramenta de instalação de programas
  isolados já está na máquina; o guia mostra como obtê-la uma vez.
- O ambiente de desenvolvimento (`.venv` do projeto) continua existindo para quem desenvolve; a
  conformidade da regra "dependências instaladas via `pip`, em `.venv`" da constituição com a
  ferramenta escolhida para o registro de versões é verificada no `/speckit-plan` (pode exigir
  ajuste de redação na constituição).
- As pastas atuais continuam: configuração em `%APPDATA%\spdf` e cache em `%LOCALAPPDATA%\spdf`
  (009, 002), com as variáveis `SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` para os testes.
- Comandos, opções, códigos de saída e relatório não mudam nesta etapa. Mudam só as mensagens do
  contrato `contracts/cli-changes.md`: as dicas de instalação dos motores, a linha de outros
  motores e a de motor desconhecido no executável, e o `--version` do executável.
- O motor do Windows continua exigindo o idioma português instalado no Windows, como hoje.
