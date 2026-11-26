# Contrato: apelidos de subcomandos

**Feature**: [spec.md](../spec.md) | Complementa [001 cli-extract.md](../../001-extract-pages/contracts/cli-extract.md)

## Mapa

| Chamada | Equivale a | Desde |
|---|---|---|
| `spdf e ...` | `spdf extract ...` | 0.2.0 |
| `spdf f ...` | `spdf find ...` | reservado; ativo quando a etapa 007 for entregue |
| `spdf i ...` | `spdf index ...` | reservado; ativo quando a etapa 006 for entregue |

## Comportamento

| Entrada | Saída | Código |
|---|---|---|
| `spdf e <opções>` | Idêntica a `spdf extract <opções>` (arquivos, relatório, console, código) | o mesmo do `extract` |
| `spdf e --help` | Ajuda do `extract`, com `Usage: spdf extract [OPTIONS]` | 0 |
| `spdf --help` | Lista de comandos; o `extract` diz "Atalho: spdf e." | 0 |
| `spdf f`, `spdf i` (antes das etapas 007/006) | Erro de uso: comando inexistente | 2 |
| `spdf ex`, `spdf ext`, `spdf E` | Erro de uso: comando inexistente (sem prefixo, sem maiúsculas) | 2 |

## Estabilidade

O mapa faz parte do contrato da interface. A partir da `1.0.0`, remover ou reatribuir um apelido é quebra de compatibilidade (MAJOR).
