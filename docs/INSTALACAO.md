# Guia de instalação do `spdf`

Este guia explica como instalar, atualizar e remover o `spdf` no Windows 10 ou 11.

## 1. Qual forma escolher

| Forma | Para quem | O que traz |
|---|---|---|
| **Executável** | Quem não tem e não quer instalar Python | O `spdf` e o motor de OCR do Windows |
| **Pelo Python** | Quem já usa Python ou quer outros motores de OCR | O `spdf` e os motores que você escolher |

As duas formas usam os mesmos comandos e dão os mesmos resultados. Use **uma forma só** no mesmo
computador, para não ficar em dúvida sobre qual `spdf` está rodando (seção 6).

## 2. Executável

*Em preparação: chega na versão 0.9.0.*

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
uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"
```

Depois, **abra um terminal novo** e confira:

```powershell
spdf --version
```

A resposta é `spdf 0.9.0`.

O trecho `@v0.9.0` é a versão. Use sempre a versão mais recente, que aparece na lista de versões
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

### Atualizar

O mesmo comando, com a versão nova e `--force`:

```powershell
uv tool install --force --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"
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

**Instalação pelo Python:** os motores são escolhidos no comando de instalação (seção 3,
"Escolher os motores de OCR").

Para ver quais motores estão instalados e prontos:

```powershell
spdf ocr
```

Se um motor não estiver pronto, o `spdf ocr` diz o que falta.

## 5. Onde ficam os seus dados

*Em preparação: chega na versão 0.9.0.*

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

**A instalação recusa o Python.**
O `spdf` precisa do Python 3.14 ou mais novo. Use o comando do guia, com `--python 3.14`: o uv
instala o Python que faltar. A mensagem de recusa cita `>=3.14`.

**O Git pede usuário e senha, ou diz que o repositório não existe.**
O repositório é privado. Confira se a sua conta do GitHub tem acesso e entre pela janela do Git.
