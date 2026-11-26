# Quickstart: validar os apelidos

**Contrato**: [cli-aliases.md](contracts/cli-aliases.md)

```powershell
.venv\Scripts\python -m pytest tests\integration\test_aliases.py
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH8
cd C:\spdf-teste
```

| # | Comando | Esperado |
|---|---|---|
| A1 | `spdf e -t "maria jose" -i .\RH8 -o .\a` e `spdf extract -t "maria jose" -i .\RH8 -o .\b` | Mesmos arquivos e páginas em `a` e `b`, mesmo resumo e mesmo código (3, por causa dos PDFs com falha da massa) |
| A2 | `spdf --help` | O `extract` aparece com "Atalho: spdf e." |
| A3 | `spdf e --help` | `Usage: spdf extract [OPTIONS]` |
| A4 | `spdf e -i .\RH8` | Mesma mensagem de `--target` obrigatório; código 2 |
| A5 | `spdf f`, `spdf i`, `spdf ex`, `spdf E` | Erro de comando inexistente; código 2 |
