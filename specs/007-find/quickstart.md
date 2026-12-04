# Quickstart: validar o `spdf find`

**Contratos**: [cli-find.md](contracts/cli-find.md), [lista-csv.md](contracts/lista-csv.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
$env:SPDF_CONFIG_DIR = "C:\spdf-teste\config"
$env:SPDF_CACHE_DIR  = "C:\spdf-teste\cache"
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH4 --fuzzy
cd C:\spdf-teste
```

## Cenários

| # | Comando | Esperado |
|---|---|---|
| D1 | `spdf find -t "maria jose" -i .\RH4` | Tabela com uma linha por página (caminho completo e página), ordenada; resumo; código 3 (a massa tem PDFs com senha e corrompidos, listados no resumo) |
| D2 | Conferir a pasta `C:\spdf-teste` depois de D1 | Nada novo foi criado |
| D3 | `spdf e -t "maria jose" -i .\RH4 --dry-run` | As **mesmas** páginas de D1 (SC-001) |
| D4 | `spdf f -t "maria jose" -i .\RH4` | Idêntico a D1 |
| D5 | `spdf find -t "maria jose" -i .\RH4 --csv .\listas\lista.csv` duas vezes | `listas\lista.csv` e depois `listas\lista (2).csv`; o resumo mostra o nome usado; o CSV abre no Excel com as 7 colunas e as linhas de não verificados |
| D6 | `spdf find -t "maria jose" -i .\RH4 --csv .\RH4\lista.csv` | Código 2; nada criado |
| D7 | `spdf find -t "maria jose da silva" -i .\RH4\busca-aproximada --fuzzy` | Colunas Tipo e Similaridade; aproximadas em amarelo; "Souza" e "Josefa" fora |
| D8 | `spdf find -t "maria jose" -i .\RH4 --ocr` | Linhas das páginas escaneadas com a marca de OCR |
| D9 | `spdf config set fuzzy.enabled sim`; `spdf find -t "maria jose da silva" -i .\RH4\busca-aproximada`; depois com `--no-fuzzy` | Busca aproximada ligada pela configuração (linha no resumo); com `--no-fuzzy`, sem aproximadas. Depois: `spdf config reset --all` |
| D10 | `spdf find -t "maria jose" -i .\RH4 --files-only` e com `--csv .\listas\arquivos.csv` | Uma linha por PDF com a 1ª página; no CSV, `pagina` vazia |
| D11 | `spdf find -t "maria jose" -i .\RH4 > saida.txt` | `saida.txt` legível, sem códigos de cor |
| D12 | `spdf find -t "nome-que-nao-existe" -i .\RH4\busca-aproximada` | "Nenhuma página encontrada"; código 1 |
| D13 | `spdf find -t x -i .\RH4 -o .\saida` e `--dry-run` | Código 2 (opções do `extract` que o `find` não tem) |
| D14 | Ctrl+C no meio de uma busca grande com `--csv` | A tabela e o CSV com o que já foi achado; restantes como "execução interrompida"; código 3 |
| D15 | Hash da entrada antes e depois de tudo | Idêntico (SC-004) |
