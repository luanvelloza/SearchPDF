# ADR 0001 — Estilo pipeline (pipes and filters) em um único programa

- **Status:** Aceito
- **Data:** 2026-11-24

## Contexto

O `spdf` é uma aplicação de console, usada por uma pessoa numa máquina, que processa um grande volume de PDFs numa sequência fixa: encontrar os arquivos, extrair o texto, comparar com o termo e gerar o resultado. Há planos de outros modos que reaproveitam boa parte desse fluxo (`find`, `index`).

A ideia inicial era um **monolito modular**, para fugir das camadas técnicas tradicionais.

## Decisão

Adotar o estilo **pipeline (pipes and filters)**, implantado como **um único programa**:

- **Filtros:** `discovery` (produtor), `extraction` (transformador), `matching` (testador), `export` e `report` (consumidores).
- **Pipes:** contratos imutáveis em `shared` e o orquestrador `search`, que monta um pipeline por subcomando.
- Filtros não se conhecem; regras de dependência verificadas por teste (import-linter).
- Ports & adapters apenas dentro de `extraction`, para os motores de OCR.

## Consequências

**Positivas:**
- Novos modos (`find`, `index`) são novas composições dos mesmos filtros, sem alterar os existentes.
- Cada filtro é testável isoladamente, com entradas e saídas simples.
- O paralelismo por PDF encaixa naturalmente (cada worker roda extraction → matching).

**Negativas / riscos:**
- Particionamento técnico: uma mudança que atravesse todas as etapas (ex.: um novo dado no `Match`) toca vários filtros e os contratos.
- O orquestrador concentra a composição; precisa permanecer fino.

## Alternativas consideradas

- **Monolito modular:** particiona por domínio. Descartado porque o `spdf` tem **um único domínio**; os "módulos de domínio" acabariam sendo as próprias etapas do pipeline, só que com um rótulo que não corresponde à estrutura real.
- **Camadas técnicas** (models/services/utils): espalha cada capacidade (ex.: OCR) por várias pastas e dificulta trocar uma peça.
- **Microkernel:** os motores de OCR lembram plug-ins, mas é uma variação local, resolvida com ports & adapters dentro de um filtro. Não justifica o estilo inteiro.
