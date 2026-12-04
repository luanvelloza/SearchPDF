# Quickstart: validar a busca aproximada

**Contratos**: [cli-fuzzy.md](contracts/cli-fuzzy.md), [relatorio-csv-fuzzy.md](contracts/relatorio-csv-fuzzy.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"      # instala o rapidfuzz
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
$env:SPDF_CONFIG_DIR = "C:\spdf-teste\config"
$env:SPDF_CACHE_DIR  = "C:\spdf-teste\cache"
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH3 --fuzzy   # + RH3\busca-aproximada
cd C:\spdf-teste
```

Para os cenários F2 a F8 e F10 a F12, use `-i .\RH3\busca-aproximada`. A massa ganha, entre outros: "MARlA JOSE DA SlLVA", "Maria José Silva", "MariaJose da Silva", "MARIA JOSE DA SOUZA" (outra pessoa), "Maria Josefa da Silva" e o mesmo PDF com uma página exata e outra aproximada.

## Cenários

| # | Comando | Esperado |
|---|---|---|
| F1 | `spdf e -t "maria jose da silva" -i .\RH3 -o .\a` | Igual à 0.4.0: só exatas, sem `aproximados\`; relatório com `tipo=exato` e `100%` |
| F2 | `spdf e -t "maria jose da silva" -i .\RH3 -o .\b --fuzzy` | `aproximados\` com as páginas mal lidas; "Souza" e "Josefa" **não** aparecem; o resumo mostra "páginas exatas" e "páginas aproximadas... revisar" |
| F3 | Abrir o `relatorio.csv` de F2 | Colunas `tipo` e `similaridade` no fim; `arquivo_gerado` das aproximadas com `aproximados\`; "MariaJose" e "Maria José Silva" com `aproximado` e `100%` |
| F4 | Conferir em F2 o PDF com uma página exata e outra aproximada | Dois arquivos com o mesmo nome: um na pasta principal e outro em `aproximados\` |
| F5 | `spdf e -t "123.456.789-09" -i .\RH3 -o .\c --fuzzy` | Só a página com o CPF igual; nenhuma pasta `aproximados\` |
| F6 | `spdf e -t "maria jose da silva" -i .\RH3 -o .\d --fuzzy --per-page` | PDFs de uma página nas duas pastas |
| F7 | `spdf e -t "maria jose da silva" -i .\RH3 --fuzzy --dry-run` | Tabela com `(aprox. N%)`; nada é criado |
| F8 | `spdf e -t "maria jose da silva" -i .\RH3 -o .\e --fuzzy --fuzzy-threshold 99` | Só as aproximadas de 100% (diferença só de espaço ou de conectivo) |
| F9 | `spdf e -t x -i .\RH3 --fuzzy --exact`, `--fuzzy --no-fuzzy` e `--fuzzy-threshold 90` sozinho | Código 2, mensagens do contrato |
| F10 | `spdf config set fuzzy.enabled sim`; depois `spdf e -t "maria jose da silva" -i .\RH3 -o .\f -q` | Busca aproximada ligada; linha "ligada pela configuração", também com `-q` |
| F11 | Com `fuzzy.enabled`: `spdf e ... -o .\g --no-fuzzy` e `spdf e ... -o .\h --exact` | Sem aproximados; no `--exact`, a linha "desligada nesta busca: não combina com --exact" |
| F12 | `spdf e -t "jo" -i .\RH3 -o .\i --fuzzy` | Linha "não se aplica a termos com menos de 3 letras"; só exatas |
| F13 | `spdf e -t "maria jose da silva" -i .\RH3 -o .\j --fuzzy --ocr` | Aproximadas também em páginas escaneadas (`via_ocr=sim`) |
| F14 | Hash da entrada antes e depois de tudo | Idêntico (SC-007) |

## Teste de aprovação (no escritório, com dados reais)

Mede o SC-006 com o mesmo lote e o mesmo gabarito da 002:

```powershell
.venv\Scripts\python scripts\fuzzy_approval.py C:\aprovacao\pdfs C:\aprovacao\gabarito.csv
```

A saída tem **só números**: quantos nomes do gabarito foram encontrados exatos, aproximados (com os limiares 80, 85 e 90) ou não encontrados, e quantos falsos positivos apareceram. Só essas métricas saem da máquina.

## Desfazer

```powershell
spdf config reset --all
Remove-Item Env:SPDF_CONFIG_DIR, Env:SPDF_CACHE_DIR
```
