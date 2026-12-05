# Validation: Modo só pesquisa (`spdf find`) v0.6.0

**Date**: 2026-12-05
**Environment**: Windows 11, Python 3.14.2, rapidfuzz 3.14.7, 14 núcleos, motores `windows` (pt-BR) e `rapidocr`
**Massa**: `scripts/make_sample.py --fuzzy` (fixture `sample_tree` + subpasta `busca-aproximada`)
**Base**: branch `feat/007-find`, criada a partir de `feat/003-fuzzy-search` (0.5.0 ainda não mesclada)

## Suíte automatizada (T032)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 392 passed (eram 353 na 0.5.0; +39 da 007) |
| `lint-imports` | ✅ 2 kept, 0 broken (o `find` não criou nenhuma dependência nova entre os filtros) |
| `compileall -W error` em `src`, `tests` e `scripts` | ✅ sem avisos de sintaxe |
| SC-001: mesmas páginas que o `extract` | ✅ `test_find.py` compara, no mesmo processo, o `find` com o `extract --dry-run`; o quickstart D3 compara a lista com o `relatorio.csv` |
| SC-002: `find` completo | ✅ 5.472 páginas/s com 14 processos: ~3,0 min para 1 milhão de páginas (limite 30 min) |
| SC-003: `--files-only` | ✅ 4,5× mais rápido que o `find` completo com o termo na página 1 de PDFs de 1.000 páginas (mínimo 3×) |
| `extract` sem regressão | ✅ 5.237 a 5.519 páginas/s em 3 rodadas, contra 5.052 a 5.758 na 003, no mesmo cenário. A primeira rodada do lote deu 84% da referência da 0.2.0, mas foi execução fria (o teste seguinte, no mesmo cenário, deu 95%) |
| OCR (inalterado) | ✅ cache 46× (`windows`) e 4.040× (`rapidocr`) na parte de OCR; pico de memória 2,56 GB (limite 8 GB) |

## Cenários do quickstart (T032)

Executados de ponta a ponta por script, com conferência automática de cada resultado: 14/14 ok.

| Cenário | Resultado | Observações |
|---|---|---|
| D1 Tabela | ✅ | Código 3 (a massa tem PDFs com senha e corrompidos, listados no resumo) |
| D2 Nada criado | ✅ | A pasta de trabalho fica igual |
| D3 Mesmas páginas do `extract` | ✅ | 16 páginas, conjunto idêntico ao do `relatorio.csv` |
| D4 `spdf f` | ✅ | Saída idêntica a D1 |
| D5 `--csv` duas vezes | ✅ | `lista.csv` e `lista (2).csv`; o resumo mostra o nome usado; 7 colunas e linhas de não verificados |
| D6 `--csv` dentro da entrada | ✅ | Código 2; nada criado |
| D7 `--fuzzy` | ✅ | Colunas Tipo e Similaridade; 8 aproximadas; "Souza" e "Josefa" fora |
| D8 `--ocr` | ✅ | Coluna OCR com `✓`; `via_ocr=sim` na lista |
| D9 `fuzzy.enabled` e `--no-fuzzy` | ✅ | Aproximadas pela configuração; nenhuma com `--no-fuzzy`; configuração restaurada depois |
| D10 `--files-only` | ✅ | Cabeçalho "1ª página"; 13 PDFs, o mesmo número de PDFs do D3; `pagina` vazia no CSV |
| D11 Saída redirecionada | ✅ | Sem códigos de cor |
| D12 Termo inexistente | ✅ | "Nenhuma página encontrada"; código 1 |
| D13 `-o` e `--dry-run` | ✅ | Código 2 nos dois |
| D14 Ctrl+C | ✅ | Coberto pelo teste automatizado de interrupção em `tests/integration/test_find.py`: a tabela e o CSV trazem o que já foi achado, os restantes aparecem como "execução interrompida" e o código é 3. Não dá para enviar Ctrl+C de forma confiável a um subprocesso no Windows |
| D15 Integridade da entrada | ✅ | Hash SHA-256 idêntico antes e depois |

## Auditoria dos Princípios I e III (T031)

**Princípio I (entrada só leitura).** As únicas gravações do `find` são:
- **a pasta da lista** (`os.makedirs` em `find_pipeline._write_list`), depois de `check_write_target`;
- **a lista**, em `csv_common.open_spdf_csv`, aberta em modo `"x"` (criação exclusiva), depois de `check_write_target` em cada nome tentado;
- **o log** (`--log`) e o **cache do OCR**, pelo mesmo código do `extract` em `pipeline_common.py`, ambos já validados contra a entrada.

O CLI recusa `--csv` dentro da entrada (`validate_file_target`) e `--csv` igual a `--log` (`same_path`). Sem `--csv`, nada é gravado (FR-021, D2).

**Princípio III (nada silencioso).**
- **Único `except` do `find`:** `FileExistsError` em `_write_list`, que só passa ao próximo nome (`lista (2).csv`); o nome usado aparece no resumo.
- **Não verificados:** cada arquivo ou página de OCR que falhou aparece no resumo e em linha própria do CSV, com o motivo (`unverified_items`, compartilhado com o `relatorio.csv`).
- **Interrupção:** a tabela, o resumo e a lista dizem que a execução foi interrompida.

## Desvios em relação ao plano

- **`write_find_csv` recebe também `input_dir`:** as linhas de não verificados só têm o caminho relativo, e a lista usa o caminho completo.
- **US3 sem código novo:** o comportamento (fuzzy, OCR, configuração, log) veio da preparação comum do CLI (`_prepare`) e de `pipeline_common`, feitas na US1. T022 e T023 ficaram só com os testes.
- **`candidates` foi para `shared/paths.py`:** passou a tratar `.csv` além de `.pdf` (número antes da extensão); `export/naming.py` só o reexporta.
- **`same_path` novo em `shared`**, para a regra "`--csv` e `--log` não podem ser o mesmo arquivo".
- **Dois testes antigos** (`test_interrupt.py` e `test_extract_ocr_cache.py`) passaram a substituir funções em `spdf.search.pipeline_common`, onde o código mora agora. O comportamento testado é o mesmo.

## Correção depois do teste local (2026-12-05)

No teste local, `--csv` com uma **pasta** (`--csv D:\Listas`) fazia a busca inteira e quebrava na gravação (`PermissionError`), sem mostrar a tabela. Corrigido:
- **Pasta aceita:** pasta existente, ou caminho digitado com `\` no fim, recebe `lista-<termo>.csv` (mesma regra de termo dos PDFs), com `(2)`, `(3)`... como antes.
- **Conferência antes da busca (código 2):** um arquivo no lugar de uma pasta do caminho do `--csv` ou do `--log`, e `--log` apontando para uma pasta.
- **Falha na gravação depois da busca:** a tabela aparece, o resumo traz `✖ A lista não foi gravada (...)` e o código é 3.

Testes: `test_list_file.py` (unidade), `test_typed_as_folder` e três testes de integração em `test_find.py` (pasta existente e com `\` no fim, conferência antes da busca, falha de gravação).

## Observação de uso (para depois)

Caminhos absolutos longos quebram em várias linhas na tabela quando a janela é estreita. Uma opção futura é mostrar o caminho relativo à entrada, mantendo o link com o caminho completo. Não muda o contrato do CSV.
