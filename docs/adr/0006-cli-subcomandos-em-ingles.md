# ADR 0006 — CLI com subcomandos e opções nomeadas em inglês

- **Status:** Aceito
- **Data:** 2026-11-24

> **Atualização (0.8.0):** `check-ocr` e `clear-cache` viraram `spdf ocr` e `spdf ocr clear`, sem apelidos. Ver [ADR 0014](0014-comando-ocr.md).

## Contexto

A primeira versão da interface usava argumentos posicionais (`spdf "termo" "pasta"`). Com isso, vários termos e modos futuros (`find`, `index`) ficavam ambíguos: `spdf index` seria indexar ou buscar a palavra "index"? Também era preciso escolher um idioma para as opções.

## Decisão

- **Subcomandos**, cada um correspondendo a um pipeline (ver ADR 0001): `spdf extract` (001), `spdf check-ocr` e `spdf clear-cache` (002), `spdf index` (006), `spdf find` (007).
- **Opções nomeadas**: `--target`/`-t` (obrigatória), `--input`/`-i` e `--output`/`-o` (padrão: pasta atual).
- Todas as opções em **inglês**.
- Tudo o que é gerado para o usuário ler (pasta de resultado, `relatorio.csv`, colunas, `aproximados\`) em **português**.
- Um termo por execução no MVP.
- Comando chamado `spdf`.

## Consequências

**Positivas:**
- Comandos autoexplicativos e sem ambiguidade; cada subcomando tem um `--help` só com o que se aplica a ele.
- Adicionar modos não muda a forma de usar os existentes.

**Negativas:**
- Uma palavra a mais no uso principal (`spdf extract ...`).

## Alternativas consideradas

- **Argumentos posicionais:** mais curtos, mas ambíguos com modos e vários termos.
- **Comando único com flags de modo** (`--find-only`, `--build-index`): o `--help` misturaria opções que só valem em um modo.
- **Opções em português:** descartado por preferência do usuário; misturar idiomas nas opções foi evitado.
