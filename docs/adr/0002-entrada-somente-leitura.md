# ADR 0002 — Pasta de entrada somente leitura; saída nunca dentro da entrada

- **Status:** Aceito
- **Data:** 2026-11-24

## Contexto

Os PDFs de origem são documentos de RH que podem ser usados como prova em processos trabalhistas. Eles nunca podem ser alterados. Além disso, se resultados fossem gravados dentro da pasta de entrada, a busca seguinte encontraria os próprios resultados (recursão). Uma primeira ideia, um arquivo marcador dentro das pastas de resultado, foi rejeitada porque ainda criaria coisas dentro da entrada.

## Decisão

- A **pasta de entrada inteira** é somente leitura: nada é alterado, nada é criado dentro dela, nem temporariamente.
- Se a pasta de saída for igual à de entrada ou estiver dentro dela, a execução é **recusada antes de começar**, com mensagem explicativa e código de saída `2`.
- A comparação de caminhos é normalizada (absoluto, `..`, maiúsculas e minúsculas no Windows).
- Toda escrita passa por um único ponto (`export`, no processo principal), que consulta a trava (`InputGuard`) antes de gravar.
- Cache e arquivos auxiliares ficam em `%LOCALAPPDATA%\spdf`.

## Consequências

**Positivas:**
- O risco de alterar um documento original é eliminado por projeto, não por cuidado.
- O problema de encontrar resultados antigos deixa de existir.
- A regra é verificável por teste (hash antes e depois).

**Negativas:**
- Abrir o terminal na própria pasta do arquivo e rodar sem `--output` gera erro. Na prática, o uso normal é abrir o terminal onde se quer o resultado e apontar `--input` para o arquivo.

## Alternativas consideradas

- **Arquivo marcador nas pastas de resultado:** rejeitado (escreve dentro da entrada).
- **Saída padrão em `Documentos\spdf\`:** evitaria o erro, mas mandaria arquivos para um lugar que o usuário não escolheu, sem avisar. Preferiu-se a recusa explícita.
