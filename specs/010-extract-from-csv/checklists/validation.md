# Validation: Extrair a partir da lista do `find` (`spdf extract --from-csv`) v0.7.0

**Date**: 2026-12-05 (revalidada em 2026-12-07, depois dos ajustes dos casos reais)
**Environment**: Windows 11, Python 3.14.2, rapidfuzz 3.14.7, 14 núcleos, motor `windows` (pt-BR)
**Massa**: `scripts/make_sample.py --fuzzy` (fixture `sample_tree` + subpasta `busca-aproximada`)
**Base**: branch `feat/010-extract-from-csv`, criada a partir de `main` com a 003 e a 007 mescladas

## Suíte automatizada (T044)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 543 passed (eram 400 antes da 010; +143 da 010, dos quais 14 dos ajustes de 2026-12-07) |
| `lint-imports` | ✅ 2 kept, 0 broken: as regras da lista ficam no `search` (`list_plan.py`), a leitura no `discovery` (`listing.py`); nenhum filtro importa outro |
| `compileall -W error` em `src`, `tests` e `scripts` | ✅ sem avisos de sintaxe |
| SC-001: mesmas páginas do `extract` | ✅ `test_same_pdfs_names_and_pages_as_extract`: mesmos PDFs, nomes, páginas (texto de cada página) e linhas do `relatorio.csv`; idem com `--per-page`, `--fuzzy` (`aproximados\`) e `--files-only` |
| SC-002: lista de 1.000 páginas em PDFs de 500 páginas | ✅ 0,7 a 0,8 s (limite 1 min), lendo só as páginas listadas (`pages_verified` = 1.000) |
| SC-003: PDF trocado depois do `find` | ✅ páginas puladas, resumo, `relatorio.csv`, código 3; nenhuma pasta se nenhuma página conferir |
| SC-004: lista regravada pelo Excel | ✅ Windows-1252 com `;` e UTF-8 com `,` (integração e L3) |
| SC-005: linhas inválidas | ✅ puladas com o número da linha e o motivo, no resumo e no relatório; código 3 |
| SC-006: entrada e lista intactas | ✅ hash das árvores nos fixtures (teardown) e da lista antes e depois de cada execução |
| `extract` sem regressão | ✅ o `run_files` do `pipeline_common` foi generalizado; no mesmo cenário, alternando as execuções: base (commit `ab7fc8f`) 3.891 a 5.225 páginas/s e versão atual 4.376 a 5.468 páginas/s. A variação é da máquina (entre 80% e 92% da referência da 0.2.0 nas duas) |

## Cenários do quickstart (T044)

Executados de ponta a ponta por script, com conferência automática de cada resultado, numa pasta isolada (configuração e cache próprios): **16/16 ok**.

| Cenário | Resultado | Observações |
|---|---|---|
| L1 Coluna `modo` | ✅ | 8 colunas; `modo` = `tolerante` nas 18 linhas |
| L2 Mesmo resultado do `extract` | ✅ | 13 PDFs iguais e as mesmas linhas no `relatorio.csv`. Códigos: 3 no `-t` (PDFs com senha e corrompidos) e **0 na lista** (as linhas não verificadas pelo `find` são ignoradas e informadas, sem mudar o código, como manda o data-model; o texto do L2 foi corrigido) |
| L3 Linhas apagadas + Excel | ✅ | 14 páginas (eram 16); lista gravada em Windows-1252 com `;`, como o Excel em português grava (simulado: o Excel não foi aberto); caminhos com acento corretos |
| L4 Lista aproximada | ✅ | 7 PDFs, 6 em `aproximados\`; "Souza" e "Josefa" fora |
| L5 PDF trocado | ✅ | A página trocada não é extraída; resumo "não conferem mais"; linha no `relatorio.csv`; código 3 |
| L6 Linhas inválidas | ✅ | 999, `abc` e arquivo inexistente pulados com o número da linha; vazia ignorada; repetida informada; código 3 |
| L7 Outro termo | ✅ | Código 2 com a contagem; nada criado |
| L8 Outro modo | ✅ | Código 2: "mais de um modo" |
| L9 `-t` / `-i` | ✅ | Código 2 nas duas; nada criado |
| L10 Saída numa pasta listada | ✅ | Código 2: "dentro da pasta de um PDF da lista" (`RH10` tem `raiz.pdf`) |
| L11 `--dry-run` | ✅ | Nada criado |
| L12 `--per-page` | ✅ | 16 PDFs `-pNNN` |
| L13 Lista regex | ✅ | 28 linhas; "modo regex (coluna modo)"; todas conferem |
| L14 Sem a coluna `modo` | ✅ | Sem opção: não conferem (código 3); com `--regex`: conferem (código 0) |
| L15 `via_ocr=windows` | ✅ | A lista traz o motor (`windows`); OCR só na página listada, com esse motor ("1 páginas passaram pelo OCR (windows) · 1 reaproveitadas do cache"); com `--no-ocr`, não confere e o motivo cita a opção |
| L16 Integridade | ✅ | Os 23 arquivos de `RH10` iguais; cada lista conferida por hash antes e depois de cada execução |

## Princípios I e III (T043)

Busca por gravações (`open(`, `makedirs`, `mkdir`, `os.remove`, `FileHandler`, `check_write_target`) nos arquivos novos e alterados:

| Gravação | Trava |
|---|---|
| PDFs e pastas da execução (`export/writer.py`) | `check_write_target` antes de cada `mkdir`/`open(..., "xb")`, com o `InputGuard` das pastas listadas (`list_guard(plan)`), o mesmo da validação da CLI |
| `relatorio.csv` (`list_pipeline.py` → `csv_common.py`) | `check_write_target` antes; criação exclusiva (`"x"`) |
| `--log` (`pipeline_common.open_log`) | validado na CLI (`validate_log_file`) e de novo com `check_write_target` |
| Cache do OCR (`pipeline_common.ocr_settings`) | `check_write_target(cache_dir)` com a mesma trava |

- **Leituras:** a lista é aberta só com `"rb"` (`discovery/listing.py`), e os PDFs também (`extraction/pdf_text.py`, `export/writer.py`).
- **Achado e corrigido na revisão:** o `--log` acrescenta ao arquivo existente, então `--log` igual à própria lista escreveria nela. Agora é recusado (código 2), com teste.
- **Princípio III:** toda página pedida termina extraída, ou no resumo e no relatório: não confere, inválida ou não verificada. As repetidas e as ignoradas só no resumo, como decidido. Ctrl+C mantém o que foi extraído (`test_interrupt.py`).
- **Teste de contorno:** com a validação da CLI pulada (`run_extract_list` chamado direto com a saída numa pasta listada), a gravação é recusada e nada é criado.

## Diferenças em relação ao planejado

- `ExtractOptions.no_ocr` e `no_fuzzy`: acrescentados (data-model atualizado). O pipeline precisa saber que a opção foi digitada, para dar o motivo certo.
- Mensagem do motor de OCR indisponível: traz a mensagem do motor (a mesma do `extract --ocr`, com as dicas da configuração) no lugar do texto fixo do contrato (contrato atualizado).
- Lista sem nenhuma linha válida: a trava não protege pasta nenhuma (nenhum PDF é lido) e a saída pode ficar ao lado da lista. Antes protegia a pasta da lista, o que recusava `-o` ao lado dela (R10 atualizada).
- `--fuzzy-threshold` continua exigindo `--fuzzy`, como no `extract` ("opções iguais" no contrato). O limiar das linhas `aproximado` sem `similaridade` muda com `--fuzzy --fuzzy-threshold N` ou com `fuzzy.threshold` na configuração.

## Ajustes dos casos reais (T045–T051, Session 2026-12-07)

**Caso real:** lista gerada com `find --ocr --ocr-engine rapidocr --fuzzy` e extraída com `--from-csv` sem opções: a lista dizia só `via_ocr=sim`, a reconferência usou o motor padrão (`windows`), que lê pior esses comprovantes, e 6 de 9 páginas "não conferem mais". Com `--ocr --ocr-engine rapidocr`, as 9 conferiram.

| Decisão | Verificação |
|---|---|
| `via_ocr` traz o nome do motor (`windows`, `rapidocr`) ou `não`, na lista do `find` e no `relatorio.csv` | `test_csv_via_ocr_names_the_engine`, `test_ocr_report`, `test_fuzzy_report`, `test_check_ocr` (`rapidocr`), `test_extract_ocr` (`windows`) |
| Cada página de OCR é reconferida com o motor da sua linha, sem `--ocr`; motores misturados aceitos | `test_each_page_is_read_by_the_engine_of_its_row`, `test_each_forced_page_uses_its_own_engine`, `test_whole_pdf_uses_the_engine_of_its_row`; integração `test_the_list_engine_is_used_again` (lista do `rapidocr` extraída sem opções) |
| `--ocr-engine` sem `--ocr` só com `--from-csv`; vence a lista; motivo "lida com X na lista; reconferida com Y" | `test_ocr_engine_alone_only_with_a_list`, `test_ocr_engine_needs_ocr_unless_reading_a_list`, `test_typed_engine_wins_over_the_list`, `test_a_page_read_by_another_engine_says_so` |
| `sim` em `via_ocr` é linha inválida (sem tolerância) | `test_list_plan` (caso `sim`), `test_sim_in_via_ocr_is_an_invalid_row` |
| Motor da lista indisponível → código 2 antes de começar | `test_engine_of_the_list_not_ready_is_refused` |
| Resumo separa exatas e aproximadas sempre que houver aproximada, mesmo sem `--fuzzy` | `test_approximate_pages_are_split_even_without_fuzzy` |
| Tabela do `find` no console mantém o ✓ na coluna OCR | sem mudança no `console` do `find` |

Quickstart de novo de ponta a ponta: **16/16 ok** (L15 confere `via_ocr=windows`). `lint-imports` 2 kept; `compileall -W error` sem avisos. As regras novas ficam no `search` (`list_plan`, `list_pipeline`, `worker`, `config_admin`); a CLI só monta a mensagem (GUI futura).
