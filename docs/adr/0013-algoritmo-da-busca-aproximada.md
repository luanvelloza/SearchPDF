# ADR 0013 — Algoritmo da busca aproximada e RapidFuzz como dependência

- **Status:** Aceito
- **Data:** 2026-12-03
- **Complementa:** [ADR 0007](0007-busca-aproximada-separada.md) (o que é aproximado e onde fica; este ADR decide **como** comparar)

## Contexto

O ADR 0007 decidiu que a busca aproximada é opcional, que os números são sempre exatos e que os resultados ficam separados em `aproximados\`. Faltava decidir como comparar:
- **O que recuperar:** os erros reais do OCR, como letras trocadas ("MARlA"), invertidas ("Mraia"), espaços quebrados ("Ma ria", "MariaJose") e conectivos ausentes ("Maria José Silva").
- **O que nunca aceitar:** a página de outra pessoa, como outro sobrenome ("Souza" por "Silva"), um nome maior ("Josefa" por "José") ou um dígito diferente.
- **Desempenho:** caber na meta de 1 milhão de páginas em até 30 minutos.

## Decisão

- **Biblioteca:** **RapidFuzz** (MIT, sem dependências, 6 MB) vira dependência obrigatória do núcleo. Ela é importada só quando a busca aproximada está ligada.
- **Ordem:** busca exata primeiro. Uma página exata nunca vira aproximada.
- **Formas compactas:** termo e página normalizados como na 001, **sem conectivos** (`de`, `da`, `do`, `das`, `dos`, `e`) e **sem espaços**. Assim, diferenças só de espaço ou de conectivo dão 100% de similaridade, mas continuam **aproximadas**.
- **Candidato:** o trecho mais parecido da página (`partial_ratio_alignment`), estendido até as palavras inteiras. Também são testadas as versões sem a palavra de cada ponta, porque uma letra faltando faz o alinhamento invadir a palavra vizinha.
- **Validação por palavra:** cada palavra do termo pode ter no máximo 0 diferença se tiver dígito, 1 até 5 letras e 2 acima. A inversão de letras vizinhas conta 1. Isso barra "Silva" / "Souza" mesmo com o nome inteiro parecido.
- **Iscas:** um candidato reprovado é descartado e a busca recomeça, até **5** tentativas por página. Assim um "Maria Josefa da Silva" na mesma página não esconde o "MARlA JOSE DA SlLVA" verdadeiro.
- **Termos curtos:** com menos de 3 letras, não há tolerância. Termos só com números ficam em silêncio, porque números já são sempre exatos.

## Consequências

**Positivas:**
- **Medido na implementação:**
  - 120 de 120 variações típicas de OCR encontradas (troca, inversão, falta e duas letras, espaço);
  - 0 de 20 sobrenomes trocados aceitos;
  - ~3 min de busca aproximada por 1 milhão de páginas, com 14 processos;
  - sem `--fuzzy`, nenhuma perda de desempenho.
- A pasta principal continua só com o texto como buscado (Princípio III).

**Negativas / riscos:**
- **Nomes parecidos de pessoas diferentes** ("Mario" / "Maria", "José" / "Josué") podem passar, porque ficam dentro da tolerância. É o risco aceito pelo ADR 0007: vão para `aproximados\`, com revisão recomendada no resumo.
- **Mais de 5 iscas na mesma página** fariam a página verdadeira não aparecer como aproximada. Isso é improvável e nunca a faz aparecer errada.
- **Uma dependência obrigatória a mais**, mantida enquanto tiver licença compatível e wheels para o Python suportado.

## Alternativas consideradas

- **`difflib`** (biblioteca padrão): sem alinhamento parcial eficiente e ~50× mais lento.
- **`python-Levenshtein`**: licença GPL, proibida pela constituição.
- **Só a similaridade do nome inteiro:** aceitaria sobrenomes diferentes perto do limiar.
- **Comparação por palavra com janelas fixas:** não tolera palavras juntadas ou separadas pelo OCR.
- **`token_set_ratio`:** ignora a ordem e aceitaria "Silva Maria".
