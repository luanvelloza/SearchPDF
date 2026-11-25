# ADR 0005 — Sem índice no MVP; cache de OCR preparado para evoluir

- **Status:** Aceito
- **Data:** 2026-11-24

## Contexto

Um índice (texto de todas as páginas guardado num banco local, com busca textual) tornaria buscas repetidas quase instantâneas. Em compensação, traz complexidade: atualização incremental, risco de índice desatualizado, regras de busca diferentes entre índice e texto, e um arquivo com **dados pessoais de todos os funcionários** reunidos num só lugar (LGPD). Sem medição, não se sabe se a busca direta (estimada em 5 a 15 minutos para ~1 milhão de páginas com texto) é lenta demais para o uso real.

## Decisão

- O MVP (001) faz **busca direta**, sem índice e sem cache de texto.
- O cache de OCR (002) nasce em **SQLite**, com uma tabela de texto por página (arquivo, página, texto, origem), no perfil do usuário. Isso torna um índice futuro uma evolução, não uma reescrita.
- O índice (006) só entra se a **medição** da 001 e da 002 mostrar necessidade (Princípio VII).
- Se existir, o índice serve apenas para **filtrar candidatos**; a decisão final usa a mesma regra de comparação da busca direta, para que o resultado seja idêntico com ou sem índice.

## Consequências

**Positivas:**
- MVP mais simples e entregue antes.
- Nenhum arquivo concentrado de dados pessoais existe enquanto não for necessário.

**Negativas:**
- Cada execução do MVP relê todos os PDFs.

## Alternativas consideradas

- **Índice desde o início:** rejeitado por antecipar complexidade sem medição.
- **Cache de texto de todas as páginas já no MVP:** adiado pelo mesmo motivo e pela questão da LGPD.
