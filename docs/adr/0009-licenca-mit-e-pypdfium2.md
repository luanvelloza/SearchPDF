# ADR 0009 — Licença MIT e pypdfium2 no lugar do PyMuPDF

- **Status:** Aceito
- **Data:** 2026-11-24
- **Substitui:** [ADR 0004](0004-pymupdf.md)

## Contexto

O searchPDF será publicado como **open source**. O ADR 0004 escolheu o PyMuPDF, licenciado sob **AGPL-3.0** (ou licença comercial paga). O entendimento da Artifex, dona do PyMuPDF, é que qualquer programa que o utilize também precisa ser AGPL. Isso obrigaria o searchPDF a ser AGPL e impediria uma licença permissiva, que permite uso irrestrito inclusive em software fechado.

## Decisão

- O searchPDF é licenciado sob **MIT**.
- A biblioteca de PDF passa a ser o **pypdfium2** (bindings Python do PDFium, o motor de PDF do Chrome), licenciado sob Apache-2.0/BSD-3-Clause, compatível com MIT. Ele cobre as três necessidades:
  1. extrair o texto das páginas;
  2. importar páginas selecionadas para um documento novo e salvá-lo;
  3. renderizar páginas como imagem (para o OCR, etapa 002).
- Toda dependência nova deve ter licença compatível com MIT (regra incluída na constituição 2.1.0).

## Consequências

**Positivas:**
- Qualquer pessoa ou empresa pode usar, modificar e redistribuir o searchPDF.
- Continua sendo uma única biblioteca para ler, copiar páginas e renderizar.
- O PDFium é amplamente testado (usado no Chrome) e rápido para extrair texto.

**Negativas / riscos:**
- A API do pypdfium2 é mais baixo nível que a do PyMuPDF. Exige liberar recursos explicitamente (`close()`) e tem menos utilidades prontas.
- O PDFium **não é thread-safe**. Não afeta o projeto, que paraleliza com **processos** (ver ARQUITETURA §7), mas proíbe paralelismo com threads sobre a mesma instância.
- O desempenho de extração precisa ser confirmado no benchmark da 001.
- A compatibilidade com o Python 3.14 deve ser confirmada no `/speckit-plan` da 001.

## Alternativas consideradas

- **Manter PyMuPDF e licenciar o searchPDF como AGPL-3.0:** viável e ainda open source, mas obriga derivados a serem AGPL e afasta usos corporativos. Rejeitado por preferência por uma licença permissiva.
- **Licença comercial do PyMuPDF:** incompatível com a distribuição open source gratuita.
- **pypdf (BSD):** licença permissiva e Python puro, mas bem mais lento para extrair texto em grande volume e sem renderização para OCR.
- **pdfplumber / pdfminer.six (MIT):** lentos para o volume e sem renderização.
