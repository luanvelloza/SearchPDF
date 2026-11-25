# ADR 0007 — Busca aproximada separada dos exatos; números sempre exatos

- **Status:** Aceito
- **Data:** 2026-11-24

## Contexto

O OCR erra letras (`Luis` por `Luiz`), inverte (`Fernnado`) e quebra palavras (`Fer nando`). Uma busca aproximada recupera essas páginas, mas também traz falsos positivos perigosos: nomes de pessoas diferentes (`José` / `Josué`) e documentos com um dígito diferente (outro CPF, outra pessoa). No contexto de processos trabalhistas, uma página de outra pessoa anexada por engano é um problema sério.

## Decisão

- Busca aproximada **desligada por padrão** (`--fuzzy`), com limiar ajustável (`--fuzzy-threshold`, padrão 85).
- Tolerância **apenas em palavras com letras**; sequências numéricas exigem correspondência exata.
- Diferenças de espaçamento do OCR são toleradas.
- Resultados aproximados vão para a subpasta **`aproximados\`**, separados dos exatos, e o relatório mostra o trecho encontrado e a porcentagem.

## Consequências

**Positivas:**
- Recupera páginas que o OCR estragou, sem misturá-las com resultados confiáveis.
- O usuário sabe exatamente o que precisa revisar.

**Negativas:**
- Um mesmo PDF de origem pode gerar dois arquivos (exatas e aproximadas).
- Exige revisão manual dos aproximados.

## Alternativas consideradas

- **Fuzzy sempre ligado:** rejeitado pelo risco de falsos positivos silenciosos.
- **Fuzzy também em números:** rejeitado; um dígito de diferença é outra pessoa.
- **Misturar aproximados com exatos, só marcando no relatório:** rejeitado; fácil de anexar por engano.
