# Guia de instalação do `spdf`

Este guia explica como instalar, atualizar e remover o `spdf` no Windows 10 ou 11.

## 1. Qual forma escolher

| Forma | Para quem | O que traz |
|---|---|---|
| **Executável** | Quem não tem e não quer instalar Python | A janela do SearchPDF, o comando `spdf` e o motor de OCR do Windows |
| **Pelo Python** | Quem já usa Python ou quer outros motores de OCR | O comando `spdf`, os motores que você escolher e, se quiser, a janela |

As duas formas usam os mesmos comandos e dão os mesmos resultados. Use **uma forma só** no mesmo
computador, para não ficar em dúvida sobre qual `spdf` está rodando (seção 6).

## 2. Executável

O executável traz a janela do SearchPDF, o comando `spdf` e o motor de OCR do Windows. Não precisa de Python nem de
administrador.

### Onde buscar

Enquanto o repositório do `spdf` for privado, o mantenedor envia dois arquivos por um canal
interno (OneDrive ou Teams):

- `spdf-0.11.0-windows-x64.zip`: o pacote;
- `spdf-0.11.0-windows-x64.zip.sha256`: a impressão digital do pacote.

Baixe os dois para a mesma pasta. Quando o repositório for público, eles vão estar na página da
versão no GitHub.

### Instalar

1. **Confira o pacote.** Num terminal (PowerShell), na pasta dos arquivos:

   ```powershell
   Get-FileHash .\spdf-0.11.0-windows-x64.zip
   Get-Content .\spdf-0.11.0-windows-x64.zip.sha256
   ```

   O `Hash` da primeira linha deve ser igual ao começo da segunda (maiúsculas e minúsculas não
   importam). Se for diferente, não use o pacote: peça outro a quem enviou.
2. **Desbloqueie.** Botão direito no `.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
   Isso evita o aviso do Windows em cada arquivo.
3. **Instale.** Descompacte o `.zip` e dê clique duplo em `instalar.cmd`. Ele copia o programa
   para `%LOCALAPPDATA%\Programs\spdf` e acrescenta essa pasta ao PATH do seu usuário. A janela
   fica aberta até você apertar uma tecla.
4. **Confira.** Abra um terminal **novo** e digite:

   ```powershell
   spdf --version
   ```

   A resposta é `spdf 0.11.0 (executável)`.
5. **Abra a janela**, se preferir não usar o terminal: aperte a tecla **Windows + R**, digite
   `spdf-gui` e aperte **Enter** (no terminal, `spdf gui`). Para ter um ícone na área de trabalho,
   abra a pasta `%LOCALAPPDATA%\Programs\spdf`, clique com o botão direito no `spdf-gui.exe` e
   escolha **Enviar para** → **Área de trabalho (criar atalho)**.
6. A pasta descompactada e o `.zip` podem ser apagados.

### Atualizar

Faça os mesmos passos com o pacote da versão nova: o `instalar.cmd` troca a versão anterior e
diz qual era. Feche antes a janela do SearchPDF e os terminais que estiverem usando o `spdf`. Se
algum estiver aberto, o `instalar.cmd` avisa e não muda nada.

### Remover

Dê clique duplo em `remover.cmd` (o de qualquer versão serve). Ele tira o `spdf` do PATH e apaga
`%LOCALAPPDATA%\Programs\spdf`. A configuração, o texto guardado do OCR e o
histórico da janela ficam no seu perfil (seção 5).

### Aviso do Windows

O `spdf` ainda não tem assinatura digital. Se você pulou o passo 2, o Windows pode mostrar "O
Windows protegeu o computador". Nesse caso, confira o hash (passo 1) e só então clique em **Mais
informações** → **Executar assim mesmo**.

### Antivírus

Alguns antivírus desconfiam de programas sem assinatura. Se o seu bloquear um arquivo:
- confira o hash (passo 1);
- se o hash bater, fale com quem enviou o pacote ou com o suporte de TI antes de liberar o
  arquivo no antivírus;
- não desative o antivírus.

### O que o executável muda no computador

- **A pasta do programa:** `%LOCALAPPDATA%\Programs\spdf`.
- **O PATH do seu usuário:** uma entrada, essa pasta. O PATH do sistema não é tocado, e as outras
  entradas ficam como estavam.

O programa não grava nada na pasta temporária do Windows.

## 3. Pelo Python

O `spdf` é instalado pelo **uv**, um programa que instala ferramentas feitas em Python. O uv
também instala o Python 3.14 se ele faltar: você não precisa instalar o Python antes.

**Versão testada:** Python 3.14.

### Obter o uv (uma vez)

Num terminal (PowerShell):

```powershell
winget install --id=astral-sh.uv -e
```

Feche e abra o terminal depois de instalar.

### Repositório privado

Enquanto o repositório do `spdf` for privado, você precisa de:

- **Git para Windows:** `winget install --id=Git.Git -e`;
- **Acesso ao repositório:** uma conta no GitHub com acesso (peça ao mantenedor).

Na primeira instalação, o Git abre uma janela para entrar no GitHub. Isso acontece uma vez só.

### Instalar

```powershell
uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.11.0"
```

Depois, **abra um terminal novo** e confira:

```powershell
spdf --version
```

A resposta é `spdf 0.11.0`.

O trecho `@v0.11.0` é a versão. Use sempre a versão mais recente, que aparece na lista de versões
do repositório (`CHANGELOG.md`).

### Escolher os motores de OCR

O texto entre colchetes escolhe os motores (seção 4):

| Comando com | Motores |
|---|---|
| `spdf[windows-ocr]` | O do Windows (recomendado) |
| `spdf[rapidocr]` | O RapidOCR |
| `spdf[ocr]` | Os dois |
| `spdf` | Nenhum (só PDFs com texto) |

Para trocar de motores depois, rode o comando de instalar de novo, com o extra novo e `--force`.

### A janela do SearchPDF

A janela do SearchPDF é opcional. Acrescente `gui` aos extras:

```powershell
uv tool install --force --python 3.14 "spdf[windows-ocr,gui] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.11.0"
```

Depois, `spdf gui` abre a janela (ou **Windows + R**, `spdf-gui`). Sem o extra, o `spdf gui` explica
como instalar, e o resto do `spdf` funciona igual.

A janela usa o **Microsoft Edge WebView2 Runtime**, que já vem no Windows 11 e nas atualizações do
Windows 10. Se faltar, ela avisa ao abrir e diz onde baixar, no site da Microsoft.

### Atualizar

O mesmo comando, com a versão nova e `--force`:

```powershell
uv tool install --force --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.11.0"
```

A configuração e o texto guardado do OCR continuam como estavam.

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

A configuração e o texto guardado do OCR ficam no seu perfil.

## 4. Motores de OCR

O OCR lê páginas escaneadas (imagens). Ele só é usado quando você pede (`--ocr`).

| Motor | Tamanho | Observação |
|---|---|---|
| `windows` (padrão) | ~2 MB | Usa o OCR do próprio Windows. Precisa do idioma Português instalado no Windows, o que é normal num Windows em português |
| `rapidocr` | ~287 MB | Alternativa para escaneados difíceis |

**Executável:** traz só o motor `windows`. Para usar o `rapidocr` ou outros motores, instale o
`spdf` pelo Python (seção 3), com o extra do motor. No executável, o `spdf ocr` lembra disso numa
linha no fim, e pedir um motor que não está no executável dá uma mensagem que aponta para esta
seção.

**Instalação pelo Python:** os motores são escolhidos no comando de instalação (seção 3,
"Escolher os motores de OCR").

Para ver quais motores estão instalados e prontos:

```powershell
spdf ocr
```

Se um motor não estiver pronto, o `spdf ocr` diz o que falta.

## 5. Onde ficam os seus dados

O `spdf` guarda no seu perfil do Windows:

| O quê | Onde | Conteúdo |
|---|---|---|
| Configuração | `%APPDATA%\spdf\config.toml` | Suas preferências (`spdf config`). Sem dados pessoais |
| Texto guardado do OCR | `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3` | O texto lido das páginas escaneadas. **Contém dados pessoais** e não é cifrado |
| Dados da janela | `%LOCALAPPDATA%\spdf\janela` | Tema, últimas pastas e últimos termos procurados, e registros técnicos dos erros. **Contém dados pessoais** e não é cifrado |

**Os lugares são os mesmos em todas as formas de instalação.** Se você trocar o executável pela
instalação pelo Python, ou o contrário, as preferências e o texto guardado continuam valendo.
Nada é guardado na pasta do programa nem na pasta dos seus PDFs.

**Remover o `spdf` não apaga esses arquivos.** Para apagá-los:

- **O texto guardado do OCR:** rode `spdf ocr clear` **antes** de remover o `spdf`. Depois de
  remover, apague a pasta `%LOCALAPPDATA%\spdf`.
- **O histórico e os registros da janela:** na aba **Preferências**, "Apagar histórico" e "Apagar
  registros". Depois de remover, apague a pasta `%LOCALAPPDATA%\spdf\janela`.
- **A configuração:** `spdf config reset --all`, ou apague a pasta `%APPDATA%\spdf`.

Para abrir uma dessas pastas, cole o caminho (por exemplo, `%LOCALAPPDATA%\spdf`) na barra de
endereço do Explorador de Arquivos.

Para ver o tamanho do texto guardado e onde ele está: `spdf ocr`.

## 6. Qual `spdf` está rodando

```powershell
spdf --version        # a versão (e "(executável)", no executável)
Get-Command spdf      # a pasta de onde o spdf foi chamado
```

| Pasta mostrada | Forma |
|---|---|
| `...\.local\bin\spdf.exe` | Pelo Python (uv) |
| `...\AppData\Local\Programs\spdf\spdf.exe` | Executável |
| `...\.venv\Scripts\spdf.exe` | Ambiente de desenvolvimento |

Se você tem duas formas instaladas, o terminal usa a que vem primeiro no PATH. Recomendação:
mantenha uma forma só.

## 7. Problemas comuns

**O terminal diz que `spdf` não é reconhecido.**
- Abra um terminal **novo**: os terminais abertos antes da instalação não veem o `spdf`.
- Pelo Python: rode `uv tool update-shell` e abra um terminal novo.
- Executável: rode o `instalar.cmd` de novo e abra um terminal novo.

**A instalação recusa o Python.**
O `spdf` precisa do Python 3.14 ou mais novo. Use o comando do guia, com `--python 3.14`: o uv
instala o Python que faltar. A mensagem de recusa cita `>=3.14`.

**O Git pede usuário e senha, ou diz que o repositório não existe.**
O repositório é privado. Confira se a sua conta do GitHub tem acesso e entre pela janela do Git.

**O `instalar.cmd` diz que o `spdf` está aberto.**
A janela do SearchPDF está aberta, ou algum terminal está usando o `spdf` (por exemplo, uma busca em
andamento). Espere terminar, feche a janela e esse terminal e rode o `instalar.cmd` de novo. Enquanto isso, a versão anterior continua
funcionando. Pelo Python, o `uv tool install --force` pode dar um erro parecido; a solução é a
mesma.

**A janela diz que falta o WebView2 Runtime.**
Instale o "Evergreen Bootstrapper" do WebView2 Runtime, no site da Microsoft
(`developer.microsoft.com/microsoft-edge/webview2`), ou peça a quem cuida do computador. Enquanto
isso, o comando `spdf` continua funcionando.

**O antivírus bloqueou um arquivo.**
Veja "Antivírus" na seção 2.

**O nome do seu usuário do Windows tem acento ou espaço.**
Não há nada a fazer: o `spdf` funciona com acentos e espaços no caminho do perfil (por exemplo,
`C:\Users\João Silva`), nas duas formas de instalação.
