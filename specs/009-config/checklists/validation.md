# Validation: Configuração permanente (`spdf config`) v0.4.0

**Date**: 2026-12-01
**Environment**: Windows 11, Python 3.14.2, motores `windows` (pt-BR) e `rapidocr` instalados
**Massa**: `scripts/make_sample.py` (mesma árvore da fixture `sample_tree`), com `SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` em pastas temporárias

## Suíte automatizada (T057)

| Verificação | Resultado |
|---|---|
| `pytest` (unidade + integração + arquitetura) | ✅ 283 passed (eram 159 na 0.3.0; +124 da 009) |
| `lint-imports` | ✅ 2 kept, 0 broken: `cli > search > config \| filtros > shared`; `config` independente dos filtros |
| `pytest -m benchmark -s` | ✅ sem `--ocr`: 107% da vazão de referência da 0.2.0 (limite: ≥ 95%); `windows` 15,1 páginas/s; `rapidocr` 1,1 página/s; segunda passada pelo cache 25× e 552× mais rápida na parte de OCR |
| Leitura da configuração (SC-006) | ✅ `test_load_is_fast`: média < 50 ms; medido ~2 ms na pesquisa (R11) |
| Gravação atômica (SC-008) | ✅ `test_atomic_write_keeps_previous_file`: com `os.replace` falhando, o arquivo anterior fica idêntico e sem `.tmp` |
| Chave fictícia (SC-005) | ✅ `test_extensibility.py`: listagem, `get`, `set`, `reset`, validação e prioridade sem mudar nada além de `KEYS` |
| Sem configuração = 0.3.0 (SC-004) | ✅ os 159 testes da 0.3.0 passam sem alteração, inclusive a mensagem "só pode ser usado junto com --ocr" |

## Cenários do quickstart (T057)

Executados de ponta a ponta por script, com conferência automática de cada resultado esperado.

| Cenário | Resultado | Observações |
|---|---|---|
| C1 Listagem sem arquivo | ✅ | Todas as chaves com `padrão`; "ainda não existe" |
| C2 `set ocr.engine rapidocr` | ✅ | Confirmação com o caminho; `ocr.engine` como `alterado` |
| C3 `check-ocr` | ✅ | `rapidocr` com `(padrão, da configuração)`; código 0 |
| C4 Busca com `--ocr` | ✅ | OCR com `rapidocr` |
| C5 `--ocr-engine windows` | ✅ | OCR com `windows`; `config get ocr.engine` continua `rapidocr` |
| C6 `ocr.enabled` + `ocr.rotate cw`, com `-q` | ✅ | OCR sem `--ocr`; linha "ℹ OCR ligado pela configuração" mesmo com `-q` |
| C7 `--no-ocr` | ✅ | Nenhum OCR |
| C8 `--ocr --no-ocr` e `--no-ocr --ocr-dpi` | ✅ | Código 2 com as mensagens do contrato |
| C9 Chaves gravadas com OCR desligado | ✅ | Sem OCR e sem erro; o resumo sugere `--ocr` |
| C10 Valores inválidos no `set` | ✅ | Código 2 nos 5 casos; arquivo inalterado |
| C11 `ocr.cache_max 100MB` | ✅ | Aceito; `check-ocr` mostra "de 100,0 MB". O cache da massa é pequeno (12 KB), então o aviso de excesso não aparece aqui; ele e o descarte até ≤ 100 MB estão cobertos por `test_cache_limit_below_usage_warns` e `test_cache_limit_from_config_is_enforced` |
| C12 `dpi = 5000` e chave desconhecida, com `-q` | ✅ | Dois avisos no stderr; a busca roda com os padrões |
| C13 Arquivo ilegível | ✅ | `check-ocr` avisa e usa os padrões; `set` sai com 1 e o arquivo não muda |
| C14 `reset --all` duas vezes | ✅ | Cópia `config.toml.bak` criada e listada; o segundo `reset --all` a remove e a pasta fica vazia |
| C15 Integridade da entrada | ✅ | Hash SHA-256 de todos os arquivos idêntico antes e depois |

O código 3 nas buscas dos cenários C4 a C12 é o esperado: a massa da 001 contém PDFs corrompidos e protegidos por senha.

## Revisão dos Princípios I e II (T056)

Busca em `src/spdf/config/`, `src/spdf/search/config_admin.py` e `src/spdf/cli/config_cmd.py` por `open(`, `os.replace`, `os.rename`, `os.remove`, `makedirs`, `mkdir`, `unlink` e `rmtree`:

| Local | Operação | Proteção |
|---|---|---|
| `config/store.py` `load_config` | `open(path, "rb")` | Somente leitura de `config.toml` |
| `config/store.py` `save` | `makedirs(path.parent)`, `open(tmp, "w")`, `os.replace`, `os.remove(tmp)` | `path` vem de `config_dir()`; o temporário fica na mesma pasta e é apagado em caso de falha |
| `config/store.py` `delete` | `os.remove(path)` | Só o `config.toml` |
| `config/store.py` `backup_unreadable` | `os.rename` | Para `config.toml[.N].bak` na mesma pasta; nunca sobrescreve |
| `config/store.py` `delete_backups` | `os.remove` | Só os nomes `config.toml[.N].bak` da pasta de configuração |

**Conclusão:**
- Nenhuma gravação fora de `config_dir()`. O `extract` só **lê** a configuração.
- Todo arquivo que o `spdf` cria na pasta de configuração (`config.toml`, temporário e cópias `.bak`) é apagado por `spdf config reset --all` (Princípio II).
- O arquivo guarda só os valores das chaves declaradas: nenhum termo, caminho de entrada ou resultado (FR-025). ✅

## Desvios em relação ao tasks.md

- **T021/T032:** o `OcrCache.stats(limit)` foi implementado já na US1, junto com o `ocr_status(default_engine, limit)`; na US3 ficaram os testes e o uso do teto no pipeline.
- **T027/T046:** o `reset_all()` já tratou o arquivo ilegível (cópia `.bak`) na US2, porque a função é a mesma; a US5 acrescentou os testes, a exibição e o log dos avisos.
- **T040:** as validações de faixa de `--ocr-dpi`, `--ocr-rotate` e `--ocr-min-chars` saíram do `cli/app.py` e passaram para o `search/config_admin.py`, com os mesmos textos da 0.3.0, para que outra interface também as aplique.
- **Novos:** `search/ocr_admin.py` ganhou `engine_problem()`, usada para avisar no `set` quando o motor instalado não está pronto.
