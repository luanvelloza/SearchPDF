# Contrato: lista do `find` (`--csv`)

**Feature**: [spec.md](../spec.md) (FR-013 a FR-017, FR-020) | Lida pelo `spdf extract --from-csv` (etapa 010, desde 0.7.0)

Este formato é um **contrato estável**: o `extract --from-csv` o lê, e quem edita a lista no Excel também depende dele. Colunas novas só podem ser acrescentadas **no fim**.

## Formato

- **Codificação:** UTF-8 **com BOM**, separador `;`, fim de linha `\r\n`, campos com `;`, aspas ou quebra de linha entre aspas, como no `relatorio.csv`.
- **Cabeçalho**, sempre o mesmo:

```
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo
```

| # | Coluna | Conteúdo |
|---|---|---|
| 1 | `termo` | O termo como digitado em `-t` |
| 2 | `arquivo` | Caminho **completo** do PDF de origem |
| 3 | `pagina` | Número da página (1, 2, ...). **Vazio** no `--files-only` e nos não verificados de arquivo inteiro |
| 4 | `tipo` | `exato` ou `aproximado`; vazio nos não verificados |
| 5 | `similaridade` | `100%`, `89%`...; vazio nos não verificados |
| 6 | `via_ocr` | Nome do motor que leu a página (`windows`, `rapidocr`) ou `não`; vazio nos não verificados. **Desde 0.7.0**; antes, `sim` ou `não`. O `extract --from-csv` reconfere a página com esse motor |
| 7 | `situacao` | `ok` ou `não verificado: <motivo>` |
| 8 | `modo` | Como a busca foi feita: `tolerante` (padrão), `exato` (`--exact`) ou `regex` (`--regex`). Em todas as linhas. **Desde 0.7.0**; listas anteriores não têm a coluna |

**Linhas:**
- **Encontradas:** uma linha `ok` por página. No `--files-only`, uma por PDF, com a página vazia.
- **Não verificadas:** uma linha por arquivo não verificado (`protegido por senha`, `arquivo corrompido ou inválido`, `só na nuvem (pulado com --skip-cloud)`, `execução interrompida`...) e uma por página com falha de OCR.
- **Ordem:** primeiro as linhas `ok`, por caminho e página; depois as não verificadas, por caminho e página.

## Exemplos

**Busca completa:**

```csv
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;1;exato;100%;não;ok;tolerante
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;4;exato;100%;não;ok;tolerante
maria jose da silva;D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;30;aproximado;89%;rapidocr;ok;tolerante
maria jose da silva;D:\RH\2023\senha.pdf;;;;;não verificado: protegido por senha;tolerante
```

**`--files-only`:**

```csv
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo
maria jose da silva;D:\RH\2025\03-Marco\Folha\folha.pdf;;exato;100%;não;ok;tolerante
maria jose da silva;D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;;aproximado;89%;rapidocr;ok;tolerante
```

## Destino

- **Caminho:** o informado em `--csv`. A pasta é criada se não existir.
- **Pasta em vez de arquivo:** se `--csv` for uma pasta existente, ou terminar em `\`, a lista é criada dentro dela como `lista-<termo>.csv` (o termo segue a regra dos nomes de PDF: `lista-maria-jose.csv`; com `--regex`, `lista-regex.csv`).
- **Pasta de entrada:** o arquivo nunca fica dentro dela; isso é recusado antes de começar.
- **Nome ocupado:** o arquivo **nunca é sobrescrito**. Usa-se `lista (2).csv`, `lista (3).csv`..., e o resumo mostra o caminho realmente gravado.
- **Falha ao gravar:** a busca não se perde; a tabela aparece, o resumo diz o motivo e o código é 3.
- **Sem resultados e sem falhas:** o arquivo é gravado só com o cabeçalho.

## Leitura pelo `extract --from-csv` (010)

- **Linhas usadas:** as `ok` com `pagina` preenchida são as páginas a extrair, reconferidas no `modo` da lista.
- **`pagina` vazia com `situacao=ok`:** veio do `--files-only`; o PDF inteiro é buscado de novo.
- **Linhas não verificadas:** são ignoradas, e o resumo as conta.
- **Edição à mão:** apagar linhas é o uso esperado (revisar a lista antes de extrair); acrescentar linhas também funciona.
- **Tolerâncias** (lista regravada pelo Excel, colunas em outra ordem, linhas inválidas): ver o [contrato de leitura](../../010-extract-from-csv/contracts/lista-csv-leitura.md).
