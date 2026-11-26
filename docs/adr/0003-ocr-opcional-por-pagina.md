# ADR 0003 — OCR desligado por padrão, por página, com motor plugável

- **Status:** Aceito; a escolha do motor foi **substituída** pelo [ADR 0011](0011-ocr-plugins-windows-padrao.md) (OCR do Windows padrão, RapidOCR alternativa, Tesseract descartado)
- **Data:** 2026-11-24

## Contexto

Parte dos PDFs é gerada por sistema (tem texto) e parte é escaneada (imagem, às vezes com uma camada de texto ruim feita pelo scanner). OCR custa de 1 a 3 segundos por página; aplicado a ~1 milhão de páginas, levaria dias. Os motores disponíveis variam em instalação e qualidade: OCR nativo do Windows, RapidOCR (via pip) e Tesseract (instalador externo).

## Decisão

- OCR **desligado por padrão**; ativado com `--ocr`.
- Decisão **por página**: o OCR só roda em páginas sem texto, com pouco texto (`--ocr-min-chars`) ou que são basicamente uma imagem. Páginas com texto adequado nunca passam por OCR.
- Quando a página tem os dois textos, a busca é feita nos dois; o OCR só soma resultados.
- Motor **plugável** (porta `OcrEngine` dentro de `extraction`, com adaptadores). O motor padrão será escolhido por um teste com cerca de 20 páginas escaneadas reais.
- O texto obtido por OCR fica em cache local (ver ADR 0005).

## Consequências

**Positivas:**
- O caso comum (PDFs com texto) é rápido e não exige instalação extra.
- Trocar ou acrescentar um motor não afeta o resto do pipeline.

**Negativas:**
- Sem `--ocr`, páginas escaneadas não são verificadas. Por isso, desde a 001, o resumo informa quantas páginas não tinham texto (Princípio III).

## Alternativas consideradas

- **OCR "por busca"** (refazer tudo com OCR se nada for encontrado): rejeitado. Gastaria horas para, em geral, não encontrar nada diferente nas páginas que já tinham texto.
- **Um único motor fixo:** rejeitado até que haja um teste com documentos reais.
- **Modelos de visão (LLMs locais):** lentos demais para o volume.
