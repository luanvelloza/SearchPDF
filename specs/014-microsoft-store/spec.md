# Feature Specification: SearchPDF na Microsoft Store

**Feature Branch**: `feat/014-microsoft-store`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Publicar o SearchPDF na Microsoft Store como app público e gratuito. Pacote com a janela no menu Iniciar e o comando spdf no terminal; dados do app da Store numa pasta própria, apagada ao desinstalar; texto do OCR, caminho dos PDFs no cache e histórico da janela protegidos no computador em todas as formas de instalação, com o cache antigo legível apagado na atualização; aviso na primeira vez que o OCR é ligado, com Guardar ou Não guardar; SmartScreen e relatórios de falha do WebView2 desligados; política de privacidade publicada e ligada ao app; página da Store com os textos aprovados; instalação pelo GitHub (Releases e uv) para quem não usa a Store; primeira versão pública 1.0.0, só em português."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/ROADMAP.md` (014), `docs/INSTALACAO.md`, `specs/005-install-packaging/`
> (formas de instalação), `specs/011-ocr-command/` (texto guardado), `specs/013-gui/` (janela) e
> ADR 0016 (lugar dos dados, que esta spec revê). Os textos para o público estão em
> [textos/pagina-da-loja.md](textos/pagina-da-loja.md) e
> [textos/politica-de-privacidade.md](textos/politica-de-privacidade.md).

## Clarifications

### Session 2026-12-17 (conversa antes da spec)

- Q: Para quem é a 014? → A: **Para qualquer pessoa.** O SearchPDF passa a ser um projeto público,
  ligado ao perfil do autor. O foco deixa de ser só os colegas, como o roadmap dizia.
- Q: Qual conta, editor e nome? → A: Conta **individual**, editor **Luan Velloza**, aplicativo
  **SearchPDF**. Gratuito, em todos os países, categoria Produtividade.
- Q: E quem não usa a Store? → A: O repositório fica **público** e oferece o executável na página
  de versões, a instalação pelo uv e o ambiente de desenvolvimento.
- Q: Onde o app da Store guarda os dados? → A: Numa **pasta própria**, separada das outras formas
  e apagada ao desinstalar. A ADR 0016 previa as mesmas pastas, com uma permissão que a Microsoft
  destina a outros usos; ela será revista no plano.
- Q: Como proteger o que fica guardado? → A: Com a **proteção do próprio Windows**, sem senha nova,
  em **todas as formas de instalação** (um código só): o texto do OCR, o caminho dos PDFs e o
  histórico da janela. O cache antigo, legível, é apagado na atualização.
- Q: A pessoa escolhe se o texto lido fica guardado? → A: **Sim**, num aviso na primeira vez que
  liga a leitura de páginas escaneadas: "Guardar" ou "Não guardar".
- Q: Dá para prometer que nada é enviado pela internet? → A: **Não.** O Windows, a Store e o
  componente que desenha a janela enviam dados técnicos à Microsoft. A promessa é: **o SearchPDF
  não envia os documentos, as buscas nem os resultados**. O que for opcional nesse componente
  (verificação de endereços e relatórios de falha) fica desligado.
- Q: Qual o contato público? → A: `atendimento@dynamai.com.br`.
- Q: E o inglês? → A: Numa etapa seguinte. Esta versão é só em português.

### Session 2026-12-18 (teste técnico, branch `spike/014-msix`)

- Um pacote de teste foi instalado e removido no Windows 11: a janela, o comando `spdf`, o OCR do
  Windows e a busca com dois processos funcionaram.
- Sem uma pasta própria escolhida pelo programa, quem já usou outra forma de instalação teria os
  dados **misturados**, e eles **ficariam no computador** depois de desinstalar (FR-006, FR-007).
- A Store não aceita versão que comece com 0: a primeira versão publicada é a **1.0.0**.
- Uma vez em cinco, a janela ficou sem título e não fechou quando pedido. Não se repetiu, e a causa
  não é conhecida (SC-009).
- Q: E no terminal, antes da escolha? → A: **Pergunta uma vez**, como a janela. Num script, sem
  ninguém para responder, não guarda e avisa como escolher (FR-017).
- Q: Se os dados ficam criptografados, por que pedir permissão? → A: A criptografia impede que
  **outros** leiam; a permissão deixa **a pessoa** decidir se a cópia deve existir.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Instalar pela Store e usar (Priority: P1)

Uma pessoa que nunca ouviu falar do projeto encontra o SearchPDF na Microsoft Store, lê a página,
instala com um clique e faz a primeira busca. Ela não vê aviso de programa desconhecido, não precisa
de administrador e recebe as versões novas sem fazer nada.

**Why this priority**: É a razão da etapa: levar o SearchPDF a quem não conhece o autor nem o GitHub.

**Independent Test**: Num Windows sem o SearchPDF, instalar o pacote, abrir pelo menu Iniciar, buscar
um nome numa pasta de exemplo, usar o `spdf` no terminal, desinstalar e conferir o que sobrou.

**Acceptance Scenarios**:

1. **Given** um Windows sem o SearchPDF, **When** a pessoa instala pela Store, **Then** o SearchPDF
   aparece no menu Iniciar com o seu ícone e abre sem aviso de segurança.
2. **Given** o app instalado, **When** a pessoa abre um terminal novo e digita `spdf --version`,
   **Then** aparecem a versão e a forma de instalação "Microsoft Store".
3. **Given** o app instalado, **When** a pessoa faz a mesma busca na janela, no `spdf` da Store e no
   executável do GitHub, **Then** os PDFs e o relatório são os mesmos.
4. **Given** uma versão nova publicada, **When** a Store atualiza o app, **Then** as preferências, o
   histórico e o texto guardado continuam valendo.
5. **Given** o app usado por algum tempo, **When** a pessoa o desinstala, **Then** nenhum dado do app
   fica no computador, e os PDFs, listas e relatórios que ela gerou continuam onde estão.
6. **Given** uma pessoa que já usava o executável do GitHub, **When** ela instala pela Store,
   **Then** o app da Store começa com os dados dele, sem ler nem alterar os do executável.

---

### User Story 2 - Ter o que fica guardado protegido (Priority: P1)

Quem usa o SearchPDF com documentos de outras pessoas precisa confiar que ele não cria uma cópia
desprotegida deles. O texto lido, os caminhos e o histórico ficam protegidos, sem senha nova, e só a
conta do Windows que os criou consegue lê-los.

**Why this priority**: A Store exige proteger dados pessoais guardados, e a política de privacidade
só pode ser publicada quando isso for verdade.

**Independent Test**: Buscar um nome conhecido com a leitura de páginas escaneadas ligada, procurar
esse nome em todos os arquivos que o programa guardou e tentar usá-los em outra conta do Windows.

**Acceptance Scenarios**:

1. **Given** uma busca com páginas escaneadas, **When** alguém abre os arquivos guardados pelo
   SearchPDF, **Then** não encontra o texto das páginas, os nomes dos PDFs, as pastas nem os termos
   em forma legível.
2. **Given** o texto guardado, **When** a mesma pessoa repete a busca, **Then** ele é reaproveitado,
   sem pedir senha e sem ler as páginas de novo.
3. **Given** os arquivos copiados para outra conta ou outro computador, **When** alguém usa o
   SearchPDF com eles, **Then** o conteúdo não aparece; o programa os trata como inexistentes.
4. **Given** uma versão anterior com o texto legível, **When** a pessoa usa a versão nova pela
   primeira vez, **Then** os dados antigos legíveis são apagados, e o programa avisa uma vez que as
   páginas escaneadas serão lidas de novo.
5. **Given** que o Windows não consegue mais abrir os dados protegidos, **When** a pessoa faz uma
   busca, **Then** ela termina normalmente, lendo as páginas de novo.

---

### User Story 3 - Escolher se o texto lido fica guardado (Priority: P1)

Na primeira vez que liga a leitura de páginas escaneadas, a pessoa entende, em uma frase, que o texto
fica guardado no computador para acelerar as próximas buscas, e escolhe se quer isso. Ela pode mudar
de ideia depois.

**Why this priority**: O programa não sabe o que há em cada PDF. Se houver dados de saúde ou
financeiros, a Store exige permissão antes de guardar.

**Independent Test**: Com o programa recém-instalado, ligar a leitura de páginas escaneadas, escolher
"Não guardar", buscar e conferir que nada foi guardado; depois mudar a escolha nas Preferências.

**Acceptance Scenarios**:

1. **Given** a primeira busca com páginas escaneadas, **When** ela vai começar na janela, **Then** o
   aviso aparece antes de qualquer leitura, com "Guardar" e "Não guardar".
2. **Given** a escolha "Não guardar", **When** a busca termina, **Then** o resultado está completo e
   nenhum texto lido ficou guardado.
3. **Given** uma escolha feita, **When** a pessoa faz outras buscas, **Then** o aviso não volta.
4. **Given** texto já guardado, **When** a pessoa muda para "Não guardar" nas Preferências, **Then** o
   programa pergunta se deve apagar também o que já está guardado.
5. **Given** a escolha "Não guardar", **When** a pessoa tenta preparar uma pasta, **Then** o programa
   explica que preparar serve para guardar o texto e oferece mudar a escolha.
6. **Given** o aviso fechado sem resposta, **When** a pessoa volta à tela, **Then** a busca não
   começou e nada foi guardado.
7. **Given** uma pessoa que ainda não escolheu, **When** ela faz no terminal a primeira busca com
   páginas escaneadas, **Then** o programa pergunta uma vez, e a resposta vale também para a janela.
8. **Given** um script e nenhuma escolha feita, **When** ele busca com páginas escaneadas, **Then** a
   busca termina sem esperar resposta, nada é guardado e um aviso diz como escolher.

---

### User Story 4 - Saber o que acontece com os dados (Priority: P2)

Antes ou depois de instalar, a pessoa encontra uma política curta, em português, que diz o que fica
guardado, como apagar, o que a Microsoft pode receber e com quem falar.

**Why this priority**: É obrigatória para publicar e decide se a pessoa confia documentos ao programa.

**Independent Test**: Abrir a política pela página da Store e pela janela, e conferir cada afirmação
com o comportamento do programa.

**Acceptance Scenarios**:

1. **Given** a página da Store, **When** a pessoa procura a política, **Then** o link abre uma página
   pública, sem cadastro.
2. **Given** a janela aberta, **When** a pessoa vai às Preferências, **Then** encontra o link da
   política, que abre no navegador dela.
3. **Given** a política publicada, **When** cada afirmação é conferida, **Then** todas correspondem ao
   que a versão publicada faz.

---

### User Story 5 - Instalar pelo GitHub, sem a Store (Priority: P2)

Uma pessoa sem acesso à Store chega ao repositório, entende em poucos segundos qual forma serve para
ela e instala sem precisar de conta no GitHub.

**Why this priority**: Muitas empresas bloqueiam a Store, e o repositório é a vitrine do projeto.

**Independent Test**: Sem estar conectado ao GitHub, seguir só o README para instalar pelo executável
e, em outra máquina, pelo uv.

**Acceptance Scenarios**:

1. **Given** uma pessoa sem conta no GitHub, **When** ela segue o README, **Then** baixa o executável
   da página de versões, confere a impressão digital e instala.
2. **Given** o README, **When** a pessoa procura como instalar, **Then** vê primeiro a Store e o
   executável; o uv aparece para quem usa o terminal, e o desenvolvimento fica no guia de
   contribuição.
3. **Given** o botão do GitHub que baixa o código-fonte, **When** a pessoa lê as instruções, **Then**
   elas dizem que aquele arquivo não é o programa.

---

### User Story 6 - Publicar com segurança (Priority: P2)

O autor publica a primeira versão numa ordem que não expõe nada antes da hora: primeiro confere o que
vai a público, depois abre o repositório, envia o app só para si, testa e então libera para todos.

**Why this priority**: Abrir o repositório e tornar o app público são passos sem volta.

**Independent Test**: Seguir o roteiro de publicação do início ao fim, marcando cada conferência.

**Acceptance Scenarios**:

1. **Given** o repositório ainda privado, **When** o autor faz a varredura, **Then** todo o histórico
   é conferido em busca de senhas, documentos e dados pessoais de terceiros antes de ser aberto.
2. **Given** o app pronto, **When** é enviado pela primeira vez, **Then** só o autor consegue vê-lo e
   instalá-lo pela Store.
3. **Given** o teste pela Store aprovado, **When** o autor libera, **Then** qualquer pessoa encontra o
   app pela busca da Store.
4. **Given** uma recusa da Store, **When** o motivo chega, **Then** o app é ajustado e reenviado sem
   que as outras formas de instalação parem.

---

### Edge Cases

- **Duas formas instaladas:** o `spdf` do terminal pode ser o da Store ou o outro. O `spdf --version`
  diz qual está rodando, e o guia recomenda manter uma só.
- **Versão antiga e nova no mesmo computador** (por exemplo, uv antigo e executável novo): nenhuma
  quebra; a antiga pode voltar a guardar texto legível, e o guia avisa para atualizar as duas.
- **Atualização com outra busca em andamento:** se os dados antigos estiverem em uso, são apagados na
  próxima abertura, e nada novo é guardado em forma legível.
- **Disco cheio ou pasta bloqueada:** a busca continua sem guardar o texto, como hoje.
- **Chave perdida:** depois de uma senha redefinida por um administrador, os dados protegidos viram
  inexistentes; nenhuma mensagem técnica aparece.
- **Perfil do Windows com espaço ou acento no nome:** tudo funciona igual.
- **Windows sem o idioma português do OCR ou sem o componente da janela:** valem as mensagens atuais,
  sem citar "executável" para quem instalou pela Store.
- **Outros motores de leitura:** não vêm no app da Store, e a mensagem aponta para o guia.
- **PDF só na nuvem do OneDrive:** continua sendo baixado pelo Windows, com o aviso atual; a política
  explica.
- **Computador sem internet:** tudo funciona depois de instalado; só os links para páginas não abrem.
- **Registros:** os de erro podem ter nomes de arquivos e pastas. O registro completo, desligado por
  padrão, tem também o termo procurado. Ficam legíveis, porque servem para a pessoa ler e enviar.

## Requirements *(mandatory)*

### Functional Requirements

**App da Store**

- **FR-001**: O SearchPDF DEVE ser oferecido na Microsoft Store como app gratuito, em todos os países,
  com a janela no menu Iniciar.
- **FR-002**: O app da Store DEVE oferecer o comando `spdf` em qualquer terminal, com os mesmos
  subcomandos e opções das outras formas, inclusive o `spdf gui`.
- **FR-003**: Com as mesmas escolhas, o app da Store DEVE dar o mesmo resultado das outras formas.
- **FR-004**: O programa DEVE se identificar como "Microsoft Store" no `spdf --version` e nos
  registros de erro, e as mensagens NÃO DEVEM mandar quem instalou pela Store a passos de outra forma
  de instalação, salvo para os motores que só existem nelas.
- **FR-005**: Instalar, atualizar e usar NÃO DEVE exigir administrador, e a atualização DEVE manter as
  preferências, o histórico e o texto guardado.

**Lugar dos dados**

- **FR-006**: O app da Store DEVE guardar a configuração, o texto lido, o histórico, os registros e os
  dados internos da janela numa pasta só dele, **também quando já existirem dados de outra forma de
  instalação**, que ele NÃO DEVE ler nem alterar.
- **FR-007**: Desinstalar o app da Store DEVE apagar tudo o que ele guardou. Os resultados que a
  pessoa gerou (PDFs, listas e relatórios) NÃO DEVEM ser apagados.
- **FR-008**: As outras formas de instalação DEVEM continuar usando as pastas atuais.

**Proteção dos dados guardados (todas as formas de instalação)**

- **FR-009**: O texto lido das páginas, os caminhos e nomes dos PDFs ligados a ele e o histórico da
  janela (pastas e termos) NÃO DEVEM ficar legíveis no computador.
- **FR-010**: Só a conta do Windows que criou esses dados DEVE conseguir usá-los, sem senha nova e sem
  internet. Descobrir se um PDF está entre eles testando nomes NÃO DEVE ser possível com os arquivos
  copiados.
- **FR-011**: Dados que não puderem ser abertos DEVEM ser tratados como inexistentes: a busca
  continua, o resultado é completo e o texto é lido de novo.
- **FR-012**: Na primeira vez que a versão nova rodar, os dados antigos legíveis DEVEM ser apagados,
  sem deixar o conteúdo em arquivos auxiliares, e a pessoa DEVE ser avisada uma vez de que as páginas
  escaneadas serão lidas de novo.
- **FR-013**: Os registros de erro NÃO DEVEM conter o texto das páginas. O que eles e o registro
  completo podem conter DEVE estar na política e na explicação das Preferências.

**Escolha de guardar**

- **FR-014**: Antes da primeira leitura de páginas escaneadas, a janela DEVE explicar que o texto fica
  guardado e protegido no computador e oferecer "Guardar" e "Não guardar". Sem resposta, a leitura não
  começa.
- **FR-015**: Com "Não guardar", nenhum texto lido DEVE ser gravado, e o resultado da busca DEVE ser o
  mesmo.
- **FR-016**: A escolha DEVE valer para a janela e para o terminal, aparecer nas Preferências e no
  `spdf config`, e poder ser mudada a qualquer momento. Ao passar para "Não guardar" com texto já
  guardado, o programa DEVE oferecer apagá-lo.
- **FR-017**: No terminal, antes da primeira leitura de páginas escaneadas, o programa DEVE fazer a
  mesma pergunta, uma vez só. Quando não houver quem responda (script, saída redirecionada), ele NÃO
  DEVE esperar nem guardar: a busca segue, com o mesmo resultado, e um aviso diz como escolher.
- **FR-018**: Preparar uma pasta com "Não guardar" em vigor DEVE explicar o motivo de não ser possível
  e oferecer mudar a escolha.

**Privacidade**

- **FR-019**: O SearchPDF NÃO DEVE enviar documentos, termos, resultados nem estatísticas de uso a
  ninguém, inclusive ao autor.
- **FR-020**: Os envios opcionais do componente que desenha a janela (verificação de endereços e
  relatórios de falha) DEVEM ficar desligados, só para o SearchPDF, sem mudar nada no Windows nem em
  outros programas.
- **FR-021**: A política de privacidade DEVE estar num endereço público e fixo, em português, com a
  data e o contato, ligada à página da Store, às Preferências da janela e ao README. Os links DEVEM
  abrir no navegador da pessoa.
- **FR-022**: Nenhum texto do projeto (janela, Store, política, README, guias) DEVE prometer que "nada
  é enviado pela internet"; a promessa é a do FR-019.
- **FR-023**: A política DEVE ser publicada só quando cada afirmação dela for verdadeira, e revista a
  cada versão que mude o que é guardado ou enviado.

**Página da Store e repositório**

- **FR-024**: A página da Store DEVE usar os textos aprovados em
  [textos/pagina-da-loja.md](textos/pagina-da-loja.md) e pelo menos cinco imagens, feitas só com
  documentos fictícios.
- **FR-025**: O repositório DEVE oferecer, sem conta no GitHub, o executável com a impressão digital
  na página de versões e a instalação pelo uv.
- **FR-026**: O README DEVE apresentar primeiro a Store e o executável, explicar a diferença entre o
  executável e o código-fonte e usar o nome "SearchPDF".
- **FR-027**: Os guias DEVEM dizer, para cada forma de instalação, como instalar, atualizar, remover e
  onde ficam os dados.

**Publicação**

- **FR-028**: Antes de abrir o repositório, todo o histórico DEVE ser conferido em busca de senhas,
  documentos reais e dados pessoais de terceiros. O e-mail do autor nos commits é aceito.
- **FR-029**: A primeira versão pública DEVE ser a 1.0.0, a mesma na Store e no repositório.
- **FR-030**: O primeiro envio à Store DEVE ser visível só para o autor; a liberação para todos vem
  depois do teste com o app instalado por ela.
- **FR-031**: DEVE existir um roteiro de publicação que separe o que é automático do que só o autor
  faz (criar a conta, reservar o nome, responder à classificação etária, enviar e liberar), para
  servir também às próximas versões.

### Key Entities *(include if feature involves data)*

- **Forma de instalação**: Store, executável, uv ou desenvolvimento. Define a pasta dos dados, os
  motores disponíveis e como atualizar e remover.
- **Texto guardado**: o texto lido de cada página escaneada, ligado a um PDF, uma página e um motor.
  Protegido; pode ser apagado, e o programa funciona sem ele.
- **Histórico da janela**: as últimas pastas e os últimos termos. Protegido e apagável.
- **Escolha de guardar**: guardar, não guardar ou ainda não escolhido. Uma só para a janela e o
  terminal de cada forma de instalação.
- **Registros**: erros e, se ligado, o registro completo. Legíveis, limitados em número e em dias.
- **Política de privacidade**: texto público com data, versão e contato.
- **Página da Store**: textos, imagens, categoria e contato que a pessoa vê antes de instalar.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Uma pessoa que nunca viu o programa vai da página da Store à primeira busca terminada em
  **até 3 minutos**, sem ajuda, com uma pasta de exemplo pequena.
- **SC-002**: Depois de buscas com nomes conhecidos, uma procura por esses nomes, pelos nomes dos PDFs
  e pelas pastas em tudo o que o programa guarda (fora os registros) encontra **zero** ocorrências, em
  todas as formas de instalação.
- **SC-003**: Com os arquivos copiados para outra conta do Windows, **nenhum** texto é recuperado.
- **SC-004**: Depois de desinstalar o app da Store, sobram **zero** arquivos dele no perfil, também
  quando já havia dados de outra forma; os dela ficam **idênticos**.
- **SC-005**: Com a proteção, repetir uma busca com 10 mil páginas já lidas demora **no máximo 2 s a
  mais** do que antes.
- **SC-006**: A mesma busca nas formas Store, executável e uv gera **os mesmos PDFs e o mesmo
  relatório**.
- **SC-007**: Com "Não guardar", **zero** páginas ficam guardadas, e o resultado é o mesmo de
  "Guardar".
- **SC-008**: **100%** das afirmações da política têm uma conferência registrada na versão publicada.
- **SC-009**: Em 50 aberturas seguidas do app instalado, a janela abre com título e fecha quando
  pedido nas **50**.
- **SC-010**: O app é **aprovado pela Store** e instalado por ela num computador que nunca teve o
  SearchPDF.
- **SC-011**: Uma pessoa sem conta no GitHub instala o executável seguindo só o README.

## Assumptions

- **Público:** pessoas que leem português, no Windows 10 ou 11 de 64 bits. O Windows 10 ainda não foi
  testado com o pacote; se não servir, a página da Store diz o mínimo aceito.
- **Custo:** a conta individual na Store é gratuita e aceita o Brasil. A taxa zero está na
  documentação da Microsoft; o país só se confirma no cadastro.
- **Enquadramento:** o app é um projeto pessoal, sem venda. Se virar negócio, será preciso outra
  conta, porque a individual não pode ser convertida.
- **Nome:** "SearchPDF" está livre na Store. Só a reserva confirma, e ela vence em três meses sem uso;
  por isso é feita quando o pacote estiver pronto.
- **O que só o autor faz:** cadastro com documento e selfie, aceite de contratos, envio e liberação.
- **Dados do executável para a Store:** não são levados de uma forma para a outra nesta etapa.
- **Limite da proteção:** ela não cobre um programa malicioso rodando na mesma conta nem um
  computador desbloqueado; os PDFs originais não são protegidos pelo SearchPDF.
- **Dados técnicos obrigatórios** do Windows e do componente da janela não podem ser desligados pelo
  programa; a política os declara.
- **Arquivos antigos apagados** podem ser recuperados por ferramentas especializadas, como qualquer
  arquivo apagado do Windows.
- **A política não é parecer jurídico.**

**Fora desta etapa**: inglês; assinatura digital do executável; PyPI e winget; versão paga; envio de
estatísticas ou de erros ao autor; app para ARM; outros motores de leitura no app da Store.
