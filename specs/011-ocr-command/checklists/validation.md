# Validation: Comando `spdf ocr` (motores, cache e preenchimento do cache) v0.8.0

**Date**: 2026-12-07
**Environment**: Windows 11, Python 3.14.2, rapidfuzz 3.14.7, 14 núcleos, motores `windows` (pt-BR) e `rapidocr`
**Massa**: `scripts/make_sample.py RH11 --scanned 60` (massa de sempre + `escaneados\` com 60 páginas em 6 PDFs)
**Base**: branch `feat/011-ocr-command`, criada a partir de `main` em `6f3fa56` (0.7.0)

## Suíte automatizada (T034)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 619 passed (eram 543 antes da 011; +76) |
| `lint-imports` | ✅ 2 kept, 0 broken: o pipeline do `fill` fica no `search`, as consultas novas no `OcrCache` (`extraction`), a saída no `report`, os contratos no `shared` |
| `python -W error -m compileall` em `src`, `tests` e `scripts` | ✅ sem avisos |
| SC-001: depois do `fill`, a busca não refaz o OCR | ✅ `test_fill_then_find_reads_nothing_again` e Q6: "65 páginas passaram pelo OCR (windows) · 65 reaproveitadas do cache" |
| SC-002: segundo `fill` ≤ 2 × `find` sem OCR | ✅ benchmark: 1,58 s × 2,39 s = **0,66×** (14.010 páginas, 14 processos); Q7: 0,94 s × 0,92 s = 1,03× |
| SC-003: Ctrl+C e retomada | ✅ unidade (`test_ctrl_c_keeps_what_was_read...`) e Q8 com o RapidOCR |
| SC-004: `clear --ocr-engine` só tira aquele motor e o arquivo diminui | ✅ unidade e Q12: 65 páginas do `rapidocr` apagadas, arquivo de 69.632 para 40.960 bytes, `windows` intacto |
| SC-005: entrada intacta, nada fora do cache e do `--log` | ✅ hash da entrada (fixtures, Q16) e pasta de trabalho vazia (`test_nothing_is_written_outside...`, integração) |
| SC-005a: amostra ≤ 1 min | ✅ `--dry-run` inteiro (levantamento + amostra), cache vazio: **2,2 s** com o `windows` (16 páginas, 0,3 s por página) e **9,5 s** com o `rapidocr` (8 páginas, 4,0 s por página, incluindo o carregamento dos modelos) |
| SC-006: nomes antigos | ✅ `check-ocr` e `clear-cache` dão comando desconhecido (código 2); `test_no_source_file_cites_the_old_ocr_commands` |

## Padrões da estimativa de volume (T016)

Medidos em 2026-12-07 e anotados no docstring de `search/fill_pipeline.py`:
- `--scanned 60` (recibos sintéticos curtos): 140 bytes por página com os dois motores; arquivo 4,4 × o texto (sobrecarga fixa de um cache pequeno).
- 3.000 linhas com caminhos de tamanho real: arquivo 1,7 × o texto com páginas de 0,7 KB e 2,1 × com páginas de 2 KB.
- Escolhidos: `DEFAULT_PAGE_BYTES = 2048` (uma página real tem de 1,5 a 2,5 KB) e `DEFAULT_FILE_FACTOR = 2.0`. Valem até o cache ter 50 páginas do motor; depois, os números do próprio cache.

## Cenários do quickstart (T034)

Executados por script, numa pasta isolada (`SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` próprios), com os motores reais: **16/16 ok**.

| Cenário | Resultado | Observações |
|---|---|---|
| Q1 `--help` | ✅ | `extract`, `find`, `config`, `ocr` |
| Q2 nomes antigos | ✅ | `check-ocr` e `clear-cache`: código 2, "No such command" |
| Q3 `spdf ocr` vazio | ✅ | Motores prontos, "0 B de 1,0 GB · 0 páginas", nenhuma linha de motor, aviso com `spdf ocr clear`; código 0 |
| Q4 `fill --dry-run` | ✅ | 65 páginas para o OCR em 9 PDFs · 26 com texto; volume e teto; "menos de 1 min (amostra de 16 páginas: 0,4 s por página)"; "Simulação: só as 16 páginas..."; `spdf ocr` mostra 16 páginas do `windows`. Código **3**, não 0: a massa tem 1 PDF com senha e 1 corrompido (o texto do Q4 e do Q5 foi corrigido no quickstart) |
| Q5 `fill` | ✅ | "49 páginas para o OCR · 16 já guardadas"; "49 páginas passaram pelo OCR (windows)"; o total é 65 (60 de `escaneados\` + 5 escaneadas da massa), não 61 como dizia o quickstart (corrigido) |
| Q6 `find --ocr` | ✅ | Nenhuma página nova no OCR: "65 ... · 65 reaproveitadas do cache" |
| Q7 segundo `fill` × `find` | ✅ | "Nenhuma página precisava de OCR: 26 com texto · 65 já guardadas"; 1,03× o `find` |
| Q8 `--no-cache` + Ctrl+C | ✅ | Com o `windows`, o `fill` terminou em 7 s, antes da interrupção; refeito com o `rapidocr` e `-w 1` (Ctrl+C simulado com CTRL_BREAK convertido em `KeyboardInterrupt`, o mesmo caminho do Ctrl+C no console): "⚠ Interrompido: o texto das páginas já lidas ficou guardado", 4 PDFs "execução interrompida", código 3; o `--dry-run` seguinte mostra "38 páginas para o OCR · 22 já guardadas" |
| Q9 recusa pelo teto | ✅ | Testes automáticos (`test_refuses_above_the_cap_before_any_ocr`): mensagem com "90% do teto" e a sugestão de `spdf config set ocr.cache_max`, nenhuma chamada ao motor |
| Q10 `-t` e `--ocr` | ✅ | Código 2 com a explicação de cada uma |
| Q11 `fill --ocr-engine rapidocr` | ✅ | 65 páginas lidas de novo (o texto do `windows` não serve); estimativa "cerca de 1 min", real 1:11; `spdf ocr` com as duas linhas de motor |
| Q12 `clear --ocr-engine rapidocr` | ✅ | "65 páginas, 28,0 KB liberados"; só o `windows` sobra; de novo: "Nenhum texto guardado do motor rapidocr" |
| Q13 `clear --ocr-engine xyz` | ✅ | Código 2: "Motores com texto guardado ou instalados: rapidocr, windows"; nada apagado |
| Q14 `clear` durante um `fill` | ✅ | Refeito com o `rapidocr` (o `windows` terminava antes): o `clear` apagou por dentro do arquivo aberto (código 0, "0 páginas" logo depois), o `fill` seguiu até o fim (código 0) e o `spdf ocr` final mostra só as 34 páginas guardadas depois da limpeza |
| Q15 `clear` | ✅ | Tudo apagado; `spdf ocr` com 0 páginas |
| Q16 entrada intacta | ✅ | Hash de `RH11` igual antes e depois de todos os cenários; nada criado além do cache |

## Princípios I e III (T033)

Busca de gravações (`open(`, `makedirs`, `mkdir`, `os.remove`, `unlink`, `check_write_target`, `put`, `DELETE`, `VACUUM`, `write_text`) nos arquivos de `src` alterados pela 011:

| Onde | O que grava | Conferência |
|---|---|---|
| `extraction/ocr/cache.py` | O cache: `makedirs` da pasta, `put`, `DELETE` (descarte, `clear`, `clear_engine`), `VACUUM`, `os.remove` dos arquivos do cache | A pasta do cache é conferida contra a entrada (`guard.check_write_target`, em `ocr_settings`) **antes** do levantamento; o `clear` só apaga os arquivos do próprio cache |
| `search/worker.py` (`_FillContext._store`) | `put` no cache | Mesmo cache e mesma chave do `extract` |
| `extraction/pdf_text.py` (`survey_pages`) | Nada: `open(..., "rb")` | Somente leitura |
| `search/fill_pipeline.py` | O `--log`, pelo `open_log` do `pipeline_common` | Validado na CLI (fora da entrada, arquivo) e de novo no `open_log` (`check_write_target`) |

**Princípio I:** o `fill` grava só no cache e no `--log`. ✅

**Princípio III (nada em silêncio):**
- PDFs não verificados no levantamento ou no preenchimento (senha, corrompido, ilegível, nuvem pulada, interrompido) aparecem no resumo; código 3.
- Páginas que falharam no OCR, e as que não puderam ser guardadas ("texto não guardado"), aparecem como falhas de OCR; código 3.
- Texto antigo que vai sair para caber o novo: aviso antes de começar. Páginas deste `fill` descartadas no fim: aviso no resumo.
- `ocr clear` que não conseguiu compactar: aviso e código 1.
- Interrupção no levantamento: "nenhuma página passou pelo OCR" e as contagens até ali.

Observações:
- Se a consulta das páginas guardadas falhar no levantamento, a página entra como "a ler". Nada se perde, porque o preenchimento consulta o cache de novo antes do OCR; o custo é só a estimativa maior.
- Depois de um Ctrl+C, a contagem "N páginas passaram pelo OCR" cobre os PDFs que terminaram. As páginas já lidas do PDF em andamento ficam guardadas (a mensagem diz isso) e aparecem como "já guardadas" na execução seguinte (Q8: 20 contadas, 22 guardadas).
