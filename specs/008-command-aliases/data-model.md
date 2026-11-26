# Data Model: Apelidos de subcomandos

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Esta funcionalidade não cria contratos de dados no pipeline (`shared/contracts.py` não muda). O único dado é o **mapa de apelidos**, uma constante da camada `cli`.

## ALIASES

| Apelido | Subcomando | Estado |
|---|---|---|
| `e` | `extract` | ativo |
| `f` | `find` | reservado (etapa 007) |
| `i` | `index` | reservado (etapa 006) |

**Regras:**
- Um apelido tem exatamente 1 letra, em minúscula.
- Cada apelido aponta para um único subcomando e **nunca muda de dono** (FR-008).
- Nenhum subcomando pode ter como nome uma letra do mapa.
- `check-ocr` e `clear-cache` não têm apelido (FR-006).
- Um apelido reservado cujo subcomando não existe resulta em erro de uso, código 2 (FR-005).
