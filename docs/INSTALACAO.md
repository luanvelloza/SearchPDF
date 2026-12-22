# Guia de instalação do SearchPDF

Este guia explica como instalar, atualizar e remover o SearchPDF no Windows 10 ou 11, e onde ficam
os dados que ele guarda. O SearchPDF tem uma janela e o comando `spdf`, para quem usa o terminal.

## 1. Qual forma escolher

| Forma | Para quem | O que traz |
|---|---|---|
| **Microsoft Store** | Quem quer instalar com um clique e receber as atualizações automaticamente | A janela, o comando `spdf` e o motor de OCR do Windows. **Em breve** |
| **Executável** | Quem não pode ou não quer usar a Store | A janela, o comando `spdf` e o motor de OCR do Windows. Sem Python e sem administrador |
| **Pelo Python** | Quem já usa Python ou quer outros motores de OCR | O comando `spdf`, os motores que você escolher e, se quiser, a janela |

As três formas usam os mesmos comandos e dão os mesmos resultados. Use **uma forma só** no mesmo
computador, para não ficar em dúvida sobre qual está rodando (seção 7).

> **O botão "Code → Download ZIP" do GitHub não é o programa.** Ele baixa o código-fonte, para quem
> quer estudar ou desenvolver o SearchPDF. O programa pronto é o executável da seção 3.

## 2. Microsoft Store

O app da Store ainda não foi publicado. Quando for, este trecho vale.

### Instalar

Abra a **Microsoft Store**, procure **SearchPDF** e clique em **Obter**. Depois, o SearchPDF aparece
no menu Iniciar.

O comando `spdf` também funciona no terminal: abra um terminal **novo** e digite `spdf --version`. A
resposta é `spdf 1.0.0 (Microsoft Store)`.

### Atualizar

A Store atualiza sozinha. Para atualizar na hora: Microsoft Store → **Biblioteca** → **Obter
atualizações**. As preferências e o texto guardado continuam valendo.

### Remover

Clique com o botão direito no SearchPDF, no menu Iniciar, e escolha **Desinstalar** (ou
Configurações → Aplicativos → Aplicativos instalados → SearchPDF → Desinstalar).

O Windows apaga junto **tudo o que o SearchPDF guardou**: preferências, texto guardado, histórico e
registros. Os PDFs que você extraiu e as listas que você salvou continuam onde estão.

## 3. Executável

### Onde buscar

Na [página de versões do SearchPDF](https://github.com/luanvelloza/SearchPDF/releases), na versão
mais recente, baixe os dois arquivos para a mesma pasta:

- `spdf-1.0.0-windows-x64.zip`: o programa;
- `spdf-1.0.0-windows-x64.zip.sha256`: a impressão digital dele.

Não é preciso ter conta no GitHub.

### Instalar

1. **Confira o pacote.** Num terminal (PowerShell), na pasta dos arquivos:

   ```powershell
   Get-FileHash .\spdf-1.0.0-windows-x64.zip
   Get-Content .\spdf-1.0.0-windows-x64.zip.sha256
   ```

   O `Hash` da primeira linha deve ser igual ao começo da segunda (maiúsculas e minúsculas não
   importam). Se for diferente, não use o pacote: baixe de novo da página de versões.
2. **Desbloqueie.** Botão direito no `.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
   Isso evita o aviso do Windows em cada arquivo.
3. **Instale.** Descompacte o `.zip` e dê clique duplo em `instalar.cmd`. Ele copia o programa
   para `%LOCALAPPDATA%\Programs\spdf` e acrescenta essa pasta ao PATH do seu usuário. A janela
   fica aberta até você apertar uma tecla.
4. **Confira.** Abra um terminal **novo** e digite:

   ```powershell
   spdf --version
   ```

   A resposta é `spdf 1.0.0 (executável)`.
5. **Abra a janela**, se preferir não usar o terminal: aperte a tecla **Windows + R**, digite
   `spdf-gui` e aperte **Enter** (no terminal, `spdf gui`). Para ter um ícone na área de trabalho,
   abra a pasta `%LOCALAPPDATA%\Programs\spdf`, clique com o botão direito no `spdf-gui.exe` e
   escolha **Enviar para** → **Área de trabalho (criar atalho)**.
6. A pasta descompactada e o `.zip` podem ser apagados.

### Atualizar

Faça os mesmos passos com o pacote da versão nova: o `instalar.cmd` troca a versão anterior e
diz qual era. Feche antes a janela do SearchPDF e os terminais que estiverem usando o `spdf`. Se
algum estiver aberto, o `instalar.cmd` avisa e não muda nada. As preferências e o texto guardado
continuam valendo.

### Remover

Dê clique duplo em `remover.cmd` (o de qualquer versão serve). Ele tira o `spdf` do PATH e apaga
`%LOCALAPPDATA%\Programs\spdf`. Os dados que o SearchPDF guardou ficam no seu perfil: para apagá-los,
veja a seção 5.

### Aviso do Windows

O executável ainda não tem assinatura digital. Se você pulou o passo 2, o Windows pode mostrar "O
Windows protegeu o computador". Nesse caso, confira o hash (passo 1) e só então clique em **Mais
informações** → **Executar assim mesmo**.

### Antivírus

Alguns antivírus desconfiam de programas sem assinatura. Se o seu bloquear um arquivo:
- confira o hash (passo 1);
- se o hash bater, fale com o suporte de TI antes de liberar o arquivo no antivírus;
- não desative o antivírus.

### O que o executável muda no computador

- **A pasta do programa:** `%LOCALAPPDATA%\Programs\spdf`.
- **O PATH do seu usuário:** uma entrada, essa pasta. O PATH do sistema não é tocado, e as outras
  entradas ficam como estavam.

O programa não grava nada na pasta temporária do Windows.

## 4. Pelo Python

O `spdf` é instalado pelo **uv**, um programa que instala ferramentas feitas em Python. O uv
também instala o Python 3.14 se ele faltar: você não precisa instalar o Python antes.

**Versão testada:** Python 3.14.

### Obter o uv e o Git (uma vez)

Num terminal (PowerShell):

```powershell
winget install --id=astral-sh.uv -e
winget install --id=Git.Git -e
```

O Git é usado pelo uv para baixar o SearchPDF do GitHub; não é preciso ter conta. Feche e abra o
terminal depois de instalar.

### Instalar

```powershell
uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v1.0.0"
```

Depois, **abra um terminal novo** e confira:

```powershell
spdf --version
```

A resposta é `spdf 1.0.0`.

O trecho `@v1.0.0` é a versão. Use sempre a mais recente, que aparece na
[página de versões](https://github.com/luanvelloza/SearchPDF/releases).

### Escolher os motores de OCR

O texto entre colchetes escolhe os motores (seção 6):

| Comando com | Motores |
|---|---|
| `spdf[windows-ocr]` | O do Windows (recomendado) |
| `spdf[rapidocr]` | O RapidOCR |
| `spdf[ocr]` | Os dois |
| `spdf` | Nenhum (só PDFs com texto) |

Para trocar de motores depois, rode o comando de instalar de novo, com o extra novo e `--force`.

### A janela do SearchPDF

A janela é opcional. Acrescente `gui` aos extras:

```powershell
uv tool install --force --python 3.14 "spdf[windows-ocr,gui] @ git+https://github.com/luanvelloza/SearchPDF.git@v1.0.0"
```

Depois, `spdf gui` abre a janela (ou **Windows + R**, `spdf-gui`). Sem o extra, o `spdf gui` explica
como instalar, e o resto do `spdf` funciona igual.

A janela usa o **Microsoft Edge WebView2 Runtime**, que já vem no Windows 11 e nas atualizações do
Windows 10. Se faltar, ela avisa ao abrir e diz onde baixar, no site da Microsoft.

### Atualizar

O mesmo comando, com a versão nova e `--force`:

```powershell
uv tool install --force --python 3.14 "spdf[windows-ocr,gui] @ git+https://github.com/luanvelloza/SearchPDF.git@v1.0.0"
```

As preferências e o texto guardado continuam valendo.

### Se o terminal não reconhecer `spdf`

O uv instala o `spdf` em `%USERPROFILE%\.local\bin`. Se essa pasta não estiver no PATH, o uv
avisa na instalação. Corrija com:

```powershell
uv tool update-shell
```

Depois, abra um terminal novo.

### Remover

```powershell
uv tool uninstall spdf
```

Os dados que o SearchPDF guardou ficam no seu perfil: para apagá-los, veja a seção 5.

## 5. Onde ficam os seus dados

O SearchPDF guarda três coisas no seu computador. Nada fica na pasta do programa nem na pasta dos
seus PDFs.

| O quê | Conteúdo | Protegido |
|---|---|---|
| Preferências (`config.toml`) | O que você escolheu nas Preferências ou com `spdf config`. Sem dados pessoais | Não precisa |
| Texto guardado (`ocr-texto.sqlite3`) | O texto lido das páginas escaneadas, se você permitir, e de quais PDFs ele veio | **Criptografado** |
| Dados da janela (pasta `janela`) | O tema; as últimas pastas e os últimos termos procurados; os registros técnicos | As pastas e os termos, sim (**criptografados**); o tema e os registros, não |

"Criptografado" quer dizer que só a sua conta do Windows, neste computador, consegue ler. Se a senha
da conta for redefinida por um administrador, o texto guardado deixa de abrir e as páginas são lidas
de novo quando for preciso, sem mensagem de erro. Os registros técnicos não são criptografados, para
você poder ler o que há neles: os de erro podem ter nomes de arquivos e pastas, e o registro completo
(só se você ligar) tem também o que você procurou. Ficam no máximo 30 dias.

### Onde, em cada forma

| Forma | Preferências | Texto guardado e dados da janela |
|---|---|---|
| **Microsoft Store** | Na pasta do app: `%LOCALAPPDATA%\Packages\` (a pasta do SearchPDF) `\LocalState\spdf` | A mesma pasta |
| **Executável** e **pelo Python** | `%APPDATA%\spdf` | `%LOCALAPPDATA%\spdf` |

O executável e a instalação pelo Python usam as **mesmas pastas**: se você trocar um pelo outro, as
preferências e o texto guardado continuam valendo. O app da Store tem as **suas**, separadas.

Para ver onde está o texto guardado e quanto ele ocupa: `spdf ocr`. Para abrir uma pasta, cole o
caminho (por exemplo, `%LOCALAPPDATA%\spdf`) na barra de endereço do Explorador de Arquivos.

### Apagar

Pela janela, a qualquer momento:
- **Páginas escaneadas** → apagar o texto guardado;
- **Preferências** → "Apagar histórico" e "Apagar registros".

Pelo terminal: `spdf ocr clear` (texto guardado) e `spdf config reset --all` (preferências).

Ao remover:
- **Microsoft Store:** o Windows apaga tudo junto (seção 2).
- **Executável e pelo Python:** os dados ficam. Depois de remover, apague as pastas
  `%LOCALAPPDATA%\spdf` e `%APPDATA%\spdf`.

### Dados de versões anteriores à 1.0.0

As versões até a 0.11.0 guardavam o texto lido (`ocr-cache.sqlite3`) e o histórico da janela
(`historico.json`) sem criptografia. Ao abrir pela primeira vez, a 1.0.0 apaga o texto antigo, avisa
uma vez e converte o histórico para a forma criptografada. As páginas escaneadas são lidas de novo
quando forem necessárias.

## 6. Motores de OCR

O OCR lê páginas escaneadas (imagens). Ele só é usado quando você pede (`--ocr`, ou "Incluir páginas
escaneadas" na janela).

| Motor | Tamanho | Observação |
|---|---|---|
| `windows` (padrão) | ~2 MB | Usa o OCR do próprio Windows. Precisa do idioma Português instalado no Windows, o que é normal num Windows em português |
| `rapidocr` | ~287 MB | Alternativa para escaneados difíceis |

**Microsoft Store e executável:** trazem só o motor `windows`. Para usar o `rapidocr` ou outros
motores, instale pelo Python (seção 4), com o extra do motor. Nessas formas, o `spdf ocr` lembra
disso numa linha no fim, e pedir um motor que não está instalado dá uma mensagem que aponta para esta
seção.

**Pelo Python:** os motores são escolhidos no comando de instalação (seção 4, "Escolher os motores
de OCR").

Para ver quais motores estão instalados e prontos:

```powershell
spdf ocr
```

Se um motor não estiver pronto, o `spdf ocr` diz o que falta.

## 7. Duas formas ou duas versões no mesmo computador

### Qual `spdf` está rodando

```powershell
spdf --version        # a versão e a forma: "(Microsoft Store)", "(executável)" ou nada (Python)
Get-Command spdf      # a pasta de onde o spdf foi chamado
```

| Pasta mostrada | Forma |
|---|---|
| `...\AppData\Local\Microsoft\WindowsApps\spdf.exe` | Microsoft Store |
| `...\AppData\Local\Programs\spdf\spdf.exe` | Executável |
| `...\.local\bin\spdf.exe` | Pelo Python (uv) |
| `...\.venv\Scripts\spdf.exe` | Ambiente de desenvolvimento |

### Duas formas instaladas

Funciona, mas confunde: o terminal usa a que vem primeiro no PATH, e o app da Store tem preferências
e texto guardado separados dos das outras formas (seção 5). Por exemplo, o texto lido pela janela da
Store não é aproveitado pelo `spdf` do executável. **Recomendação: mantenha uma forma só.**

### Uma versão antiga e uma nova

Por exemplo, a instalação pelo Python ainda na 0.11.0 e o executável na 1.0.0. Nada quebra, mas a
versão antiga volta a guardar o texto lido e o histórico **sem criptografia**; a nova, quando abre,
apaga de novo o texto legível (e avisa) e não deixa o histórico legível. **Atualize as duas formas**, ou remova a que você não usa.

## 8. Problemas comuns

**O terminal diz que `spdf` não é reconhecido.**
- Abra um terminal **novo**: os terminais abertos antes da instalação não veem o `spdf`.
- Microsoft Store: confira em Configurações → Aplicativos → Configurações avançadas de aplicativos →
  **Aliases de execução de aplicativo** se o `spdf.exe` do SearchPDF está ligado.
- Pelo Python: rode `uv tool update-shell` e abra um terminal novo.
- Executável: rode o `instalar.cmd` de novo e abra um terminal novo.

**A instalação pelo Python recusa o Python.**
O `spdf` precisa do Python 3.14 ou mais novo. Use o comando do guia, com `--python 3.14`: o uv
instala o Python que faltar. A mensagem de recusa cita `>=3.14`.

**A instalação pelo Python diz que não encontra o Git.**
Instale o Git (`winget install --id=Git.Git -e`) e abra um terminal novo.

**O `instalar.cmd` diz que o `spdf` está aberto.**
A janela do SearchPDF está aberta, ou algum terminal está usando o `spdf` (por exemplo, uma busca em
andamento). Espere terminar, feche a janela e esse terminal e rode o `instalar.cmd` de novo. Enquanto
isso, a versão anterior continua funcionando. Pelo Python, o `uv tool install --force` pode dar um
erro parecido; a solução é a mesma.

**A janela diz que falta o WebView2 Runtime.**
Instale o "Evergreen Bootstrapper" do WebView2 Runtime, no site da Microsoft
(`developer.microsoft.com/microsoft-edge/webview2`), ou peça a quem cuida do computador. Enquanto
isso, o comando `spdf` continua funcionando.

**O antivírus bloqueou um arquivo.**
Veja "Antivírus" na seção 3.

**O nome do seu usuário do Windows tem acento ou espaço.**
Não há nada a fazer: o SearchPDF funciona com acentos e espaços no caminho do perfil (por exemplo,
`C:\Users\João Silva`), em todas as formas de instalação.
