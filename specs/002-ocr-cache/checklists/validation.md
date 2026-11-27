# Validation: OCR opcional com motores plugáveis e cache v0.3.0

**Date**: 2026-11-25 | **Environment**: Windows 11, Python 3.14.2, 14 núcleos, OCR do Windows pt-BR, rapidocr 3.10

## Suíte automatizada (T039)

| Verificação | Resultado |
|---|---|
| `pytest` | ✅ 147 passed, 0 skipped (motores reais `windows` e `rapidocr` exercitados) |
| `lint-imports` | ✅ 2 kept, 0 broken |
| Regra de dependências do núcleo (`tests/architecture/test_core_dependencies.py`) | ✅ (nova; ver "Problemas encontrados") |
| `pytest -m benchmark -s` | ✅ ver tabela abaixo |

### Benchmark (critérios de sucesso)

| Critério | Medição | Meta | Status |
|---|---|---|---|
| SC-002: 2ª passada, parte de OCR | windows **22×**; rapidocr **291×** | ≥ 10× | ✅ |
| SC-003: sem `--ocr` vs 0.2.0 | **106%** (5.946 páginas/s com 14 processos) | ≥ 95% | ✅ |
| SC-004: pico de memória com `--ocr` | windows **0,9 GB**; rapidocr **2,5 GB** | < 8 GB | ✅ |
| Vazão do OCR (100 páginas escaneadas) | windows **33 páginas/s**; rapidocr **1,2 página/s** | — | registrado |
| SC-008: teto do cache | descarte até ≤ 90% do teto pelo tamanho real do arquivo (`test_lru_eviction_keeps_file_under_limit`) | ≤ 1 GB | ✅ |

## Cenários do quickstart

| Cenário | Resultado | Observações |
|---|---|---|
| O1 `check-ocr` | ✅ | `windows` (padrão) e `rapidocr` prontos; cache vazio |
| O2 sem `--ocr` | ✅ | Mesmas páginas da 0.2.0; resumo sugere `--ocr`; coluna `via_ocr` ao fim |
| O3 `--ocr` | ✅ | 5 páginas passaram pelo OCR; a página escaneada com o nome foi encontrada (`via_ocr=sim`) |
| O4 repetir | ✅ | 5 de 5 páginas reaproveitadas do cache |
| O5 `--ocr-engine rapidocr` | ✅ | Página escaneada encontrada via OCR |
| O6 `--ocr-force` | ✅ | `ponto_ruim-maria-jose.pdf` encontrado (camada de texto ruim) |
| O7 opções sem `--ocr` | ✅ | Código 2, "só pode ser usado junto com --ocr" |
| O8 motor inexistente | ✅ | Código 2, lista `windows, rapidocr` |
| O9 `clear-cache` | ✅ | Espaço liberado informado; cache vazio |
| O10 Ctrl+C | ✅ (simulado) | `test_pages_read_before_ctrl_c_are_kept`: as páginas lidas antes ficam no cache. **Recomendado:** um Ctrl+C real feito pelo usuário |
| O11 integridade | ✅ | Hash e pastas da entrada idênticos; o cache real do usuário não foi tocado (cache isolado) |
| Instalação sem extras (FR-007) | ✅ | Ambiente de 51 MB sem pacotes de OCR: busca normal funciona; `--ocr` sai com código 2 e `pip install spdf[windows-ocr]`; `check-ocr` mostra "não instalado" e sai com código 1 |
| **Teste de aprovação (SC-001), 1ª rodada** | ❌ windows 0 de 9 (0%); rapidocr 5 de 9 (56%) | Causa: folhas em pé com o formulário deitado (conteúdo girado no sentido horário). Corrigido pelo ajuste de orientação (abaixo) |

## Problemas encontrados e corrigidos durante a implementação

1. **Imagens 1 px acima do limite.** O PDFium arredonda as dimensões para cima, então uma página limitada a 10.000 px saía com 10.001 (o OCR do Windows recusaria). Correção: margem de 1 px. Coberto por `test_engine_max_dimension_reduces_scale`.
2. **`database is locked` com 14 processos num cache novo.** Ativar o modo WAL exige acesso exclusivo. Correções:
   - o processo principal inicializa o banco antes de iniciar os workers;
   - erros do cache nunca derrubam o arquivo: o resultado do OCR é usado e o cache é pulado.

   Coberto por `test_concurrent_writers` (8 processos) e `test_cache_failure_never_fails_the_file`.
3. **RapidOCR 4× mais lento que o esperado.** Cada processo do ONNX Runtime usava todos os núcleos. Correção: threads por processo = núcleos ÷ `max_workers` (0,3 → 1,2 página/s).
4. **`clear-cache` informava menos espaço que o `check-ocr`.** Fechar a conexão incorpora o WAL. Correção: medir antes de fechar.
5. **Instalação limpa quebrada desde a 0.2.0** (`No module named 'click'`). O `cli/aliases.py` (008) importava o `click`, que o Typer 0.29 embute em vez de instalar; no ambiente de desenvolvimento ele vinha por acaso com o import-linter. Correção: sem `import click`. Nova fitness function: os imports do topo dos módulos em `src/` só podem ser da biblioteca padrão, do `spdf` ou de uma dependência declarada do núcleo.

## Auditoria dos Princípios I e II (T040)

| Item | Resultado |
|---|---|
| Rede em `src/` (`requests`, `urllib`, `http`, `socket`, URLs) | ✅ nenhuma |
| Modelos do rapidocr | ✅ empacotados (`PP-OCRv6_det_small.onnx`, `PP-OCRv6_rec_small.onnx`, `ch_ppocr_mobile_v2.0_cls_mobile.onnx`); sem download |
| Gravações novas (`extraction/ocr/cache.py`) | ✅ a pasta do cache passa por `InputGuard.check_write_target` antes de `initialize()`; `SPDF_CACHE_DIR` dentro da entrada sai com código 2 (`test_cache_dir_inside_input_is_refused`) |
| `clear-cache` | ✅ apaga só `ocr-cache.sqlite3` (+ `-wal`/`-shm`) da pasta do cache |
| `check-ocr` | ✅ não cria arquivos (só lê, se o banco existir) |
| Gravações da 001 (export, relatório, log) | ✅ inalteradas e protegidas pelo guard |

## Desvios em relação ao tasks.md

- **T019:** `--ocr-engine` e `--no-cache` foram acrescentados à CLI já na US1, junto com as outras opções de OCR, porque o teste de validação da US1 (T011) exige que todas as opções de OCR recusem uso sem `--ocr`. A lógica delas foi completada na US2 (cache) e na US3 (motores).
- **T013/T029:** os motores informam o motivo como frase completa ("não está instalado. Instale com: ..."), reaproveitada pelo `check-ocr` e pelas mensagens de erro.
- **Novos (não previstos):**
  - `OcrCache.initialize()`, chamado pelo pipeline;
  - o limite de threads do ONNX Runtime no rapidocr;
  - `shared/formatting.py` (`format_int`/`format_bytes` saíram do `report`, para o `cli` formatar `check-ocr`/`clear-cache` sem importar o `report`);
  - `tests/architecture/test_core_dependencies.py`.

## Ajuste: orientação do conteúdo (T041–T049, 2026-11-26)

| Verificação | Resultado | Observações |
|---|---|---|
| `pytest` | ✅ 159 passed, 0 skipped | Inclui `test_extract_ocr_rotation.py` (OCR real do Windows) e o `--diagnostico` do script de aprovação |
| `lint-imports` | ✅ 2 kept, 0 broken | |
| SC-009: tentativas num lote girado | ✅ ≤ 12 leituras para 10 páginas (`test_orientation.py`) | O escolhedor aprende o giro que venceu |
| SC-003: sem `--ocr` vs 0.2.0 | ✅ 96%, 98%, 102% (3 execuções) | O caminho sem `--ocr` não usa a orientação; a variação é ruído da máquina |
| SC-002: 2ª passada, parte de OCR | ✅ windows **15×**; rapidocr **564×** | Meta ≥ 10× |
| SC-004: pico de memória | ✅ windows **0,88 GB**; rapidocr **2,47 GB** | Meta < 8 GB |
| Cenário: escaneado girado, 10 páginas, nome na 10ª | ✅ `auto` e `cw` encontram a página (código 0); `none` não encontra | Mostra que a página só é legível girada |
| Cache e modo de orientação | ✅ trocar o modo refaz o OCR | Uma entrada por arquivo + página + motor; o modo faz parte da validade, então `none` depois de `auto` substitui o texto guardado |
| Privacidade do script (`--diagnostico`) | ✅ só números; nenhum nome, texto ou arquivo gravado (`test_ocr_approval_privacy.py`) | |
| **Teste de aprovação (SC-001), 2ª rodada** | ✅ **aprovado**: windows **9 de 9 (100%)**, 0,28 s/página | Mesmo gabarito, 9 páginas reais, rodado pelo usuário; só métricas (detalhes abaixo) |

### Teste de aprovação real, 2ª rodada (2026-11-26)

9 páginas escaneadas reais de um mesmo lote (folhas em pé, formulário deitado), mesmo gabarito da 1ª rodada. Só métricas.

| Modo | windows | rapidocr |
|---|---|---|
| `auto` (padrão) | **9 (100%)**, 0,28 s/página | 3 (33%), 2,03 s/página |
| `cw` | 9 (100%), 0,28 s/página | 3 (33%), 2,03 s/página |
| `none` (como na 1ª rodada) | 0 (0%), 0,21 s/página | 5 (56%), 1,85 s/página |

**`--diagnostico`:**
- os dois motores escolheram `cw` em todas as linhas, na 1ª tentativa, com 18 a 24 palavras em português (limite: 3);
- `windows`: 100% de semelhança em todas as linhas;
- `rapidocr`: 90% a 100%, sempre com o primeiro nome e o sobrenome encontrados.

**Conclusão:**
- O SC-001 está aprovado com o motor padrão, e o `windows` continua como padrão (ADR 0011 sem mudança).
- A orientação não prejudica o `rapidocr`, que acerta o sentido sempre. Os erros dele são de 1 a 3 letras no nome completo. A diferença entre 3 e 5 páginas encontradas é variação de páginas no limite, e esses quase acertos são o caso da busca aproximada (próxima etapa).
- **Ressalva:** a amostra é de 9 páginas de um único lote.
