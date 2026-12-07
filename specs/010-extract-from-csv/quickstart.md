# Quickstart: validar o `spdf extract --from-csv`

**Contratos**: [cli-extract-from-csv.md](contracts/cli-extract-from-csv.md),
[lista-csv-leitura.md](contracts/lista-csv-leitura.md) | **Modelo**: [data-model.md](data-model.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
$env:SPDF_CONFIG_DIR = "C:\spdf-teste\config"
$env:SPDF_CACHE_DIR  = "C:\spdf-teste\cache"
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH10 --fuzzy
cd C:\spdf-teste
spdf find -t "maria jose" -i .\RH10 --csv .\listas\lista.csv
spdf find -t "maria jose da silva" -i .\RH10\busca-aproximada --fuzzy --csv .\listas\aprox.csv
```

## Cenários

| # | Comando / ação | Esperado |
|---|---|---|
| L1 | Abrir `listas\lista.csv` | 8 colunas; a última é `modo` = `tolerante` em todas as linhas |
| L2 | `spdf e --from-csv .\listas\lista.csv -o .\saida` e `spdf e -t "maria jose" -i .\RH10 -o .\saida` | As duas pastas `spdf_maria-jose_*` com os mesmos PDFs e as mesmas páginas (SC-001); código 3 no `-t` (a massa tem PDFs com senha) e 0 na lista (as linhas não verificadas pelo `find` são ignoradas e informadas, sem mudar o código: data-model, R13) |
| L3 | Apagar no Excel 2 linhas `ok` de `lista.csv`, salvar como "CSV (separado por vírgulas)" e repetir L2 com a lista | PDFs sem essas 2 páginas; acentos dos caminhos corretos (SC-004) |
| L4 | `spdf e --from-csv .\listas\aprox.csv -o .\saida` | As aproximadas em `aproximados\`; "Souza" e "Josefa" fora |
| L5 | Copiar `RH10` para `RH10b`, gerar a lista de `RH10b`, trocar um PDF listado por outro sem o nome, extrair | A página trocada não é extraída; resumo "não conferem mais"; linha no `relatorio.csv`; código 3 (SC-003) |
| L6 | Acrescentar à lista: uma linha com página `999`, uma com `abc`, uma com arquivo inexistente, uma vazia e uma repetida | As boas extraídas; o resumo lista as inválidas com o número da linha; repetida informada; código 3 (SC-005) |
| L7 | Acrescentar uma linha com `joao pereira` | Código 2: "mais de um termo", com a contagem; nada criado |
| L8 | Trocar o `modo` de uma linha para `regex` | Código 2: "mais de um modo" |
| L9 | `spdf e --from-csv .\listas\lista.csv -t "maria"` e com `-i .\RH10` | Código 2 nas duas |
| L10 | `spdf e --from-csv .\listas\lista.csv -o .\RH10\2025` (pasta de um PDF listado) | Código 2: saída dentro da pasta de um PDF da lista |
| L11 | `spdf e --from-csv .\listas\lista.csv --dry-run` | Lista do que seria extraído; nada criado |
| L12 | `spdf e --from-csv .\listas\lista.csv --per-page -o .\saida` | Um PDF por página (`-pNNN`) |
| L13 | `spdf find -t "\d{3}\.\d{3}" -i .\RH10 --regex --csv .\listas\re.csv`; depois `spdf e --from-csv .\listas\re.csv -o .\saida` sem `--regex` | Modo regex lido da coluna; páginas conferem; resumo "modo regex (coluna modo)" |
| L14 | Lista sem a coluna `modo` (apagar a coluna 8 de `re.csv`): extrair sem opção e com `--regex` | Sem opção: as páginas não conferem; com `--regex`: conferem |
| L15 | Lista com página escaneada (`via_ocr=windows`, gerada com `--ocr`): extrair sem `--ocr` | OCR só nessas páginas, com o motor da lista (o resumo conta as reaproveitadas do cache); com `--no-ocr`, não conferem, motivo "OCR desligado" |
| L16 | Conferir `RH10` e `listas\` (hash antes e depois) | Nada criado nem alterado (SC-006) |

## Desempenho (SC-002)

```powershell
.venv\Scripts\python -m pytest tests\benchmark -m benchmark -k from_csv -s
```

Esperado: lista de 1.000 páginas em PDFs de 500 páginas extraída em ≤ 1 min.
