# Validation: Extrair páginas por termo (`spdf extract`) v0.1.0

**Date**: 2026-11-24
**Environment**: Windows 11, Python 3.14.2, pypdfium2 5.15.2, 14 núcleos
**Massa**: `scripts/make_sample.py` (mesma árvore da fixture `sample_tree`)

## Suíte automatizada (T048)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 91 passed |
| `lint-imports` (camadas + independência dos filtros) | ✅ 2 kept, 0 broken |
| `pytest -m benchmark -s` | ✅ ~850 páginas/s em 1 processo; **~5.600 páginas/s com 14 processos**, cerca de 3 min para 1 milhão de páginas (meta SC-005: ≤ 30 min) |

## Cenários do quickstart (T049)

| Cenário | Resultado | Observações |
|---|---|---|
| Q1 Extração básica | ✅ | 8 PDFs numa pasta só, sem subpastas; `folha-maria-jose.pdf` (março) e `folha-maria-jose (2).pdf` (abril); nome quebrado em linha encontrado; 2 não verificados listados com o motivo; páginas sem texto informadas; código 3 |
| Q2 Saída dentro da entrada | ✅ | As três grafias são recusadas com código 2; nada é criado |
| Q3 Simulação e relatório | ✅ | `--dry-run` lista arquivos e páginas e não cria a pasta; mesmo código (3). `relatorio.csv` com BOM, `;` e colunas do contrato |
| Q4 Nada encontrado | ✅ | "Nenhuma página encontrada", nenhuma pasta criada |
| Q5 Refinamentos | ✅ | `-n` → só `raiz.pdf`; `--include "*2025*" --exclude "*backup*"` → 3 arquivos esperados; `-t` repetido → código 2. `--exact`, `--regex` e `--per-page` cobertos pelos testes de integração |
| Q6 Nunca sobrescrever | ✅ | Segunda execução no mesmo minuto gerou `spdf_..._2330 (2)` |
| Q7 Interrupção | ✅ (simulada) | `tests/integration/test_interrupt.py`: resultados coletados são exportados, os pendentes ficam como "execução interrompida" e o código é 3. **Recomendado:** um Ctrl+C real numa massa grande, feito pelo usuário |
| Q8 OneDrive real | ✅ (manual, 2026-11-26) | Feito pelo usuário numa pasta real do OneDrive e relatado como funcionando (com e sem `--skip-cloud`, conforme o roteiro do quickstart). Confirma a detecção por atributos do research R5 |
| Q9 Integridade da entrada | ✅ | Hash SHA-256 e lista de pastas idênticos antes e depois de todos os cenários. Também verificado automaticamente na teardown de toda fixture de árvore |
| Q10 Desempenho | ✅ | Ver benchmark acima |

### Problemas encontrados e corrigidos durante a validação

1. **Linhas de log no console sem `--log`.** O logger `spdf` não tinha destino, e o Python imprimia os avisos no stderr. Correção: `NullHandler` e `propagate = False`. Teste: `test_extract_basic` agora exige stderr vazio.
2. **Erro de codificação com saída redirecionada** (cp1252 com `errors="surrogateescape"`). Símbolos como `→` derrubavam o `ConsoleUI` quando usado fora da CLI. Correção: o `ConsoleUI` configura os fluxos com `errors="replace"`.

## Revisão do Princípio I (T050)

Busca em `src/` por `open(` (w/x/a), `mkdir`, `makedirs`, `.save(`, `FileHandler`, `os.remove`:

| Local | Operação | Proteção |
|---|---|---|
| `export/writer.py` `_ensure_run_dir` | `makedirs(output_dir)` e `mkdir(run_dir)` | `check_write_target` antes de cada um; a saída já foi validada no CLI |
| `export/writer.py` `_write` | `open(..., "xb")` + `save` | `check_write_target` antes; criação exclusiva (nunca sobrescreve) |
| `export/writer.py` `_write` | `os.remove` | Só o arquivo recém-criado pelo próprio programa, após falha |
| `report/csv_report.py` | `open(..., "x")` | `check_write_target` no pipeline antes da chamada |
| `search/extract_pipeline.py` `_open_log` | `makedirs(parent)` + `FileHandler` | Log validado no CLI (`validate_log_file`) e novamente com `check_write_target` |
| `extraction/pdf_text.py`, `export/writer.py` | `open(..., "rb")` | Somente leitura |

**Conclusão:** nenhuma gravação fora do `export`, do `report` e do log, e todas passam pelo `InputGuard`. ✅

## Desvios em relação ao tasks.md

- **T009:** a verificação de integridade não é uma fixture autouse em `tests/integration/conftest.py`. Ela fica na teardown das fixtures `sample_tree` e `clean_tree`, em `tests/conftest.py`, o que cobre todo teste que cria uma entrada, inclusive os unitários que as usam.
- **T043:** o `--per-page` foi implementado já no `Exporter` da US1; na US3 só foram acrescentados os testes e a opção na CLI.
- **Novos:** o motivo `FailureReason.WRITE_ERROR` (caso de borda "erro ao gravar") e `search.validate_target`, que valida termo e regex antes de começar sem o CLI importar o `matching`. O data-model e os contratos foram atualizados.
