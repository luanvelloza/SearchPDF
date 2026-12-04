# Contrato: `relatorio.csv` com busca aproximada

**Feature**: [spec.md](../spec.md) (FR-012) | Estende [002 relatorio-csv-ocr.md](../../002-ocr-cache/contracts/relatorio-csv-ocr.md)

## Colunas novas (acrescentadas no fim)

| # | Coluna | Conteúdo |
|---|---|---|
| 7 | `tipo` | `exato` ou `aproximado`; vazio nas linhas de não verificado |
| 8 | `similaridade` | Porcentagem inteira com `%` (`89%`); `100%` nas exatas; vazio nas linhas de não verificado |

As colunas existem **sempre**, com ou sem `--fuzzy`: sem ela, toda linha `ok` tem `exato` e `100%`. As 6 colunas anteriores mantêm posição e significado.

**`arquivo_gerado`:** o caminho relativo à pasta da execução. Para as aproximadas, inclui a subpasta: `aproximados\ponto_abril-maria-jose.pdf`.

**Ordenação:** a mesma da 001/002, por arquivo e página; exatas e aproximadas do mesmo arquivo ficam juntas, na ordem das páginas.

## Exemplo

```csv
arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao;via_ocr;tipo;similaridade
D:\RH\2025\03-Marco\Folha\folha.pdf;47;MARIA JOSÉ DA SILVA;folha-maria-jose.pdf;ok;não;exato;100%
D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;3;MARlA JOSE DA SlLVA;aproximados\ponto_abril-maria-jose.pdf;ok;sim;aproximado;86%
D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;5;Maria José Silva;aproximados\ponto_abril-maria-jose.pdf;ok;não;aproximado;100%
D:\RH\2024\12-Dezembro\Folha\folha_dez.pdf;;;;não verificado: protegido por senha;;;
```
