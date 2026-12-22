# Publicação do SearchPDF

Roteiro de quem mantém o SearchPDF para publicar uma versão na Microsoft Store e na página de
versões do GitHub. A [parte 1](#parte-1-a-primeira-publicação-100) é a primeira publicação, que só
acontece uma vez. A [parte 2](#parte-2-as-próximas-versões) é o que se repete em cada versão nova.

- **Automático** é o que os scripts e os testes fazem sozinhos.
- **Autor** é o que só o mantenedor faz: ninguém aceita contratos, envia ou libera por ele.

Os passos técnicos de uma versão (testes, tag e pacotes) estão no
[CONTRIBUTING.md](../CONTRIBUTING.md#roteiro-de-uma-versão). Aqui fica o que acontece no Partner
Center e no GitHub. Os nomes das telas do Partner Center estão em inglês, como ele mostra; a
Microsoft muda essas telas de tempos em tempos, e a referência é a
[documentação de publicação](https://learn.microsoft.com/windows/apps/publish/).

## Parte 1. A primeira publicação (1.0.0)

| # | Passo | Quem | Volta atrás? |
|---|---|---|---|
| 1 | Suíte, pacote de teste e quickstart aprovados | automático e autor | sim |
| 2 | Varredura do histórico | autor, com as ferramentas | sim |
| 3 | Conta no Partner Center | autor | **o tipo e o país não mudam** |
| 4 | Reserva do nome e `identity.toml` preenchido | autor | a reserva vence em 3 meses |
| 5 | Merge na `main` e tag `v1.0.0` | autor | — |
| 6 | Repositório público | autor | **na prática, não** |
| 7 | GitHub Pages com a política | autor | sim |
| 8 | Pacote da Store e envio para o público **privado** | autor | sim |
| 9 | Teste do app instalado pela Store | autor | sim |
| 10 | Página de versões com o `.zip` e o `.sha256` | autor | sim |
| 11 | Público geral | autor | **não volta a privado** |
| 12 | Link da Store no README e no guia | autor | sim |

**Por que nesta ordem:**
- A conta e a reserva vêm antes da tag, porque o `identity.toml` faz parte do código da versão.
- A política (7) vem antes do envio (8), que pede o endereço dela.
- O `.zip` (10) só sai depois do teste pela Store, para as duas formas nascerem com a mesma versão.

**Se o teste privado pedir uma correção:** a tag publicada não é refeita. A correção sai como
1.0.1, e essa passa a ser a primeira versão aberta ao público, nas duas formas.

### 1. Conferências

**Automático**, com o resultado conferido pelo autor:

```powershell
uv run pytest                                  # a suíte
uv run pytest -m ui                            # a janela, no Edge
uv run pytest -m packaging                     # executável e pacote de teste (modo de desenvolvedor)
uv run lint-imports
uv run python scripts/audit_deps.py
uv run python scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md
uv run python scripts/licenses.py --tools
```

O [quickstart](../specs/014-microsoft-store/quickstart.md) está registrado em
[validation.md](../specs/014-microsoft-store/checklists/validation.md). Itens só do autor:
- testar no Windows 10;
- abrir os dados em outra conta do Windows;
- buscar com a rede desligada;
- conferir os links no navegador;
- olhar o ícone no menu Iniciar.

### 2. Varredura do histórico

Feita em 2026-12-22, sem nenhum achado real:
[varredura.md](../specs/014-microsoft-store/checklists/varredura.md).
- Se entrarem commits novos antes do passo 6, repita o gitleaks, como diz a seção "Como repetir".
- Confira no próprio GitHub o que a varredura não alcança: pull requests, issues, Releases, Actions e
  branches que só existem lá.

### 3. Conta no Partner Center

1. Em [partner.microsoft.com](https://partner.microsoft.com/dashboard), entre com a **conta
   Microsoft pessoal** que vai ficar dona do app.
2. Escolha conta **individual**. Ela é gratuita e pede documento com foto e selfie.
   - O tipo e o país não mudam depois.
   - Uma conta individual não vira conta de empresa: se o SearchPDF virar negócio, será outra conta,
     e o app não passa de uma para a outra.
3. Nome do editor (*publisher display name*): **Luan Velloza**. É o nome que a Store mostra.
4. O e-mail de contato da conta recebe os avisos da certificação. Acompanhe esse e-mail.

Depois da conta criada, confira a afirmação 17 da
[tabela da política](../specs/014-microsoft-store/checklists/politica.md): a Store mostra ao
desenvolvedor estatísticas de uso e de falhas.

### 4. Reserva do nome

1. **Apps and games → New product → MSIX or PWA app** e reserve **SearchPDF**.
2. A reserva **vence em três meses** sem publicação. Os passos 5 a 8 precisam caber nesse prazo.
3. Em **Product management → Product identity**, copie os três valores para
   [`packaging/msix/identity.toml`](../packaging/msix/identity.toml), exatamente como aparecem:

   | No Partner Center | No `identity.toml` |
   |---|---|
   | Package/Identity/Name | `name` |
   | Package/Identity/Publisher | `publisher` (começa com `CN=`) |
   | Package/Properties/PublisherDisplayName | `publisher_display_name` |

   Os três valores são públicos, não são segredo.
4. Commit: `build(msix): fill the Partner Center identity`.

### 5. Merge e tag

1. Tire o aviso de rascunho da política e ponha a data nela, **nos dois arquivos**:
   - [`docs/privacidade.md`](privacidade.md);
   - [`specs/014-microsoft-store/textos/politica-de-privacidade.md`](../specs/014-microsoft-store/textos/politica-de-privacidade.md).

   O teste confere que o site publica o texto aprovado, sem diferença.
2. Ponha a mesma data na entrada 1.0.0 do [CHANGELOG.md](../CHANGELOG.md).
3. Merge da `feat/014-microsoft-store` na `main`, tag `v1.0.0` e envio ao GitHub (`git push` da
   `main` e da tag).

### 6. Repositório público

1. Antes, confira no GitHub os itens do passo 2.
2. **Settings → General → Danger Zone → Change repository visibility → Public.**
3. Ligue **Settings → Code security → Dependabot alerts**, sem PRs automáticos (veja o
   CONTRIBUTING).

Tornar privado de novo é possível, mas não desfaz as cópias, os forks e o que já foi indexado.

### 7. GitHub Pages

1. **Settings → Pages → Build and deployment → Deploy from a branch → `main` / `docs`.**
2. Espere a primeira publicação e abra numa janela anônima, sem estar conectado ao GitHub:
   - `https://luanvelloza.github.io/SearchPDF/privacidade`: a política, com data e sem o aviso de
     rascunho;
   - `https://luanvelloza.github.io/SearchPDF/`: a página inicial, com o link da política e o do
     repositório.
3. Só a política e a página inicial entram no site; o [`_config.yml`](_config.yml) deixa o resto
   de fora. **Todo arquivo novo em `docs/` precisa entrar no `exclude` dele**, e o teste
   `test_the_site_publishes_only_the_policy` avisa se faltar.

### 8. Pacote da Store e envio privado

**O pacote:**

```powershell
git switch --detach v1.0.0
uv run python scripts/build_msix.py --store     # dist\SearchPDF-1.0.0-x64.msix e o .sha256
```

O `--store` recusa:
- árvore com mudanças;
- commit sem a tag da versão;
- versão 0.x;
- identidade vazia ou a de teste.

**O kit de certificação:** abra o **Windows App Certification Kit**, que vem com o Windows SDK
(`appcertui.exe`). Escolha validar um pacote de app e aponte para o `.msix` de `dist\`. Tudo
precisa passar. Guarde o relatório fora do repositório.

**O envio:** no produto SearchPDF, **Start your submission**. Seções:

| Seção | O que preencher |
|---|---|
| **Pricing and availability** | **Markets:** todos. **Audience: Private audience**, com um grupo que tenha só o e-mail da sua conta Microsoft pessoal (contas de trabalho ou escola não servem). **Discoverability:** o padrão. **Schedule:** assim que possível. **Price:** Free |
| **Properties** | **Category:** Productivity. **Privacy policy URL:** `https://luanvelloza.github.io/SearchPDF/privacidade`. **Website:** `https://github.com/luanvelloza/SearchPDF`. **Support contact:** `atendimento@dynamai.com.br`. **System requirements:** os requisitos da [página da Store](../specs/014-microsoft-store/textos/pagina-da-loja.md#cadastro). Marque só as declarações que forem verdade |
| **Age ratings** | O questionário da IARC, com as [respostas sugeridas](#respostas-sugeridas-para-a-classificação-etária) |
| **Packages** | O `dist\SearchPDF-1.0.0-x64.msix`. Família: Windows 10/11 Desktop |
| **Store listings** | Idioma **Português (Brasil)**. Textos de [pagina-da-loja.md](../specs/014-microsoft-store/textos/pagina-da-loja.md): descrição (texto puro), recursos, palavras de busca. **Imagens:** pelo menos uma (PNG, 1366 × 768 ou maior); o plano são as cinco da página, só com documentos fictícios. **Logo:** `packaging/icon/StoreListing-300x300.png` |
| **Submission options** | **Publishing:** publicar assim que for certificado. **Restricted capabilities:** a justificativa do `runFullTrust`, abaixo. **Notes for certification:** o texto abaixo |

**Justificativa do `runFullTrust`** (em inglês, como os revisores leem):

> SearchPDF is a Win32 desktop app packaged as MSIX. It reads PDF files from folders chosen by the
> user, writes the results to a folder chosen by the user and offers a command-line tool through an
> execution alias.

**Notas para a certificação:**

> No account or sign-in is needed. To test, open SearchPDF from Start, choose any folder with PDF
> files, type a word that appears in them and select Search. The command-line tool is available as
> "spdf" in a new terminal. The interface is in Brazilian Portuguese.

Depois do envio vem a certificação. Ela costuma levar de algumas horas a poucos dias úteis. Os
avisos chegam por e-mail e aparecem no Partner Center.

### Respostas sugeridas para a classificação etária

A Store usa o questionário da IARC. As perguntas exatas dependem da categoria escolhida na
primeira. O que vale para o SearchPDF 1.0.0:

| Tema da pergunta | Resposta | Por quê |
|---|---|---|
| Tipo de app | Utilitário ou produtividade, não é jogo | Procura texto em PDFs e extrai páginas |
| Violência, medo, sexo, nudez, linguagem, drogas, álcool, tabaco, humor grosseiro, discriminação | Não | O app não tem conteúdo próprio; mostra só os PDFs da própria pessoa |
| Jogos de azar ou simulação de apostas | Não | — |
| Pessoas conversam ou trocam conteúdo entre si | Não | Não há conta, chat nem compartilhamento |
| Compartilha a localização | Não | O app não lê a localização |
| Compras dentro do app | Não | Gratuito, sem compras nem anúncios |
| Acesso livre à internet (navegador ou busca na web) | Não | O app não navega. Só pede ao Windows que abra dois endereços fixos (a política e o repositório) no navegador da pessoa |
| Coleta dados pessoais e os compartilha com terceiros | Não | O app não envia os documentos, as buscas nem os resultados a ninguém; veja a [política](privacidade.md) |

Resultado esperado: classificação livre (L no Brasil). O nome do editor e o e-mail da conta são
informados à IARC. Se o resultado vier diferente, confira a resposta que mudou antes de aceitar.

### 9. Teste pelo app da Store

1. Quando certificado, o Partner Center mostra o link da Store. Ele só funciona para o grupo do
   público privado, com a mesma conta Microsoft entrando na Store.
2. Instale num computador que nunca teve o SearchPDF. Repita o
   [quickstart](../specs/014-microsoft-store/quickstart.md), itens 6 a 10, e registre em
   [validation.md](../specs/014-microsoft-store/checklists/validation.md).
3. Se algo falhar, a correção sai como 1.0.1 (veja o começo desta parte).

### 10. Página de versões do GitHub

```powershell
git switch --detach v1.0.0
uv run python scripts/build_exe.py      # dist\spdf-1.0.0-windows-x64.zip e o .sha256
```

1. **Releases → Draft a new release**, com a tag `v1.0.0` e o título `SearchPDF 1.0.0`.
2. O texto é a entrada do CHANGELOG. Anexe o `.zip` e o `.sha256`.
3. Peça a alguém sem conta no GitHub que instale seguindo só o README (SC-011).

### 11. Público geral

1. No produto, **Update** (uma submissão nova, que copia a anterior).
2. Em **Pricing and availability**, troque **Audience** para **Public audience**. O resto, igual; o
   pacote não precisa mudar.
3. Envie. **Depois de público, o app não volta a privado.**

### 12. Link da Store

Com o app no ar:
- copie o link da Store, em **Product identity**, para o [README](../README.md) e o
  [guia de instalação](INSTALACAO.md), no lugar do "em breve";
- marque a 014 como concluída no [ROADMAP](ROADMAP.md).

## Parte 2. As próximas versões

### O número da versão

Segue o [versionamento do CONTRIBUTING](../CONTRIBUTING.md#versionamento):
- **PATCH** (1.0.1): correções;
- **MINOR** (1.1.0): funcionalidade nova compatível;
- **MAJOR** (2.0.0): mudança incompatível.

A mesma versão vale para a Store (`X.Y.Z.0`), o executável e a instalação pelo Python. A Store
entrega sempre o pacote de versão mais alta: **um pacote novo só chega a quem já instalou se a
versão dele for maior que a anterior**.

### O roteiro de cada versão

| # | Passo | Quem |
|---|---|---|
| 1 | Dependências, conferências, versão, CHANGELOG, merge e tag: [CONTRIBUTING, passos 1 a 3](../CONTRIBUTING.md#roteiro-de-uma-versão) | automático e autor |
| 2 | Se a versão muda o que é guardado ou enviado: a política nova publicada antes (passo 4) | autor |
| 3 | `build_msix.py --store` e o kit de certificação, como no [passo 8](#8-pacote-da-store-e-envio-privado) | automático e autor |
| 4 | Submissão de atualização no Partner Center (abaixo) | autor |
| 5 | Certificado: publicar na Store e criar a Release com o `.zip` no mesmo dia | autor |
| 6 | Versão nas linhas de instalação do README e do guia: [CONTRIBUTING, passo 5](../CONTRIBUTING.md#roteiro-de-uma-versão) | autor |

**A submissão de atualização:** no produto, **Update**. A submissão nova copia a anterior; mude só o
que mudou.

| Seção | Em cada versão |
|---|---|
| **Packages** | Troque o pacote anterior pelo novo. Opcional: **liberar aos poucos**, para uma porcentagem das pessoas, que pode subir ou parar a qualquer momento. Útil numa mudança grande. **Não use a "atualização obrigatória"**: ela exige que o app use as funções de atualização da Store, e o SearchPDF não usa |
| **Store listings** | **What's new in this version**: o resumo da entrada do CHANGELOG, em texto puro. Imagens novas só se a janela mudou |
| **Properties** | O mesmo endereço da política. Se a política mudou, a versão nova dela já precisa estar no site |
| **Age ratings** | Vale a anterior. Refaça o questionário só se a versão muda alguma resposta (por exemplo, se o app passar a acessar a internet). A IARC às vezes pede para responder de novo; responda com a tabela da parte 1 |
| **Submission options** | Escolha **não publicar até eu clicar em Publish now**: assim a Store e a Release saem no mesmo dia. A justificativa do `runFullTrust` não é pedida de novo, a não ser que o pacote declare outra capacidade |

### Como as pessoas recebem a versão nova

| Forma | Como |
|---|---|
| Store | Sozinha, com a atualização automática da Store ligada (o padrão). Na hora: **Biblioteca → Obter atualizações** |
| Executável | Baixa o `.zip` novo e roda o `instalar.cmd`, que troca a versão anterior |
| Pelo Python | O mesmo comando de instalação, com a versão nova e `--force` |

O [guia de instalação](INSTALACAO.md) explica cada uma. Os dados guardados continuam valendo. Se uma
versão mudar o formato deles, ela precisa ler o formato anterior ou apagar e avisar, como a 1.0.0
fez com o texto antigo do OCR.

### Correção urgente

- Sai como PATCH, pelo mesmo roteiro. A certificação ainda leva de horas a dias.
- Num problema grave, **Make app unavailable**, na visão geral do produto, tira o app da Store em
  poucas horas, e ninguém novo consegue instalar. **Make app available** desfaz.
- A documentação da Microsoft não garante o que acontece com quem já instalou. Avise na página de
  versões do GitHub.

### O que acompanhar entre as versões

- **O e-mail da conta do Partner Center:** avisos de certificação, mudanças de regras e pedidos da
  IARC.
- **As exceções de segurança** em [`packaging/audit-exceptions.toml`](../packaging/audit-exceptions.toml):
  depois da data de revisão, a verificação volta a falhar até alguém decidir de novo.
