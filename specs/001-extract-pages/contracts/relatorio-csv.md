# Contrato: `relatorio.csv`

**Feature**: [spec.md](../spec.md) (FR-024) | **Decisões**: [research.md R11](../research.md#r11-relatório-csv)

## Formato

| Propriedade | Valor |
|---|---|
| Nome | `relatorio.csv`, na raiz da pasta da execução |
| Codificação | UTF-8 **com BOM** (os acentos aparecem certos no Excel) |
| Separador | `;` (o Excel em português abre em colunas com duplo clique) |
| Aspas | Padrão do CSV: campos com `;`, aspas ou quebra de linha ficam entre aspas duplas, e aspas internas são duplicadas |
| Fim de linha | `\r\n` |
| Cabeçalho | Sempre presente, na primeira linha |
| Ordenação | Linhas `ok` primeiro, ordenadas por `arquivo_origem` e `pagina`; depois os não verificados, por `arquivo_origem` |

## Colunas (001)

| # | Coluna | Conteúdo | Vazio quando |
|---|---|---|---|
| 1 | `arquivo_origem` | Caminho **absoluto** do PDF de origem | nunca |
| 2 | `pagina` | Número da página (base 1) | linha de não verificado |
| 3 | `trecho_encontrado` | Trecho como aparece no PDF (espaços colapsados, até 120 caracteres) | linha de não verificado |
| 4 | `arquivo_gerado` | Nome do PDF gerado na pasta da execução (ex.: `folha-maria-jose (2).pdf`) | linha de não verificado |
| 5 | `situacao` | `ok` ou `não verificado: <motivo>` (ver `FailureReason` no [data-model](../data-model.md#filefailure)) | nunca |

## Exemplo

```csv
arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao
D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf;47;MARIA JOSÉ DA SILVA;folha-maria-jose.pdf;ok
D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf;82;MARIA JOSÉ DA SILVA;folha-maria-jose.pdf;ok
D:\RH\2025\04-Abril\Folha de Pagamento\folha.pdf;51;MARIA JOSÉ DA SILVA;folha-maria-jose (2).pdf;ok
D:\RH\2024\12-Dezembro\Folha\folha_dez.pdf;;;;não verificado: protegido por senha
D:\RH\2025\07-Julho\Ponto\ponto_jul.pdf;;;;não verificado: falha ao baixar do OneDrive
```

Como os PDFs gerados ficam numa pasta só e o nome não traz a pasta de origem, este relatório é **a referência de origem** de cada arquivo: `arquivo_gerado` aponta para o arquivo na pasta de resultado, e `arquivo_origem`, para de onde ele veio.

## Quando o relatório é (ou não é) gerado

| Situação | Relatório |
|---|---|
| Encontrou, sem `--no-report` | Gerado |
| Encontrou, com `--no-report` | Não gerado |
| Execução interrompida depois de criar a pasta da execução | Gerado com o que foi processado; os pendentes aparecem como `não verificado: não verificado (execução interrompida)` |
| Nada encontrado | Não gerado (não existe pasta da execução); as falhas aparecem no console |
| `--dry-run` | Não gerado |

## Evolução prevista (não faz parte da 001)

- **002:** coluna `via_ocr` (`sim`/`não`).
- **003:** colunas `tipo` (`exato`/`aproximado`) e `similaridade` (`0–100%`).

As novas colunas serão acrescentadas **depois** das existentes, para não quebrar quem já lê o arquivo.
