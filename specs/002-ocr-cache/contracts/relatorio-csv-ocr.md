# Contrato: `relatorio.csv` com OCR

**Feature**: [spec.md](../spec.md) (FR-019, FR-021) | Estende [001 relatorio-csv.md](../../001-extract-pages/contracts/relatorio-csv.md)

## Coluna nova (acrescentada no fim)

| # | Coluna | Conteúdo |
|---|---|---|
| 6 | `via_ocr` | `sim` se a página foi encontrada só no texto do OCR; `não` caso contrário; vazio nas linhas de não verificado. **Desde 0.7.0** (010), no lugar de `sim` vem o nome do motor que leu a página (`windows`, `rapidocr`) |

A coluna existe **sempre**, com ou sem `--ocr` (sem `--ocr`, todas as linhas `ok` têm `não`). Assim o formato do arquivo não muda conforme as opções. As 5 colunas da 001 mantêm posição e significado.

## Linhas de falha de OCR

Uma linha por página que falhou no OCR:

```csv
D:\RH\2023\05-Maio\Ponto\ponto_mai.pdf;3;;;não verificado: falha no OCR;
```

Mesma ordenação da 001: linhas `ok` por arquivo e página; depois as de não verificado (arquivos inteiros e páginas com falha de OCR), por arquivo e página.

## Exemplo

```csv
arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao;via_ocr
D:\RH\2025\03-Marco\Folha\folha.pdf;47;MARIA JOSÉ DA SILVA;folha-maria-jose.pdf;ok;não
D:\RH\2025\03-Marco\Ponto\ponto_marco.pdf;2;MARIA JOSE DA SILVA;ponto_marco-maria-jose.pdf;ok;sim
D:\RH\2023\05-Maio\Ponto\ponto_mai.pdf;3;;;não verificado: falha no OCR;
D:\RH\2024\12-Dezembro\Folha\folha_dez.pdf;;;;não verificado: protegido por senha;
```
