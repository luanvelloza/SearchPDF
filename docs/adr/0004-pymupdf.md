# ADR 0004 — PyMuPDF para ler texto e montar os PDFs

- **Status:** Substituído por [ADR 0009](0009-licenca-mit-e-pypdfium2.md) (a licença AGPL é incompatível com publicar o searchPDF sob licença permissiva)
- **Data:** 2026-11-24

## Contexto

O `spdf` precisa: (1) extrair o texto de cerca de 1 milhão de páginas com rapidez; (2) copiar páginas selecionadas para um documento novo, sem alterar o original; (3) no futuro, renderizar páginas como imagem para OCR.

## Decisão

Usar **PyMuPDF** para as três tarefas.

## Consequências

**Positivas:**
- Extração de texto significativamente mais rápida que alternativas em Python puro.
- Uma única biblioteca cobre leitura, cópia de páginas para documento novo e renderização para OCR.
- Distribuído como wheel pelo pip, sem programa externo.

**Negativas / riscos:**
- Licença **AGPL** (ou comercial). Sem problema para uso interno; precisa ser reavaliada se o `spdf` for distribuído a terceiros.
- A compatibilidade com o Python 3.14 deve ser confirmada no `/speckit-plan` da 001. Se faltar, usar Python 3.13.

## Alternativas consideradas

- **pypdf:** puro Python e licença permissiva, mas bem mais lento para extrair texto em grande volume.
- **pdfplumber / pdfminer.six:** bons para layout e tabelas, lentos para o volume.
- **pikepdf:** ótimo para manipular a estrutura do PDF, mas não extrai texto.
