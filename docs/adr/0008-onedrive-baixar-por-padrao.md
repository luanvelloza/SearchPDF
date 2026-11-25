# ADR 0008 — Arquivos só na nuvem do OneDrive são baixados por padrão

- **Status:** Aceito
- **Data:** 2026-11-24

## Contexto

As pastas de trabalho são sincronizadas pelo OneDrive com "Arquivos sob Demanda": parte dos PDFs aparece na pasta, mas só é baixada quando algum programa a lê. A decisão inicial (constituição 1.0.0) era **pular** esses arquivos por padrão, para não baixar o OneDrive inteiro sem aviso. Na prática, isso faria a busca padrão ignorar parte do arquivo do RH, e um "não encontrado" poderia ser falso.

## Decisão

- Por padrão, arquivos só na nuvem são **baixados e verificados** como qualquer outro.
- Antes de começar, o programa **informa** quantos arquivos e quantos bytes serão baixados. É um aviso, sem pedir confirmação, para não travar o uso automatizado.
- `--skip-cloud` pula esses arquivos, que são listados como não verificados (código de saída `3`).
- Uma falha no download (sem internet, arquivo removido) torna o arquivo "não verificado", com o motivo.
- O download feito pelo OneDrive **não conta como alteração da entrada** (constituição, Princípio I): o conteúdo permanece idêntico. Muda só o estado de disponibilidade local.

## Consequências

**Positivas:**
- O resultado padrão cobre todo o arquivo, sem lacunas silenciosas.
- A funcionalidade 004 deixa de existir como etapa separada (incorporada à 001).

**Negativas / riscos:**
- A primeira execução sobre uma pasta pouco usada pode baixar muitos GB e demorar.
- Os arquivos baixados permanecem no disco depois da execução. Liberar espaço é uma ação manual no OneDrive.
- O teste de integridade (hash antes e depois) também provoca download. Os testes usam pastas locais, fora do OneDrive.

## Alternativas consideradas

- **Pular por padrão, com `--include-cloud` para baixar** (decisão anterior): substituída pelo risco de resultados incompletos por padrão.
- **Baixar com confirmação interativa:** rejeitada; travaria execuções automatizadas e incomodaria no uso cotidiano.
- **Devolver os arquivos à nuvem ao final ("liberar espaço" automático):** rejeitada por ora; mexer no estado de sincronização da entrada vai além da leitura. Pode ser reavaliada.
