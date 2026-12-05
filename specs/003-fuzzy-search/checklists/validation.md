# Validation: Busca aproximada (`--fuzzy`) v0.5.0

**Date**: 2026-12-03
**Environment**: Windows 11, Python 3.14.2, rapidfuzz 3.14.7, 14 núcleos, motores `windows` (pt-BR) e `rapidocr`
**Massa**: `scripts/make_sample.py --fuzzy` (fixture `fuzzy_tree` + `sample_tree`)

## Suíte automatizada (T040)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 353 passed (eram 283 na 0.4.0; +70 da 003) |
| `lint-imports` | ✅ 2 kept, 0 broken (o `matching` continua um filtro independente) |
| `compileall -W error` em `src`, `tests` e `scripts` | ✅ sem avisos de sintaxe |
| `test_core_dependencies` | ✅ `rapidfuzz` declarada; nenhum outro import fora das dependências |
| SC-001: variações típicas de OCR (20 nomes × 6 variações) | ✅ 120/120 (100%) com o limiar 85; também 20/20 sem conectivo |
| SC-001: sobrenomes trocados | ✅ 0/20 aceitos |
| SC-002: número com um dígito diferente | ✅ nunca encontrado (CPF, `A1234`, "maria jose 4472") |
| SC-004: sem `--fuzzy` | ✅ 113% da referência de vazão (limite ≥ 95%); `rapidfuzz` não é importada |
| SC-005: com `--fuzzy` | ✅ 5.136 páginas/s com 14 processos (82% da vazão sem `--fuzzy`): ~3,2 min para 1 milhão de páginas (limite 30 min) |
| Privacidade do script de aprovação | ✅ `test_fuzzy_approval_privacy.py`: só números, nada gravado |

## Cenários do quickstart (T040)

Executados de ponta a ponta por script, com conferência automática de cada resultado.

| Cenário | Resultado | Observações |
|---|---|---|
| F1 Sem `--fuzzy` | ✅ | Só exatas, sem `aproximados\`; relatório com `exato`/`100%` |
| F2 Com `--fuzzy` | ✅ | 8 páginas aproximadas; "Souza" e "Josefa Lima" fora; resumo com exatas e aproximadas |
| F3 Relatório | ✅ | `tipo` e `similaridade` no fim; `arquivo_gerado` com `aproximados\`; espaço e conectivo com `100%` |
| F4 Mesmo PDF nas duas pastas | ✅ | `folha-...pdf` na principal e em `aproximados\` |
| F5 CPF com `--fuzzy` | ✅ | Só os CPFs iguais; sem `aproximados\`; sem linha "não se aplica" |
| F6 `--per-page` | ✅ | PDFs `-pNNN` em `aproximados\` |
| F7 `--dry-run` | ✅ | `(aprox. N%)`; nada criado |
| F8 Limiar 99 | ✅ | Só as 4 aproximadas de 100% (espaço e conectivo) |
| F9 Erros de uso | ✅ | Código 2 nos três casos |
| F10 `fuzzy.enabled` com `-q` | ✅ | Linha "ligada pela configuração"; `aproximados\` criada |
| F11 `--no-fuzzy` e `--exact` com `fuzzy.enabled` | ✅ | Sem aproximados; linha "não combina com --exact" |
| F12 Termo curto | ✅ | Linha "não se aplica a termos com menos de 3 letras" |
| F13 `--fuzzy --ocr` na massa da 001 | ✅ | OCR ligado e páginas com `via_ocr=sim` (código 3 esperado: a massa tem PDFs com senha e corrompidos). O caso "aproximada vinda do texto do OCR" é coberto por `test_worker_fuzzy.py` |
| F14 Integridade da entrada | ✅ | Hash SHA-256 idêntico antes e depois |

## Teste de aprovação com páginas reais (SC-006)

✅ **Aprovado pelo usuário em 2026-12-05**, com buscas em casos reais do escritório (avaliação manual do resultado, sem o script). O script abaixo continua disponível para medir os limiares e os possíveis falsos positivos com o mesmo lote e gabarito do teste da 002:

```powershell
.venv\Scripts\python scripts\fuzzy_approval.py C:\aprovacao\pdfs C:\aprovacao\gabarito.csv
```

Meta: no limiar 85, a busca aproximada recupera ≥ 80% dos nomes que a busca exata perdeu, e os falsos positivos ficam só em `aproximados\`.

## Revisão dos Princípios I e III (T039)

Busca por gravações (`open(`, `makedirs`, `mkdir`, `os.remove`, `os.replace`, `check_write_target`) em `src/spdf/matching/`, `src/spdf/export/writer.py`, `src/spdf/search/worker.py` e `scripts/fuzzy_approval.py`:

| Local | Operação | Proteção |
|---|---|---|
| `export/writer.py` `_ensure_approx_dir` | `makedirs(<pasta da execução>\aproximados)` | `check_write_target` antes; a pasta da execução já foi validada fora da entrada |
| `export/writer.py` `_write` | `open(..., "xb")` em `aproximados\` | Mesmo caminho das exatas: `check_write_target` para cada candidato, criação exclusiva |
| `matching/fuzzy.py`, `search/worker.py` | nenhuma | Só leem texto |
| `scripts/fuzzy_approval.py` | `open(..., "rb")` | Somente leitura; nada gravado (teste de privacidade) |

**Princípio III** (aproximados identificados e separados): toda página aproximada vai para `aproximados\` (`test_writer_fuzzy.py`, `test_extract_fuzzy.py`: nenhuma aproximada na pasta principal) e aparece no relatório com `tipo=aproximado`, trecho e similaridade; o resumo recomenda revisão. ✅

## Desvios em relação ao tasks.md

- **T011:** a primeira versão estendia o trecho a todas as palavras tocadas pelo alinhamento, e o SC-001 deu 81%. Uma letra faltando fazia o alinhamento invadir a palavra vizinha ("silva" + "recibo"). A correção testa também as janelas sem a palavra de cada ponta e fica com a melhor que passa; depois dela, 120/120. Registrado no ADR 0013.
- **T012/T021:** o motivo `short_term` é decidido no `run_extract` e passado ao `_run`, porque o resumo é impresso dentro dele.
- **Testes da 001/002 atualizados:** `test_csv_report.py`, `test_ocr_report.py` e `test_extract_dryrun_report.py` conferiam a linha inteira do relatório e passaram a incluir `exato;100%` no fim (FR-012: colunas acrescentadas no fim).
- **T035:** a medição com `--fuzzy` compara com a execução sem ele na mesma rodada (82%), além da referência fixa da 0.2.0 para o SC-004.
