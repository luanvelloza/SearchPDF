# Contrato: OCR com a configuração (`extract` e `check-ocr`)

**Feature**: [spec.md](../spec.md) | Estende [002 cli-ocr.md](../../002-ocr-cache/contracts/cli-ocr.md)

## Opção nova do `spdf extract` / `spdf e`

| Opção | Tipo | Padrão | Regra |
|---|---|---|---|
| `--no-ocr` | flag | desligada | Desliga o OCR nesta execução, mesmo com `ocr.enabled = true`. Não pode ser usada com `--ocr` |

## Prioridade (FR-002)

Para `--ocr-engine`, `--ocr-dpi`, `--ocr-rotate` e `--ocr-min-chars`: **opção informada → `config.toml` → padrão**.
Para ligar o OCR: `--ocr` / `--no-ocr` → `ocr.enabled` → desligado.
O teto do cache não tem opção de linha de comando: `ocr.cache_max` → 1 GB.

## Validação antes de começar (código 2, nada é criado)

A regra da 002 "`<opção>` só pode ser usado junto com `--ocr`" passa a valer "**com o OCR ligado**" (FR-022c). Sem `ocr.enabled`, a mensagem é a mesma da 0.3.0 (FR-003):

| Condição | Mensagem (essência) |
|---|---|
| `--ocr` e `--no-ocr` juntos | `--ocr e --no-ocr não podem ser usados juntos.` |
| `--ocr-*` ou `--no-cache` com OCR desligado (sem `--ocr` e sem `ocr.enabled`) | `<opção> só pode ser usado junto com --ocr.` (texto da 0.3.0, sem mudança) |
| `--ocr-*` ou `--no-cache` com `--no-ocr` | `<opção> não pode ser usado com --no-ocr.` |
| Motor da configuração indisponível (não instalado, não pronto ou incompatível) | Mensagem da 002 + `O motor foi escolhido na configuração (ocr.engine). Para mudar: spdf config set ocr.engine <nome>, ou use --ocr-engine nesta busca.` |
| OCR ligado pela configuração e motor indisponível | A linha acima + `O OCR foi ligado pela configuração (ocr.enabled). Para buscar sem OCR: --no-ocr, ou spdf config reset ocr.enabled.` |

Valores **gravados** nunca disparam "só pode ser usado junto com `--ocr`".

## Saídas no console (acréscimos)

**Avisos de configuração** (stderr, antes de tudo, também com `--quiet`; no `--log` como `config-warning`):

```
⚠ Configuração: valor inválido para ocr.dpi (5000): aceito inteiro de 72 a 600. Usando 300.
```

**Resumo, quando o OCR foi ligado pela configuração** (também com `--quiet`), logo antes da linha do OCR da 002:

```
ℹ OCR ligado pela configuração (ocr.enabled). Para desligar nesta busca: --no-ocr
✔ 3.120 páginas passaram pelo OCR (rapidocr) · 2.980 reaproveitadas do cache
```

**Sem OCR**, a dica da 002 ("Use --ocr para incluí-las") continua igual, inclusive com `--no-ocr`.

## `spdf check-ocr` (mudanças)

- `(padrão)` marca o motor **em vigor**: `ocr.engine` ou, sem ele, `windows` (FR-018).
- Quando vem da configuração: `(padrão, da configuração)`.
- O teto mostrado é o em vigor: `Texto guardado: 48,2 MB de 500,0 MB · 24.310 páginas` (FR-021).
- Código de saída: `0` se o motor em vigor estiver pronto; `1` caso contrário.
- Mostra os avisos de configuração no stderr, como o `extract`.

## Relatório CSV

Sem mudança: as colunas são as da 0.3.0.
