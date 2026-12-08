# ADR 0010 — Apelidos explícitos de uma letra para subcomandos

- **Status:** Aceito
- **Data:** 2026-11-25
- **Complementa:** [ADR 0006](0006-cli-subcomandos-em-ingles.md)

> **Atualização (0.8.0):** `check-ocr` e `clear-cache` viraram `spdf ocr` e `spdf ocr clear`, sem apelidos. Ver [ADR 0014](0014-comando-ocr.md).

## Contexto

O `spdf extract` é usado várias vezes por semana, e o usuário pediu um atalho (`spdf e`). O Typer não tem apelidos nativos. Há dois modelos comuns: apelidos fixos (como os do `git`) e correspondência por prefixo (qualquer começo único do nome).

## Decisão

- **Apelidos fixos, de uma letra**, definidos num único mapa em `src/spdf/cli/aliases.py`:
  - `e` → `extract`
  - `f` → `find` *(reservado, etapa 007)*
  - `i` → `index` *(reservado, etapa 006)*
- `check-ocr` e `clear-cache` não têm apelido.
- **Sem correspondência por prefixo** e sem variação de maiúsculas.
- A ajuda mostra o nome completo; a lista de comandos indica o atalho.
- O mapa faz parte do contrato da interface: a partir da `1.0.0`, remover ou reatribuir um apelido é quebra de compatibilidade (MAJOR).

## Consequências

**Positivas:**
- Atalho estável, que nunca fica ambíguo.
- As letras dos comandos futuros já estão garantidas.
- A mudança fica só na camada `cli`.

**Negativas:**
- Uma letra reservada não pode ser dada a outro comando, mesmo que ele surja antes.

## Alternativas consideradas

- **Prefixo automático:** rejeitado. Um comando novo (ex.: `export`) tornaria `spdf e` ambíguo para quem já o usa.
- **Registrar a função duas vezes com `hidden=True`:** duplica as opções e mostraria `spdf e` nas mensagens de uso.
