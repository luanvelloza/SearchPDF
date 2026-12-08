# Contrato: distribuição (005)

O que quem instala vê e faz. O texto completo fica em `docs/INSTALACAO.md`; o `LEIA-ME.txt` do
pacote é a versão curta do guia do executável.

## 1. Instalação pelo Python

**Pré-requisitos:**
- **uv**, instalado uma vez: `winget install --id=astral-sh.uv -e`, ou o instalador da Astral.
- **Repositório privado:** Git para Windows e login no GitHub com acesso ao repositório.

| Ação | Comando |
|---|---|
| Instalar (com o motor padrão) | `uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"` |
| Escolher os motores | Trocar o extra: sem extra (nenhum motor), `[windows-ocr]`, `[rapidocr]` ou `[ocr]` (os dois) |
| Atualizar | O mesmo comando com a tag nova e `--force` |
| Corrigir o PATH | `uv tool update-shell` (o uv avisa quando a pasta não está no PATH) |
| Remover | `uv tool uninstall spdf` |

**Alternativa com pipx** (precisa de Python 3.14):
`pipx install "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"`.
Atualizar: `pipx install --force ...` com a tag nova. Remover: `pipx uninstall spdf`.

**Resultados esperados:**
- **Num terminal novo:** `spdf --version` → `spdf 0.9.0`, em qualquer pasta.
- **Python mais antigo que o 3.14** (pipx ou pip): o instalador recusa antes de instalar, citando
  `Requires-Python >=3.14`. Com o uv, isso não acontece, porque o `--python 3.14` instala o Python
  que falta.
- **Dependências:** dentro das faixas testadas do `pyproject.toml`.

## 2. Executável

### Entrega

| Arquivo | Conteúdo |
|---|---|
| `spdf-0.9.0-windows-x64.zip` | Ver a tabela "Pacote do executável" em [data-model.md](../data-model.md) |
| `spdf-0.9.0-windows-x64.zip.sha256` | `<sha256>  spdf-0.9.0-windows-x64.zip` |

**Onde buscar:** enquanto o repositório for privado, por um canal interno (OneDrive ou Teams);
depois, na release da tag no GitHub.

### Passos do guia

1. Conferir: `Get-FileHash .\spdf-0.9.0-windows-x64.zip` mostra o mesmo hash do `.sha256`.
2. Botão direito no `.zip` → Propriedades → **Desbloquear** → OK.
3. Descompactar e dar clique duplo em `instalar.cmd`.
4. Abrir um terminal novo e digitar `spdf --version` → `spdf 0.9.0 (executável)`.
5. A pasta descompactada e o `.zip` podem ser apagados.

### `instalar.cmd`

| Situação | O que faz | Saída | Código |
|---|---|---|---|
| Primeira instalação | Copia `programa\` para `%LOCALAPPDATA%\Programs\spdf` e acrescenta essa pasta ao PATH do usuário | `✔ spdf 0.9.0 instalado em <pasta>. Abra um terminal novo e digite: spdf --version` | 0 |
| Versão anterior instalada | Troca a pasta pela nova (renomeia, depois apaga a antiga); a entrada no PATH não duplica | idem, com `(substituiu a 0.8.x)` quando a versão anterior é conhecida | 0 |
| `spdf` em uso | Não troca nada; a versão anterior continua funcionando | `✖ O spdf está aberto. Feche os terminais que estão usando o spdf e rode de novo.` | 1 |
| Rodado de novo, mesma versão | Recopia; o PATH continua com uma entrada só | como a primeira | 0 |
| Falha de cópia (disco cheio, permissão) | Apaga a pasta temporária; a anterior fica intacta | `✖ Não foi possível instalar: <motivo>` | 1 |

**Regras:**
- Sem administrador e sem tocar o PATH do sistema.
- As outras entradas do PATH do usuário ficam no mesmo texto e na mesma ordem, inclusive as com
  `%VARIÁVEL%`.
- Uma entrada antiga do `spdf` (outra pasta `...\Programs\spdf`) não fica duplicada.
- A janela fica aberta até uma tecla, para a pessoa ler o resultado.

### `remover.cmd`

| Situação | O que faz | Saída | Código |
|---|---|---|---|
| Instalado | Tira a entrada do PATH do usuário e apaga `%LOCALAPPDATA%\Programs\spdf` | `✔ spdf removido.` + lembrete dos dados (abaixo) | 0 |
| Pasta já apagada à mão | Tira só a entrada do PATH | idem | 0 |
| Não instalado | Nada | `Nada a remover.` | 0 |
| `spdf` em uso | Não remove | `✖ O spdf está aberto. Feche os terminais que estão usando o spdf e rode de novo.` | 1 |

Lembrete: `A configuração (%APPDATA%\spdf) e o texto guardado do OCR (%LOCALAPPDATA%\spdf) ficaram
no seu perfil. Para apagar o texto guardado (dados pessoais), rode "spdf ocr clear" antes de
remover, ou apague essas pastas.`

## 3. Guia (`docs/INSTALACAO.md`)

Seções obrigatórias (FR-025):

1. **Qual forma escolher:** executável (sem Python, motor do Windows) ou pelo Python (todos os
   motores e plugins).
2. **Executável:** buscar o pacote, conferir o hash, desbloquear, instalar, atualizar (rodar o
   `instalar.cmd` da versão nova), remover, aviso do Windows e antivírus.
3. **Pelo Python:** obter o uv, instalar, motores, atualizar (comando com a tag mais recente),
   PATH, remover, alternativa com pipx, repositório privado.
4. **Motores de OCR:** quais existem, o que cada forma traz e como instalar outro (é o destino da
   dica das mensagens).
5. **Onde ficam os seus dados:** configuração e cache, iguais em todas as formas, e como apagar.
6. **Qual `spdf` está rodando:** `spdf --version` e `Get-Command spdf`; recomendação de manter uma
   forma só.
7. **Problemas comuns:** `spdf` não reconhecido (terminal antigo, PATH), Python antigo, `spdf`
   aberto durante a atualização, antivírus, perfil com acento.
