# Contrato: mudanças visíveis no `spdf` (005)

Comandos, opções e códigos de saída não mudam. Mudam só as mensagens abaixo: as da edição
([R9](../research.md#r9-edição-do-executável-e-motores)) e as dicas de instalação
([R15](../research.md#r15-mensagens-que-citavam-pip-install)).

## `spdf --version`

| Forma | Saída (código 0) |
|---|---|
| Instalação pelo Python e desenvolvimento | `spdf 0.9.0` (como hoje) |
| Executável | `spdf 0.9.0 (executável)` |

## `spdf ocr`

**Executável.** O RapidOCR não aparece na lista, e uma linha única vem depois dos motores:

```text
Motores de OCR:
  ✔ windows    pronto   (padrão)
  ℹ Outros motores de OCR (ex.: rapidocr) não vêm no executável: veja "Motores de OCR" no guia de instalação (INSTALACAO.md).
Texto guardado: 12,3 MB de 1,0 GB · 4.210 páginas
  windows    4.210 páginas  ≈ 12,3 MB
  C:\Users\...\AppData\Local\spdf\ocr-cache.sqlite3
  Contém texto de documentos (dados pessoais). Apague com: spdf ocr clear
```

- **A linha aparece uma vez,** só no `spdf ocr`: nunca no `extract`, no `find`, no `ocr fill`, no
  `ocr clear` nem no `config`.
- **Configuração com outro motor:** se `ocr.engine = rapidocr` estiver gravado, a linha
  `✖ rapidocr   não está instalado   (padrão, da configuração)` continua aparecendo como hoje,
  seguida da linha única. O código é 1, porque o motor em vigor não está pronto.
- **Uso do cache:** a linha de um motor com texto guardado continua aparecendo mesmo fora da
  edição (011, FR-004).

**Instalação pelo Python.** Sem a linha nova. Só muda a dica quando nenhum motor está instalado:

```text
Motores de OCR:
  nenhum motor instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).
```

## Motor pedido e não disponível

`--ocr-engine rapidocr` (no `extract`, no `find` ou no `ocr fill`), ou `ocr.engine = rapidocr`
com `--ocr`, recusa antes de começar com **código 2**, como hoje. No executável a mensagem ganha a
dica:

```text
✖ Motor de OCR desconhecido: rapidocr. Disponíveis: windows. Outros motores de OCR (ex.: rapidocr) não vêm no executável: veja "Motores de OCR" no guia de instalação (INSTALACAO.md).
```

O `ocr clear --ocr-engine rapidocr` continua aceitando o nome, mesmo no executável (011: apagar
não exige o motor instalado).

## Dica de instalação dos motores

A razão de "não pronto" muda nos dois motores:

| Motor | Antes | Depois |
|---|---|---|
| windows | `não está instalado. Instale com: pip install spdf[windows-ocr]` | `não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).` |
| rapidocr | `não está instalado. Instale com: pip install spdf[rapidocr]` | idem |

As outras razões não mudam: sem o idioma português, motor quebrado, API incompatível.

## Processos (`-w`)

Sem mudança visível. Com `-w N` e Ctrl+C, o executável se comporta igual à instalação pelo
Python, sem processos que sobrem.
