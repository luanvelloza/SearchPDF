# Contrato: busca aproximada na linha de comando

**Feature**: [spec.md](../spec.md) | Estende [002 cli-ocr.md](../../002-ocr-cache/contracts/cli-ocr.md) e [009 cli-ocr-config.md](../../009-config/contracts/cli-ocr-config.md)

## Opções novas do `spdf extract` / `spdf e`

| Opção | Tipo | Padrão | Regra |
|---|---|---|---|
| `--fuzzy` | flag | desligada | Liga a busca aproximada. Não combina com `--exact`, `--regex` nem `--no-fuzzy` |
| `--no-fuzzy` | flag | desligada | Desliga a busca aproximada nesta execução, mesmo com `fuzzy.enabled` |
| `--fuzzy-threshold N` | inteiro 0–100 | `85` (ou `fuzzy.threshold`) | Exige a busca aproximada ligada |

**Prioridade:** opção digitada → `config.toml` → padrão. Para ligar: `--fuzzy` / `--no-fuzzy` → `fuzzy.enabled` → desligado.

## Validação antes de começar (código 2, nada é criado)

| Condição | Mensagem (essência) |
|---|---|
| `--fuzzy` e `--no-fuzzy` | `--fuzzy e --no-fuzzy não podem ser usados juntos.` |
| `--fuzzy` com `--exact` | `--fuzzy e --exact não podem ser usados juntos.` |
| `--fuzzy` com `--regex` | `--fuzzy e --regex não podem ser usados juntos.` |
| `--fuzzy-threshold` com a busca aproximada desligada (sem `--fuzzy` e sem `fuzzy.enabled`) | `--fuzzy-threshold só pode ser usado junto com --fuzzy.` |
| `--fuzzy-threshold` com `--no-fuzzy` | `--fuzzy-threshold não pode ser usado com --no-fuzzy.` |
| `--fuzzy-threshold` fora de 0–100 | `--fuzzy-threshold fora da faixa permitida (0 a 100).` |

Valores **gravados** (`fuzzy.threshold`) nunca disparam esses erros. Com `fuzzy.enabled` e `--exact` (ou `--regex`) digitado, **não** é erro: a busca aproximada fica desligada nesta execução, e o resumo explica.

## Resultado no disco

```
spdf_<termo>_<data-hora>\
├── relatorio.csv
├── <nome>-<termo>.pdf             ← páginas exatas
└── aproximados\                   ← só existe se houver aproximadas
    └── <nome>-<termo>.pdf         ← páginas só aproximadas do mesmo PDF de origem
```

- **Nomes:** mesma regra da 001 dentro de cada pasta, com ` (2)`, ` (3)` para repetidos. A numeração é independente por pasta.
- **`--per-page`:** `<nome>-<termo>-p047.pdf`, nas duas pastas.
- **Página exata e aproximada ao mesmo tempo:** só na pasta principal.

## Resumo no console (acréscimos)

Sem a busca aproximada, nada muda em relação à 0.4.0. Com ela:

```
✔ 10.482 PDFs verificados · 1.048.200 páginas
✔ 3 páginas exatas em 2 PDFs
⚠ 2 páginas aproximadas em 1 PDF, revisar em aproximados\
→ Resultado em: C:\Processos\spdf_maria-jose_2026-12-10_1430
```

Linhas informativas, mostradas também com `--quiet`, quando for o caso:

```
ℹ Busca aproximada ligada pela configuração (fuzzy.enabled). Para desligar nesta busca: --no-fuzzy
ℹ Busca aproximada desligada nesta busca: não combina com --exact
ℹ Busca aproximada não se aplica a termos com menos de 3 letras
```

A última linha aparece para termos curtos com letras (ex.: `"jo"`). Para termos só com números (CPF, matrícula), não há linha: números são sempre exatos.

Sem exatas e com aproximadas, a linha de exatas é `✖ Nenhuma página exata`, seguida da linha de aproximadas. O código de saída é 0 (encontrou).

## `--dry-run`

```
Onde o termo aparece (simulação: nenhum arquivo foi gravado):
  2025\03-Marco\Folha\folha.pdf → página 47
  2025\04-Abril\Ponto\ponto_abril.pdf → páginas 3, 5 (aprox. 89%)
```

Cada página aproximada leva `(aprox. N%)` logo depois do número.

## Configuração (`spdf config`)

| Chave | Valores | Padrão | Opção que vence numa busca |
|---|---|---|---|
| `fuzzy.enabled` | sim/não | `não` | `--fuzzy` / `--no-fuzzy` |
| `fuzzy.threshold` | 0 a 100 | `85` | `--fuzzy-threshold` |

## Códigos de saída

Sem mudança. Encontrar só aproximadas conta como "encontrou" (0).
