# Contrato: OCR na linha de comando

**Feature**: [spec.md](../spec.md) | Estende [001 cli-extract.md](../../001-extract-pages/contracts/cli-extract.md)

## Novas opções do `spdf extract` / `spdf e`

| Opção | Tipo | Padrão | Regra |
|---|---|---|---|
| `--ocr` | flag | desligada | Liga o OCR |
| `--ocr-engine NOME` | texto | `windows` | Exige `--ocr` |
| `--ocr-force` | flag | desligada | Exige `--ocr`. Inclui páginas com ≥ 80% de imagem |
| `--ocr-min-chars N` | inteiro ≥ 0 | 50 | Abaixo disso, a página passa pelo OCR |
| `--ocr-dpi N` | inteiro 72–600 | 300 | Resolução da renderização |
| `--no-cache` | flag | desligada | Não reaproveita texto guardado (mas grava) |
| `--ocr-rotate MODO` | `auto`, `cw`, `ccw`, `180`, `none` | `auto` | Orientação do conteúdo na folha: `auto` descobre sozinho (começa por `cw` e aprende); `cw` = conteúdo girado no sentido horário (topo do formulário à direita); `ccw` = anti-horário; `none` = sem giro. Exige `--ocr` |

## Validação antes de começar (código 2, nada é criado)

| Condição | Mensagem (essência) |
|---|---|
| `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate` ou `--no-cache` sem `--ocr` | `<opção>` só pode ser usado junto com `--ocr`. |
| `--ocr-rotate` com valor desconhecido | `--ocr-rotate` aceita: auto, cw, ccw, 180, none. |
| `--ocr-engine` inexistente | Motor de OCR desconhecido: `xyz`. Disponíveis: `windows`, `rapidocr`. |
| Motor não instalado | O motor `windows` não está instalado. Instale com: `pip install spdf[windows-ocr]` |
| Motor instalado, mas não pronto | O motor `windows` não está pronto: falta o idioma Português no Windows. `<como instalar>`. Ou use `--ocr-engine rapidocr`. |
| Motor de versão incompatível | O motor `x` foi feito para outra versão do spdf (API `n`; esperado 1). |
| `--ocr-min-chars` < 0 ou `--ocr-dpi` fora de 72–600 | `<opção>` fora da faixa permitida. |

## Saídas no console (acréscimos)

**Resumo**, com as linhas novas:

```
✔ 10.482 PDFs verificados · 1.048.200 páginas
✔ 3.120 páginas passaram pelo OCR (windows) · 2.980 reaproveitadas do cache
✔ 23 páginas encontradas em 14 PDFs (5 via OCR)
⚠ 2 páginas com falha no OCR:
    2023\05-Maio\Ponto\ponto_mai.pdf p. 3 — falha no OCR
```

**Sem `--ocr`, com páginas sem texto**, a linha da 001 ganha uma sugestão:

```
⚠ 3.120 páginas sem texto não foram verificadas (PDFs escaneados). Use --ocr para incluí-las.
```

## `spdf check-ocr`

```
Motores de OCR:
  ✔ windows    pronto                                     (padrão)
  ✖ rapidocr   não instalado: pip install spdf[rapidocr]
Texto guardado: 48,2 MB de 1,0 GB · 24.310 páginas
  C:\Users\<você>\AppData\Local\spdf\ocr-cache.sqlite3
  Contém texto de documentos (dados pessoais). Apague com: spdf clear-cache
```

**Código de saída:** `0` se o motor padrão estiver pronto; `1` caso contrário.

## `spdf clear-cache`

```
✔ Texto guardado apagado: 48,2 MB liberados.
```

- Sem cache existente, mostra "Nenhum texto guardado." e sai com `0`.

## Códigos de saída do `extract` (acréscimo)

| Código | Acréscimo da 002 |
|---|---|
| `3` | Também quando pelo menos uma página falhou no OCR |

## Sem atalhos

`check-ocr` e `clear-cache` não têm atalho de uma letra ([008](../../008-command-aliases/contracts/cli-aliases.md)).
