# ADR 0014 — Comando `spdf ocr` agrupa os utilitários do OCR

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

Desde a 0.3.0, o OCR tinha dois utilitários soltos na raiz da CLI: `spdf check-ocr` (motores e uso do texto guardado) e `spdf clear-cache` (apaga o texto guardado). A etapa 011 acrescenta mais dois pedidos:
- **Ver e apagar por motor:** o cache guarda o texto de cada motor separado (chave caminho + página + motor), mas não havia como ver quanto cada motor ocupa nem apagar só um deles, por exemplo depois de atualizar o RapidOCR.
- **Preencher antes:** passar o OCR de uma vez numa pasta grande, à noite, para as buscas com `--ocr` ficarem rápidas depois. Até aqui, o jeito era um `find --ocr` com um termo impossível, sem estimativa nem amostra de tempo e com um resumo de "páginas encontradas".

O `spdf config` (ADR 0012) já mostrou o padrão de um grupo: o comando sozinho mostra a situação, e os subcomandos agem.

## Decisão

- **Grupo `spdf ocr`**, no padrão do `config` e sem atalho de uma letra:
  - `spdf ocr`: motores, o padrão em vigor e o uso do texto guardado, no total e por motor (inclusive motores que não estão mais instalados);
  - `spdf ocr clear [--ocr-engine MOTOR]`: apaga tudo, como o `clear-cache`, ou só o texto de um motor, compactando o arquivo. Funciona com o cache aberto por outra execução: apaga por dentro do arquivo e avisa se não conseguiu compactar;
  - `spdf ocr fill`: levantamento sem OCR → conferência do teto (90%, o nível que o descarte mantém) → amostra de tempo → preenchimento. Usa a regra de "precisa de OCR" e o leitor do `extract`, então guarda exatamente o texto que o `extract --ocr` guardaria. O `--dry-run` para depois da amostra.
- **Os nomes antigos saem sem apelidos:** o programa ainda não foi publicado. `check-ocr` e `clear-cache` passam a dar o erro de comando desconhecido, e um teste de arquitetura impede que voltem a ser citados no código.
- **Arquitetura:** nada novo. O `fill` é mais um pipeline no `search` (`fill_pipeline.py`), que compõe os filtros de sempre; as consultas novas ao SQLite ficam no `OcrCache`, o único que conhece o esquema (sem mudança de esquema); a saída fica no `report`; as regras (teto, amostra, nomes aceitos no `clear`) ficam no `search`, para a futura interface de janela.
- **A versão do motor não invalida o texto guardado:** o texto vale enquanto o arquivo, o motor, o DPI e a orientação não mudarem. Quem quiser refazer depois de atualizar um motor usa `spdf ocr clear --ocr-engine MOTOR`, que o resumo do `fill` lembra.

## Consequências

**Positivas:**
- O `--help` principal fica com quatro comandos: `extract`, `find`, `config` e `ocr`.
- O usuário vê quanto cada motor ocupa e apaga só o que quer, inclusive o texto de um motor desinstalado.
- Preencher o cache tem estimativa de volume e de tempo antes de começar e nunca passa do teto em silêncio.

**Negativas / riscos:**
- Quem usava `check-ocr` ou `clear-cache` recebe "comando desconhecido". Aceitável antes da primeira publicação (ver ADR 0006 e 0010).
- A estimativa de volume usa padrões medidos (2 KB por página, arquivo 2 × o texto) até o cache ter 50 páginas do motor; o tempo estimado divide pelos processos e é otimista para o motor do Windows. As duas aparecem como "cerca de".
- O descarte continua só no fim da execução: durante um `fill` longo, o arquivo pode passar do teto temporariamente.

## Alternativas consideradas

- **Manter `check-ocr` e `clear-cache` como apelidos:** rejeitado. Manteria dois jeitos de fazer a mesma coisa num programa que ainda não tem usuários de versões antigas.
- **Preencher com o `find` e um termo impossível:** rejeitado. Sem estimativa, sem amostra e com um resumo que fala de páginas encontradas.
- **Descartar durante o `fill`:** rejeitado. Mais complexo e sem ganho, já que o texto novo é sempre o mais recente.
- **Invalidar o texto quando a versão do motor muda:** rejeitado. O motor do Windows é atualizado pelo próprio Windows, sem versão confiável, e o texto antigo continua útil; refazer é uma decisão do usuário.
