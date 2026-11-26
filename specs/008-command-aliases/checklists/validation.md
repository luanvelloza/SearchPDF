# Validation: Apelidos de subcomandos v0.2.0

**Date**: 2026-11-25 | **Environment**: Windows 11, Python 3.14.2, Typer 0.29.2

| Verificação | Resultado |
|---|---|
| `pytest` | ✅ 96 passed (5 novos em `test_aliases.py`) |
| `lint-imports` | ✅ 2 kept, 0 broken (a mudança ficou só no `cli`) |
| A1 `spdf e` × `spdf extract` | ✅ Mesmo código (3), mesmos arquivos, mesmo resumo |
| A2 `spdf --help` | ✅ "Atalho: spdf e" |
| A3 `spdf e --help` | ✅ `Usage: spdf extract` |
| A4 `spdf e` sem `--target` | ✅ Mesma mensagem do `extract`, código 2 |
| A5 `spdf f`, `i`, `ex`, `E` | ✅ Código 2 |

Sem desvios em relação ao `tasks.md`.
