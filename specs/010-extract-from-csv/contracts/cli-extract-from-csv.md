# Contrato: `spdf extract --from-csv`

**Feature**: [spec.md](../spec.md) | Leitura da lista: [lista-csv-leitura.md](lista-csv-leitura.md)

## Sinopse

```
spdf extract --from-csv LISTA [--output PASTA] [OPÇÕES]
spdf e --from-csv LISTA ...
```

## Opções

| Opção | Com `--from-csv` | Observação |
|---|---|---|
| `--from-csv FILE` | — | A lista do `spdf find --csv` (ou feita à mão). Caminho com barra final ou entre aspas tratado como hoje |
| `-t`, `-i`, `-n`, `--include`, `--exclude` | **recusadas** (código 2) | "--target não combina com --from-csv: o termo vem da lista." (uma mensagem por opção, a primeira encontrada) |
| `-o`, `--per-page`, `--no-report`, `--dry-run` | iguais ao `extract` | |
| `-w`, `-q`, `-v`, `--log` | iguais | O `--log` não pode ficar dentro da pasta de um PDF listado nem ser a própria lista |
| `--skip-cloud` | igual | PDFs listados só na nuvem: pulados e não verificados |
| `--exact`, `--regex` | modo da lista | Valem só se a lista não tiver a coluna `modo`; se contradisserem a coluna, código 2 |
| `--ocr`, `--no-ocr`, `--ocr-*`, `--no-cache` | iguais | As páginas com motor em `via_ocr` passam pelo OCR desse motor sem `--ocr`; `--ocr` liga o OCR nas demais; `--no-ocr` desliga também o OCR das listadas (elas não conferem, com o motivo) |
| `--ocr-engine` | sem exigir `--ocr` | Vence o motor da lista em todas as páginas de OCR; se a página não conferir, o motivo diz "lida com <lista> na lista; reconferida com <usado>" (Session 2026-12-07) |
| `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold` | iguais | `--fuzzy` liga a busca aproximada nas linhas sem `tipo=aproximado`; `--no-fuzzy` desliga também a das aproximadas (não conferem, com o motivo) |

A configuração permanente (009) vale como no `extract`: `ocr.enabled` e `fuzzy.enabled` ligam o
OCR e a busca aproximada nas linhas que não pedem isso; a opção digitada vence.

## Ordem das validações (antes de qualquer gravação)

1. Opções incompatíveis com `--from-csv` (`-t`, `-i`, `-n`, `--include`, `--exclude`).
2. As validações comuns de hoje (configuração, `--quiet`/`--verbose`, OCR, fuzzy, workers).
3. A lista: existe, é legível, tem `termo`, `arquivo` e `pagina`.
4. Modo da lista × `--exact`/`--regex`; modos diferentes; termos diferentes; regex válida.
5. Pasta de saída e `--log` fora das pastas dos PDFs listados; `--log` diferente da lista.
6. Cada motor que será usado pronto: os nomeados em `via_ocr` (ou o de `--ocr-engine`, que os
   substitui) e o do OCR ligado; nada disso com `--no-ocr`.

Qualquer falha: mensagem `✖ ...` no erro padrão e código 2; nada é criado.

### Mensagens de uso

```
✖ --target não combina com --from-csv: o termo vem da lista.
✖ A lista não existe: C:\Processos\lista.csv
✖ A lista não tem as colunas obrigatórias: pagina.
  Colunas encontradas: termo, arquivo, tipo. Gere a lista com: spdf find ... --csv ARQUIVO
✖ A lista tem mais de um termo: "maria jose" (12 linhas) e "joao pereira" (1 linha).
  Cada lista deve ter um termo só. Separe as linhas em listas diferentes.
✖ A lista tem mais de um modo: tolerante (12 linhas) e regex (1 linha).
✖ A lista foi gerada no modo regex (coluna modo); --exact contradiz. Tire a opção.
✖ A pasta de saída (D:\RH\2025\Folha\saida) está dentro da pasta de um PDF da lista (D:\RH\2025\Folha).
  As pastas dos PDFs de origem são somente leitura. Use --output para escolher outro destino.
✖ A lista tem páginas lidas pelo motor rapidocr (via_ocr=rapidocr). <mensagem do motor, a mesma do extract --ocr>
  Instale o motor, escolha outro com --ocr-engine ou use --no-ocr (essas páginas não serão conferidas).
✖ --log não pode ser a própria lista: a lista é somente leitura.
```

## Resultado

Igual ao `extract`: pasta `spdf_<termo>_<data-hora>\`, `<nome>-<termo>.pdf` com ` (2)`,
`aproximados\`, `--per-page` (`-pNNN`), `relatorio.csv`, nada criado se nada for extraído.

### `relatorio.csv`

Mesmas 8 colunas. Linhas novas, depois das não verificadas:

| arquivo_origem | pagina | trecho_encontrado | arquivo_gerado | situacao | via_ocr | tipo | similaridade |
|---|---|---|---|---|---|---|---|
| `D:\RH\04\ponto.pdf` | 30 | | | não confere com a lista: o termo não está mais na página | | | |
| `D:\RH\05\vt.pdf` | 2 | | | não confere com a lista: página sem texto (escaneada?): use --ocr ou o nome do motor em via_ocr | | | |
| `D:\RH\07\recibo.pdf` | | | | não confere com a lista: o termo não está mais no PDF | | | |
| `D:\RH\06\folha.pdf` | abc | | | linha 7 da lista inválida: página "abc" não é um número | | | |

Linhas repetidas e linhas não verificadas do `find` não entram no relatório (só no resumo).

## Console

Resumo de exemplo (lista revisada, com uma página trocada e uma linha inválida):

```
ℹ Lista: C:\Processos\lista.csv · 14 linhas · modo tolerante (coluna modo)
✔ 9 PDFs verificados · 12 páginas reconferidas (3 via OCR)
✔ 10 páginas exatas em 7 PDFs (2 via OCR)
⚠ 1 páginas aproximadas em 1 PDFs, revisar em aproximados\
⚠ 1 páginas não conferem mais com a lista (não extraídas):
    D:\RH\04\ponto.pdf p. 30 — o termo não está mais na página (linha 9)
⚠ 1 linhas inválidas puladas:
    linha 7: D:\RH\06\folha.pdf — página "abc" não é um número
ℹ 2 linhas repetidas consideradas uma vez (linhas 11, 12)
ℹ 1 linhas não verificadas pelo find ignoradas. Para conferir esses PDFs, rode o find de novo.
→ Resultado em: C:\Processos\spdf_maria-jose_2026-12-05_1015
```

- As linhas `⚠`/`ℹ` da lista mostram no máximo 10 itens por categoria, com "... e mais N (ver
  relatorio.csv ou o log)".
- Sem páginas para extrair: `✖ Nenhuma página para extrair` (código 1, ou 3 se houver inválidas).
- `--dry-run`: a lista "Onde o termo aparece" de hoje, depois da reconferência; nada gravado.
- `-q`: só o resumo (como hoje).

## Códigos de saída

| Código | Quando |
|---|---|
| 0 | Todas as páginas pedidas conferiram e foram extraídas; nenhuma linha inválida, nenhum PDF não verificado |
| 1 | A lista não tinha nenhuma página para extrair (vazia, só não verificados) e nada deu errado |
| 2 | Erro de uso (lista acima) |
| 3 | Alguma linha inválida, página que não confere, PDF não verificado, falha de OCR, falha de gravação ou Ctrl+C |
