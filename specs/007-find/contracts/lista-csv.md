# Contrato: lista do `find` (`--csv`)

**Feature**: [spec.md](../spec.md) (FR-013 a FR-017, FR-020) | Consumida pela etapa 010 (`spdf extract --from-csv`)

Este formato é um **contrato estável**: a etapa 010 vai lê-lo, e quem edita a lista no Excel também depende dele. Colunas novas só podem ser acrescentadas **no fim**.

## Formato

- **Codificação:** UTF-8 **com BOM**, separador `;`, fim de linha `\r\n`, campos com `;`, aspas ou quebra de linha entre aspas, como no `relatorio.csv`.
- **Cabeçalho**, sempre o mesmo:

```
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao
```

| # | Coluna | Conteúdo |
|---|---|---|
| 1 | `termo` | O termo como digitado em `-t` |
| 2 | `arquivo` | Caminho **completo** do PDF de origem |
| 3 | `pagina` | Número da página (1, 2, ...). **Vazio** no `--files-only` e nos não verificados de arquivo inteiro |
| 4 | `tipo` | `exato` ou `aproximado`; vazio nos não verificados |
| 5 | `similaridade` | `100%`, `89%`...; vazio nos não verificados |
| 6 | `via_ocr` | `sim` ou `não`; vazio nos não verificados |
| 7 | `situacao` | `ok` ou `não verificado: <motivo>` |

**Linhas:**
- **Encontradas:** uma linha `ok` por página. No `--files-only`, uma por PDF, com a página vazia.
- **Não verificadas:** uma linha por arquivo não verificado (`protegido por senha`, `arquivo corrompido ou inválido`, `só na nuvem (pulado com --skip-cloud)`, `execução interrompida`...) e uma por página com falha de OCR.
- **Ordem:** primeiro as linhas `ok`, por caminho e página; depois as não verificadas, por caminho e página.

## Exemplos

**Busca completa:**

```csv
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;1;exato;100%;não;ok
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;4;exato;100%;não;ok
maria jose da silva;D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;30;aproximado;89%;sim;ok
maria jose da silva;D:\RH\2023\senha.pdf;;;;;não verificado: protegido por senha
```

**`--files-only`:**

```csv
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;;exato;100%;não;ok
maria jose da silva;D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;;aproximado;89%;sim;ok
```

## Destino

- **Caminho:** o informado em `--csv`. A pasta é criada se não existir.
- **Pasta em vez de arquivo:** se `--csv` for uma pasta existente, ou terminar em `\`, a lista é criada dentro dela como `lista-<termo>.csv` (o termo segue a regra dos nomes de PDF: `lista-maria-jose.csv`; com `--regex`, `lista-regex.csv`).
- **Pasta de entrada:** o arquivo nunca fica dentro dela; isso é recusado antes de começar.
- **Nome ocupado:** o arquivo **nunca é sobrescrito**. Usa-se `lista (2).csv`, `lista (3).csv`..., e o resumo mostra o caminho realmente gravado.
- **Falha ao gravar:** a busca não se perde; a tabela aparece, o resumo diz o motivo e o código é 3.
- **Sem resultados e sem falhas:** o arquivo é gravado só com o cabeçalho.

## Para a etapa 010

- **Linhas usadas:** as `ok` com `pagina` preenchida são as páginas a extrair.
- **`pagina` vazia com `situacao=ok`:** veio do `--files-only`, e a 010 decide o que fazer (por exemplo, buscar de novo no PDF).
- **Linhas não verificadas:** são informativas.
- **Edição à mão:** apagar linhas é o uso esperado (revisar a lista antes de extrair).
