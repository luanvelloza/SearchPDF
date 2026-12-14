# Contrato: o que muda na linha de comando

A 013 acrescenta **um comando** e **uma chave**. Todo o resto da CLI fica igual: opções,
mensagens, saída e códigos (FR-001, SC-007). Decisões em [research.md](../research.md) (R6, R10,
R13).

## 1. `spdf gui`

```text
spdf gui
```

Abre a janela do SearchPDF e devolve o terminal na hora. Sem opções e sem atalho de uma letra.

| Situação | Saída | Código |
|---|---|---|
| Janela instalada | Nada (a janela abre) | `0` |
| Componente da janela não instalado (instalação pelo Python sem o extra `gui`) | Na saída de erro: `✖ A janela do SearchPDF não está instalada.` e o comando para instalar com o extra `gui` (ver `docs/INSTALACAO.md`) | `2` |
| Programa da janela não encontrado (instalação incompleta) | `✖ Não encontrei o programa da janela (spdf-gui).` e a sugestão de reinstalar | `2` |
| Opção ou argumento a mais | O erro de uso do Typer | `2` |

- **Onde procura o programa:** `spdf-gui.exe` ao lado do executável em uso; o `spdf-gui` da pasta
  de scripts do Python; `pythonw.exe -m spdf.gui` do mesmo Python (R13).
- **Desligado do terminal:** o processo da janela não herda o console; fechar o terminal não fecha
  a janela.
- **WebView2 Runtime que falta:** quem avisa é o programa da janela, numa caixa de mensagem do
  Windows (R2). `spdf gui` já terá devolvido `0`.
- `spdf --help` lista o comando: "Abre a janela do SearchPDF".

## 2. `spdf-gui` (programa da janela)

Não é um comando do terminal: é o que o Executar do Windows, a pasta de instalação e (na 014) o
menu Iniciar abrem. Sem console.

| Situação | Comportamento | Código |
|---|---|---|
| Normal | Abre a janela | `0` ao fechar |
| Sem WebView2 Runtime | Caixa de mensagem do Windows (R2) | `1` |
| `SPDF_GUI_SMOKE=<arquivo>` | Abre escondida, grava os tempos no arquivo e fecha (R15) | `0` |
| Erro inesperado ao abrir | Grava o detalhe em `erros\` e mostra uma caixa de mensagem com o caminho | `1` |

## 3. Chave `run.workers`

```text
spdf config set run.workers 2
spdf config get run.workers
spdf config reset run.workers
```

| Valor | Significado |
|---|---|
| `auto` (padrão) | Um processo por núcleo, como hoje sem `-w` |
| Inteiro ≥ 1 | Esse número de processos |

- Vale para `extract`, `find`, `extract --from-csv` e `ocr fill` quando o `-w` não é digitado; o
  `-w` vale por cima, só naquela vez.
- Valor inválido (`0`, `-1`, `dois`): a mensagem padrão das chaves, `✖ Valor inválido para
  run.workers: dois. Aceito: auto ou inteiro, 1 ou mais.`, e código `2`.
- `spdf config` mostra a linha nova na tabela, com a origem (padrão ou arquivo).
- Com a chave em `auto`, a saída de todos os comandos é a mesma de hoje (teste de ouro).

## 4. O que não muda

- Nenhuma opção nova, nenhuma mensagem diferente, os mesmos códigos de saída.
- A montagem das opções sai de `cli/app.py` para `search/requests.py` (R6): o teste de ouro da 012
  passa **sem regravar** a referência.
- `docs/CLI.md` ganha a seção `spdf gui` e a chave `run.workers` (na tabela do `spdf config` e no
  `--workers`).
