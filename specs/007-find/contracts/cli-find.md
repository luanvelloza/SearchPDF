# Contrato: `spdf find` / `spdf f`

**Feature**: [spec.md](../spec.md) | Lista: [lista-csv.md](lista-csv.md)

## Uso

```
spdf find -t TERMO [-i ENTRADA] [opções]
spdf f    -t TERMO [-i ENTRADA] [opções]      # atalho, idêntico
```

## Opções

| Grupo | Opções | Regras |
|---|---|---|
| Origem | `-t/--target`, `-i/--input`, `-n/--no-recursive`, `--include`, `--exclude`, `--skip-cloud` | As mesmas do `extract` |
| Busca | `--exact`, `--regex` | As mesmas do `extract` |
| OCR | `--ocr`, `--no-ocr`, `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate`, `--no-cache` | As mesmas do `extract` e da configuração (009) |
| Busca aproximada | `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold` | As mesmas do `extract` e da configuração |
| Execução | `-w/--workers`, `-q/--quiet`, `-v/--verbose`, `--log` | Com `-q`, sem barra de progresso; tabela e resumo continuam |
| **Próprias** | `--csv ARQUIVO` | Grava a lista; destino obrigatório (arquivo ou pasta: numa pasta, o nome é `lista-<termo>.csv`); fora da entrada; nunca sobrescreve |
| | `--files-only` | Uma linha por PDF; para na primeira página encontrada |

**Não existem no `find`:** `-o/--output`, `--per-page`, `--no-report` e `--dry-run`. Usá-las é erro de uso do Typer (código 2).

## Validação antes de começar (código 2, nada é criado)

As mesmas do `extract` (termo, entrada, combinações de OCR e de fuzzy, `--exact` com `--regex`...), e mais:

| Condição | Mensagem (essência) |
|---|---|
| `--csv` dentro da pasta de entrada | `O arquivo da lista (<caminho>) não pode ficar dentro da pasta de entrada (<entrada>).` |
| `--csv` igual ao `--log` | `--csv e --log não podem ser o mesmo arquivo.` |
| `--csv` sem caminho | Erro de uso do Typer |
| Um arquivo no lugar de uma pasta do caminho do `--csv` ou do `--log` | `O arquivo da lista não pode ser gravado em <caminho>: <arquivo> é um arquivo, não uma pasta.` |
| `--log` apontando para uma pasta | `--log precisa ser um arquivo, não uma pasta: <caminho>` |

Se a lista não puder ser gravada **depois** da busca (sem permissão, arquivo aberto em outro programa, disco cheio), a tabela é mostrada mesmo assim, o resumo traz `✖ A lista não foi gravada (<caminho>: <motivo>). O resultado está na tabela acima.` e o código é 3.

## Console

**Durante a busca** (só num terminal, sem `-q`):

```
Verificando PDFs ━━━━━━━━━━━━━━━━━━━━  412/1.050  · 37 páginas em 12 PDFs até agora  0:01:20
```

**No final:**

```
            Termo: maria jose da silva · D:\RH
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━┓
┃ Arquivo                                              ┃ Página ┃ Tipo       ┃ Similaridade ┃ OCR ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━┩
│ D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf     │      1 │ exato      │         100% │     │
│ D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf     │      4 │ exato      │         100% │     │
│ D:\RH\2025\04-Abril\Recibo de Ponto\ponto_abril.pdf  │     30 │ aproximado │          89% │  ✓  │
└──────────────────────────────────────────────────────┴────────┴────────────┴──────────────┴─────┘
✔ 1.050 PDFs verificados · 18.430 páginas
✔ 2 páginas exatas em 1 PDFs
⚠ 1 páginas aproximadas em 1 PDFs, revisar
→ Lista gravada em: C:\Processos\lista (2).csv
```

- **Colunas Tipo e Similaridade:** só com a busca aproximada ligada.
- **Coluna OCR:** só se alguma linha veio do OCR.
- **Aproximadas:** em amarelo.
- **Caminho:** clicável nos terminais com suporte a links.
- **Ordem:** por caminho (sem diferenciar maiúsculas) e por página.
- **Resumo:** reaproveita as linhas do `extract`: PDFs verificados, OneDrive, OCR, linhas "ligado pela configuração", termo curto e arquivos não verificados.
  - Com a busca aproximada, a linha de aproximadas diz **"revisar"**, sem citar `aproximados\`, porque o `find` não cria pastas.
  - Sem resultados: `✖ Nenhuma página encontrada` e nenhuma tabela.
- **Acima de 200 linhas:** `ℹ 350 linhas: para trabalhar com a lista, use --csv ARQUIVO`.
- **`--files-only`:**
  - a tabela tem uma linha por PDF, e a coluna **Página** passa a se chamar **1ª página**;
  - o resumo diz `✔ 12 PDFs com o termo`;
  - a contagem ao vivo mostra `12 PDFs até agora`.
- **Ctrl+C:** a tabela e o CSV trazem tudo o que já foi encontrado. Os arquivos restantes aparecem como "execução interrompida", com código 3.

## Códigos de saída

Os mesmos do `extract`: `0` encontrou (inclusive só aproximadas), `1` não encontrou, `2` erro de uso, `3` algum arquivo ou página não verificado, ou execução interrompida.

## O que nunca é gravado

Nenhum PDF, pasta de resultado ou `relatorio.csv`. Só o CSV pedido, o `--log` e o texto guardado do OCR (002).
