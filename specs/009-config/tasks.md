---

description: "Task list for feature 009 — permanent configuration (spdf config)"
---

# Tasks: Configuração permanente (`spdf config`)

**Input**: Design documents from `specs/009-config/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- Todo teste roda com `SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` em pastas temporárias (fixtures `autouse`).
- Todo teste com pasta de entrada usa as fixtures de integridade (`sample_tree`, `clean_tree`, `ocr_tree`).
- Testes que dependem de um motor real são **pulados com motivo** quando o motor não estiver pronto.

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: ConfigKey.kind` apontam para a definição canônica do campo; as mensagens exatas estão nos [contratos](contracts/).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 a US6

---

## Phase 1: Setup

- [X] T001 Preparar a estrutura ([research R5](research.md#r5-lugar-na-arquitetura)):
  - criar o pacote vazio `src/spdf/config/__init__.py`;
  - em `pyproject.toml`, no contrato de camadas do import-linter, trocar a terceira camada para `"spdf.config | spdf.discovery | spdf.extraction | spdf.matching | spdf.export | spdf.report"`;
  - acrescentar `"spdf.config"` à lista do contrato de independência.

  Rodar `.venv\Scripts\lint-imports` e confirmar os 2 contratos mantidos.
- [X] T002 Em `tests/conftest.py`, criar a fixture `autouse` `isolated_config` ([research R10](research.md#r10-estratégia-de-testes)):
  - seguir o modelo da `isolated_ocr_cache`;
  - usar `monkeypatch.setenv("SPDF_CONFIG_DIR", <pasta temporária vazia>)`, que o `run_spdf` já repassa ao subprocesso via `os.environ`;
  - criar o helper `write_config(text: str) -> Path`, que grava `config.toml` nessa pasta, para os testes de arquivo editado à mão.

  Rodar a suíte inteira: deve continuar verde (SC-004).

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: Nenhuma história começa antes desta fase. Ela entrega o pacote `spdf.config` completo (chaves, valores, arquivo, prioridade) e o esqueleto do `search/config_admin.py`.

### Testes

- [X] T003 [P] `tests/unit/config/test_values.py`: conversão, validação e exibição por tipo (`data-model.md: ConfigKey.kind`, `ConfigKey.choices`, `ConfigKey.minimum`, `ConfigKey.maximum`; tabelas do [research R6](research.md#r6-declaração-das-chaves-e-validação) e do [cli-config.md](contracts/cli-config.md#valores-aceitos-no-set)):
  - `bool` aceita todas as palavras do contrato, sem diferenciar maiúsculas, e recusa `talvez`;
  - `int_range` recusa `300dpi` e valores fora da faixa;
  - `choice` recusa `diagonal`;
  - `size` aceita `500MB`, `500 mb`, `1,5GB`, `1.5GB`, `2GB`, com MB = 1024² e GB = 1024³; recusa `500`, `500KB`, `50MB` e `200GB`; normaliza para gravação (`"1.5GB"`); exibe como `format_bytes` (`1,5 GB`);
  - `engine_name` aceita `[a-z0-9_-]+` e recusa `rapid ocr!`;
  - `from_file` recusa tipo TOML errado (`dpi = "alto"`, `enabled = "sim"`).

  Toda recusa levanta `ConfigValueError` com a mensagem dos valores aceitos.
- [X] T004 [P] `tests/unit/config/test_toml_writer.py`:
  - ida e volta com `tomllib` para texto, inteiro e booleano em tabelas de um nível;
  - escape de `\`, `"` e caracteres de controle;
  - cabeçalho de comentário do [config-file.md](contracts/config-file.md#formato);
  - seções e chaves em ordem estável.
- [X] T005 [P] `tests/unit/config/test_store.py` (`data-model.md: ConfigFile.path`, `.exists`, `.readable`, `.values`, `.warnings`; `data-model.md: ConfigWarning.kind`, `.key`, `.raw`, `.message`):
  - `config_dir()`: usa `SPDF_CONFIG_DIR`, depois `APPDATA`, depois `~\AppData\Roaming`, sempre com `\spdf` ([R1](research.md#r1-local-do-arquivo));
  - leitura de arquivo ausente, vazio e válido;
  - leitura tolerante, conforme a tabela de regras do [config-file.md](contracts/config-file.md#regras): TOML inválido, bytes que não são UTF-8 e arquivo sem permissão de leitura dão `readable=False` e um aviso `unreadable`; seção ou chave desconhecida dá `unknown_key` e é ignorada; valor inválido dá `invalid_value` e fica no padrão; seção que não é tabela (`ocr = 5`) dá `invalid_value`; as demais chaves válidas valem; o valor citado no aviso é cortado em 40 caracteres;
  - `save()` grava só as chaves diferentes do padrão e apaga o arquivo quando não sobra nenhuma (FR-004);
  - gravação atômica (SC-008): com `os.replace` falhando por monkeypatch, o arquivo anterior fica idêntico e o `.tmp` é removido;
  - `backup_unreadable()`: cria `config.toml.bak`, depois `config.toml.2.bak` e assim por diante, sem sobrescrever ([R3](research.md#r3-gravação-atômica-concorrência-e-cópia-de-segurança));
  - `ConfigFile.backups` lista as cópias existentes, e `delete_backups()` apaga todas e devolve quantas eram (`data-model.md: ConfigFile.backups`);
  - sem `APPDATA` e com `Path.home()` falhando (monkeypatch): `load_config()` devolve `path=None`, os padrões e um aviso `no_location`; `save()` levanta `OSError` (`data-model.md: ConfigFile.path`, `ConfigWarning.kind`);
  - medição do `load_config()` de um arquivo típico abaixo de 50 ms (SC-006).
- [X] T006 [P] `tests/unit/config/test_resolve.py`: prioridade `cli` → `config` → `default` (`data-model.md: EffectiveValue.value`, `EffectiveValue.source`), parametrizada com as 8 combinações de presença/ausência e com valor do arquivo inválido (SC-003).
- [X] T007 [P] `tests/unit/config/test_keys.py`:
  - os nomes das 6 chaves são únicos e seguem `seção.nome` (`data-model.md: ConfigKey.name`);
  - cada `default` passa na própria validação;
  - os padrões batem com as constantes existentes: `DEFAULT_ENGINE`, `CACHE_LIMIT_BYTES`, `ROTATE_CHOICES` e os padrões de `ExtractOptions` (ver a tabela [Chaves iniciais](data-model.md#chaves-iniciais));
  - os nomes antigos `spdf.extraction.ocr.cache.LIMIT_BYTES` e `spdf.cli.app.ROTATE_CHOICES` continuam existindo e são os mesmos objetos do `shared`.

### Implementação

- [X] T008 [P] Criar `src/spdf/config/values.py`:
  - o enum `ValueKind` (`data-model.md: ConfigKey.kind`) e a exceção `ConfigValueError(ValueError)`;
  - para cada tipo, as funções `parse(key, text)`, `from_file(key, raw)`, `to_file(key, value)` e `display(key, value)`, conforme a tabela do [R6](research.md#r6-declaração-das-chaves-e-validação);
  - a exibição de tamanho reutiliza `spdf.shared.format_bytes`.

  Faz passar T003.
- [X] T009 [P] Criar `src/spdf/config/toml_writer.py` com `dumps(sections: dict[str, dict[str, str | int | bool]]) -> str`, conforme o [R2](research.md#r2-ler-e-gravar-toml). Faz passar T004.
- [X] T010 Criar `src/spdf/config/keys.py`, que depende de T008:
  - o dataclass congelado `ConfigKey` (`data-model.md: ConfigKey.name`, `.kind`, `.default`, `.description`, `.cli_option`, `.choices`, `.minimum`, `.maximum`);
  - a tupla `KEYS` com as 6 chaves da tabela [Chaves iniciais](data-model.md#chaves-iniciais), com as descrições da listagem do [cli-config.md](contracts/cli-config.md#listagem);
  - `find_key(name) -> ConfigKey | None`.

  Os padrões são importados do `shared`. Antes, mover as constantes conforme o [data-model](data-model.md#chaves-iniciais) ("Constantes que mudam de lugar"): `CACHE_LIMIT_BYTES` e `ROTATE_CHOICES` em `src/spdf/shared/ocr.py`, exportados em `src/spdf/shared/__init__.py`; `src/spdf/extraction/ocr/cache.py` passa a ter `LIMIT_BYTES = CACHE_LIMIT_BYTES` e `src/spdf/cli/app.py` importa `ROTATE_CHOICES` do `shared`. Faz passar T007.
- [X] T011 Criar `src/spdf/config/store.py`, que depende de T008, T009 e T010:
  - `config_dir()` e `config_path()`;
  - o dataclass `ConfigFile` (`data-model.md: ConfigFile.path`, `ConfigFile.exists`, `ConfigFile.readable`, `ConfigFile.values`, `ConfigFile.warnings`, `ConfigFile.backups`);
  - o dataclass `ConfigWarning` (`data-model.md: ConfigWarning.kind`, `ConfigWarning.key`, `ConfigWarning.raw`, `ConfigWarning.message`), com o enum `WarningKind` incluindo `no_location`; o `raw` é cortado em 40 caracteres;
  - `load_config() -> ConfigFile`, com a leitura tolerante; sem pasta de configuração, `path=None` e aviso `no_location` ([R1](research.md#r1-local-do-arquivo));
  - `save(values: dict)`: gravação atômica (temporário na mesma pasta + `fsync` + `os.replace`); cria a pasta se preciso; apaga o arquivo se não houver chaves; sem pasta de configuração, levanta `OSError`;
  - `delete()`, `backup_unreadable() -> Path` e `delete_backups() -> int` ([R3](research.md#r3-gravação-atômica-concorrência-e-cópia-de-segurança)).

  As falhas de gravação levantam `OSError`, que o `search` traduz. Faz passar T005.
- [X] T012 Criar `src/spdf/config/resolve.py`: o enum `ValueSource` e `EffectiveValue` (`data-model.md: EffectiveValue.key`, `.value`, `.source`), com `resolve(key, cli_value, config_file)`. Faz passar T006.
- [X] T013 Exportar a API em `src/spdf/config/__init__.py`: `KEYS`, `ConfigKey`, `ValueKind`, `ConfigValueError`, `find_key`, `load_config`, `ConfigFile`, `ConfigWarning`, `WarningKind`, `config_path`, `resolve`, `EffectiveValue` e `ValueSource`. Rodar `lint-imports`.
- [X] T014 Criar o esqueleto de `src/spdf/search/config_admin.py` ([R12](research.md#r12-reuso-por-outra-interface)):
  - as exceções `ConfigUsageError(ValueError)` e `ConfigFileError(ValueError)`;
  - os dataclasses congelados, campo a campo conforme a seção [Resultados e erros das regras](data-model.md#resultados-e-erros-das-regras-spdfsearchconfig_adminpy):
    - `SettingView` (`data-model.md: SettingView.key`, `SettingView.value`, `SettingView.display`, `SettingView.source`);
    - `SettingsListing` (`data-model.md: SettingsListing.settings`, `SettingsListing.path`, `SettingsListing.file_exists`, `SettingsListing.warnings`, `SettingsListing.backups`);
    - `UpdateOutcome` (`data-model.md: UpdateOutcome.key`, `UpdateOutcome.value`, `UpdateOutcome.display`, `UpdateOutcome.back_to_default`, `UpdateOutcome.path`, `UpdateOutcome.warnings`, `UpdateOutcome.backup`, `UpdateOutcome.removed_backups`);
    - `ExtractRequest` (`data-model.md: ExtractRequest.ocr`, `ExtractRequest.no_ocr`, `ExtractRequest.engine`, `ExtractRequest.dpi`, `ExtractRequest.rotate`, `ExtractRequest.min_chars`, `ExtractRequest.ocr_force`, `ExtractRequest.no_cache`), com `None` significando "não informado";
    - `ExtractSettings` (`data-model.md: ExtractSettings.ocr`, `ExtractSettings.ocr_source`, `ExtractSettings.engine`, `ExtractSettings.engine_source`, `ExtractSettings.dpi`, `ExtractSettings.rotate`, `ExtractSettings.min_chars`, `ExtractSettings.cache_limit`, `ExtractSettings.warnings`);
  - o helper interno `_key_or_usage_error(name)`: chave desconhecida vira `ConfigUsageError` com a sugestão do `difflib` e a lista das chaves (FR-010).

  Exportar em `src/spdf/search/__init__.py`. Nenhuma função imprime ou encerra o programa.

**Checkpoint**: `pytest` e `lint-imports` verdes; nenhum comportamento visível mudou.

---

## Phase 3: User Story 1 — Escolher o motor de OCR uma vez só (Priority: P1) 🎯 MVP

**Goal**: `spdf config set ocr.engine rapidocr` grava a escolha, e as buscas com `--ocr` passam a usá-la; `--ocr-engine` vence numa execução; o `check-ocr` marca o motor em vigor.

**Independent Test**: gravar `rapidocr`, rodar `spdf e ... --ocr` e ver `rapidocr` no resumo; rodar com `--ocr-engine windows` e ver `windows`; `spdf config get ocr.engine` continua `rapidocr`.

### Testes

- [X] T015 [P] [US1] Em `tests/unit/search/test_config_admin.py`, testar o `update_setting`:
  - `update_setting("ocr.engine", "rapidocr")` grava e devolve `UpdateOutcome` (`data-model.md: UpdateOutcome.value`, `.display`, `.path`);
  - motor não instalado (`xyz`) levanta `ConfigUsageError` com "Disponíveis: ...";
  - motor instalado mas não pronto (motor falso com `check()` falhando, por monkeypatch no registro) é gravado, com o aviso em `UpdateOutcome.warnings`;
  - gravar o padrão (`windows`) devolve `back_to_default=True` e remove a chave (FR-004);
  - chave desconhecida `ocr.engin` levanta `ConfigUsageError` sugerindo `ocr.engine`.
- [X] T016 [P] [US1] No mesmo arquivo, testar o `effective_extract_settings`, só para o motor (`data-model.md: ExtractRequest.engine`, `ExtractSettings.engine`, `ExtractSettings.engine_source`):
  - sem nada, `windows`/`default`;
  - com a chave gravada, `rapidocr`/`config`;
  - com `ExtractRequest.engine="windows"`, `windows`/`cli`;
  - com `ocr.engine` gravado e `ExtractRequest.ocr=False`, sem erro (FR-017).
- [X] T017 [P] [US1] `tests/integration/test_config_cli.py`, parte do motor:
  - `spdf config set ocr.engine rapidocr` sai com 0 e imprime a confirmação com o caminho;
  - `spdf config get ocr.engine` imprime só `rapidocr`;
  - `set ocr.engine xyz` e `set ocr.engin x` saem com 2, com as mensagens do [cli-config.md](contracts/cli-config.md#mensagens-e-códigos);
  - `spdf c` continua sendo "No such command" (FR-012).
- [X] T018 [P] [US1] `tests/integration/test_extract_config.py`, com `ocr_tree` e o motor real (pulado se não estiver pronto):
  - com `ocr.engine` gravado (`windows`, ou `rapidocr` se estiver pronto), `spdf e ... --ocr` mostra esse motor no resumo;
  - `--ocr-engine` vence a chave;
  - sem `--ocr`, nenhum OCR e nenhum erro (US1, cenário 4);
  - com `engine = "naoexiste"` escrito à mão, `spdf e ... --ocr` sai com 2 e a mensagem cita `ocr.engine` e `spdf config set ocr.engine` ([cli-ocr-config.md](contracts/cli-ocr-config.md#validação-antes-de-começar-código-2-nada-é-criado));
  - `spdf check-ocr` marca o motor da configuração com `(padrão, da configuração)` e sai com 0 ou 1 conforme ele esteja pronto (FR-018).

### Implementação

- [X] T019 [US1] Em `src/spdf/shared/contracts.py`, acrescentar `ExtractOptions.ocr_engine_source`, com padrão `"default"` (`data-model.md: ExtractOptions.ocr_engine_source`).
- [X] T020 [US1] Em `src/spdf/extraction/ocr/registry.py`, fazer `engine_statuses(default: str = DEFAULT_ENGINE)` marcar `is_default` pelo motor recebido e ordená-lo primeiro; acrescentar `installed_engine_names()`. Exportar em `src/spdf/extraction/__init__.py`.
- [X] T021 [US1] Em `src/spdf/search/ocr_admin.py`:
  - `ocr_status(default_engine, limit)` repassa o motor padrão ao `engine_statuses`;
  - o `validate_ocr(options)` acrescenta à mensagem de recusa a orientação "escolhido na configuração (`ocr.engine`)..." quando `options.ocr_engine_source == "config"`, com o texto do [cli-ocr-config.md](contracts/cli-ocr-config.md).
- [X] T022 [US1] Em `src/spdf/search/config_admin.py`, implementar:
  - `get_setting(name) -> SettingView` (`data-model.md: SettingView.display`, `SettingView.source`);
  - `update_setting(name, raw) -> UpdateOutcome`: valida pelo tipo com `ConfigValueError` → `ConfigUsageError`; para `engine_name`, confere `installed_engine_names()` e o `check()`, que pode gerar aviso em `UpdateOutcome.warnings`; gravar o padrão dá `UpdateOutcome.back_to_default` verdadeiro (`data-model.md: UpdateOutcome.value`, `UpdateOutcome.display`, `UpdateOutcome.back_to_default`, `UpdateOutcome.path`, `UpdateOutcome.warnings`); relê o arquivo antes de gravar; `OSError` vira `ConfigFileError`;
  - `effective_extract_settings(request) -> ExtractSettings`, por enquanto só com o motor, usando `config.resolve` (`data-model.md: ExtractRequest.engine`, `ExtractSettings.engine`, `ExtractSettings.engine_source`).

  Faz passar T015 e T016.
- [X] T023 [US1] Criar `src/spdf/cli/config_cmd.py`:
  - o `typer.Typer` do subcomando `config`, com `invoke_without_command=True`;
  - `get <chave>` e `set <chave> <valor>`, que chamam o `search` e imprimem conforme o [cli-config.md](contracts/cli-config.md);
  - `ConfigUsageError` → stderr e código 2; `ConfigFileError` → stderr e código 1; avisos `⚠` no stderr.

  Registrar em `src/spdf/cli/app.py` com `app.add_typer(config_app, name="config")`, sem atalho.
- [X] T024 [US1] Em `src/spdf/cli/app.py`:
  - o `extract` monta um `ExtractRequest` e obtém o motor em vigor com `effective_extract_settings`, preenchendo `ExtractOptions.ocr_engine` e `.ocr_engine_source`;
  - o `check-ocr` obtém o motor em vigor e chama `ocr_status(default_engine, limit)`, mostrando `(padrão, da configuração)` quando a origem for `config`.

  Faz passar T017 e T018.

**Checkpoint**: US1 utilizável sozinha. Validar com os cenários C2 a C5 do [quickstart](quickstart.md).

---

## Phase 4: User Story 2 — Ver e desfazer o que foi configurado (Priority: P1)

**Goal**: `spdf config` lista tudo, com origem e caminho; `reset <chave>` e `reset --all` voltam ao padrão.

**Independent Test**: alterar uma chave, listar (vê `alterado`), resetar e listar de novo (vê `padrão`); `reset --all` apaga o arquivo.

### Testes

- [X] T025 [P] [US2] Em `tests/unit/search/test_config_admin.py`:
  - `list_settings()` sem arquivo: todas com `source=default` e `file_exists=False` (`data-model.md: SettingsListing.settings`, `.path`, `.file_exists`);
  - com uma chave gravada, ela aparece com `source=config`;
  - `reset_setting("ocr.engine")` remove a chave;
  - `reset_all()` apaga o arquivo;
  - com cópias `config.toml.bak` e `config.toml.2.bak` na pasta, `list_settings().backups` as mostra e `reset_all()` as apaga, com `removed_backups == 2`;
  - `reset_setting` de chave desconhecida levanta `ConfigUsageError`.
- [X] T026 [P] [US2] Em `tests/integration/test_config_cli.py`:
  - `spdf config` sem arquivo mostra todas como `padrão` e "ainda não existe";
  - depois de um `set`, a linha aparece como `alterado`, com o caminho no rodapé (layout do [cli-config.md](contracts/cli-config.md#listagem));
  - `reset ocr.engine` e `reset --all` saem com 0 e imprimem as confirmações;
  - com uma cópia `.bak` na pasta, `spdf config` mostra a linha "Cópias de segurança" e `reset --all` informa "1 cópia de segurança removida";
  - `reset` sem argumentos e `reset ocr.engine --all` saem com 2.

### Implementação

- [X] T027 [US2] Em `src/spdf/search/config_admin.py`, implementar:
  - `list_settings()` (`data-model.md: SettingsListing.settings`, `SettingsListing.path`, `SettingsListing.file_exists`, `SettingsListing.backups`);
  - `reset_setting(name)`;
  - `reset_all()`, ainda sem o caso do arquivo ilegível: apaga o arquivo e as cópias `.bak` existentes, devolvendo `UpdateOutcome.removed_backups` (`data-model.md: UpdateOutcome.key`, `UpdateOutcome.removed_backups`).

  Faz passar T025.
- [X] T028 [US2] Em `src/spdf/cli/config_cmd.py`, implementar a listagem (callback sem subcomando), com a linha "Cópias de segurança" quando houver, e `reset [<chave>] [--all]`, com as validações de uso e a contagem de cópias removidas ([cli-config.md](contracts/cli-config.md)). Faz passar T026.

**Checkpoint**: US1 + US2 = um `spdf config` completo para a chave do motor (C1, C2 e C14 sem arquivo ilegível).

---

## Phase 5: User Story 3 — Ajustar o teto do texto guardado do OCR (Priority: P2)

**Goal**: `ocr.cache_max` controla o teto do cache; o `check-ocr` mostra o teto em vigor; o `set` avisa quando o uso atual já passa do novo teto.

**Independent Test**: gravar `100MB` com o cache acima disso, rodar uma busca com OCR e conferir que o cache fica ≤ 100 MB e que o `check-ocr` mostra "de 100,0 MB".

### Testes

- [X] T029 [P] [US3] Em `tests/unit/extraction/ocr/test_cache.py`, verificar que `stats(limit)` preenche `limit_bytes` com o teto recebido (`data-model.md: CacheStats.limit_bytes`).
- [X] T030 [P] [US3] Em `tests/unit/search/test_config_admin.py`:
  - `update_setting("ocr.cache_max", "100MB")` com o uso do cache acima desse valor (cache temporário preenchido) devolve o aviso de excesso do [cli-config.md](contracts/cli-config.md#mensagens-e-códigos);
  - `effective_extract_settings` devolve `ExtractSettings.cache_limit` vindo da configuração (`data-model.md: ExtractSettings.cache_limit`);
  - `50MB` levanta `ConfigUsageError`.
- [X] T031 [P] [US3] Em `tests/integration/test_extract_config.py`:
  - com `cache_max = "100MB"` escrito e um cache de mais de 100 MB, `spdf e ... --ocr` termina com o cache ≤ 100 MB. Não há helper pronto: gerar o cache na pasta do `SPDF_CACHE_DIR` com `OcrCache.put` e textos sintéticos grandes (ex.: 120 entradas de ~1 MB), seguindo o modelo do `enforce_limit` em `tests/unit/extraction/ocr/test_cache.py`;
  - `spdf check-ocr` mostra "de 100,0 MB".

### Implementação

- [X] T032 [US3] Em `src/spdf/extraction/ocr/cache.py`, implementar `stats(limit_bytes: int = LIMIT_BYTES)`, que preenche `CacheStats.limit_bytes` com o teto recebido (`data-model.md: CacheStats.limit_bytes`). Em `src/spdf/shared/contracts.py`, acrescentar `ExtractOptions.ocr_cache_limit`, com padrão `1 << 30` (`data-model.md: ExtractOptions.ocr_cache_limit`). Faz passar T029.
- [X] T033 [US3] Em `src/spdf/search/extract_pipeline.py`, fazer o `_enforce_cache_limit` usar `options.ocr_cache_limit`. Em `src/spdf/search/ocr_admin.py`, criar `ocr_cache_usage() -> int` e fazer o `ocr_status` repassar o teto ao `stats`.
- [X] T034 [US3] Em `src/spdf/search/config_admin.py`:
  - o aviso de excesso no `update_setting` de `ocr.cache_max`, em `UpdateOutcome.warnings` (`data-model.md: UpdateOutcome.warnings`);
  - `cache_limit` no `effective_extract_settings` (`data-model.md: ExtractSettings.cache_limit`).

  Em `src/spdf/cli/app.py`, repassar `ExtractOptions.ocr_cache_limit` e o teto ao `check-ocr`. Faz passar T030 e T031.

**Checkpoint**: C11 do quickstart.

---

## Phase 6: User Story 4 — Fixar como o OCR lê o meu arquivo e deixá-lo sempre ligado (Priority: P2)

**Goal**: `ocr.enabled`, `ocr.dpi`, `ocr.rotate` e `ocr.min_chars` valem nas buscas; `--no-ocr` desliga o OCR numa execução; o resumo avisa quando o OCR veio da configuração.

**Independent Test**: com `ocr.enabled = sim` e `ocr.rotate = cw`, uma busca sem opções faz OCR com giro fixo e mostra a linha "OCR ligado pela configuração", também com `-q`; com `--no-ocr`, o resultado é o mesmo de uma busca sem OCR.

### Testes

- [X] T035 [P] [US4] Em `tests/unit/search/test_config_admin.py`, o `effective_extract_settings`, parametrizado com as 5 linhas da tabela do [R4](research.md#r4-onde-a-prioridade-é-resolvida) (`data-model.md: ExtractRequest.ocr`, `.no_ocr`, `.ocr_force`, `.no_cache`; `ExtractSettings.ocr`, `.ocr_source`):
  - OCR ligado ou desligado e a origem (`cli`/`config`) em cada linha;
  - `ConfigUsageError` com as mensagens do [cli-ocr-config.md](contracts/cli-ocr-config.md) para `--ocr --no-ocr`, `--ocr-*`/`--no-cache` com OCR desligado (texto idêntico ao da 0.3.0) e `--ocr-*` com `--no-ocr`;
  - chaves gravadas nunca disparam erro;
  - `dpi`, `rotate` e `min_chars` seguem a prioridade (`data-model.md: ExtractSettings.dpi`, `.rotate`, `.min_chars`).
- [X] T036 [P] [US4] Em `tests/unit/report/test_console_config.py`, verificar a linha `ℹ OCR ligado pela configuração ...` do contrato quando `RunReport.ocr_from_config` é verdadeiro, também com `Verbosity.QUIET`, e a ausência da linha quando é falso (`data-model.md: RunReport.ocr_from_config`).
- [X] T037 [P] [US4] Em `tests/integration/test_extract_config.py`, com `ocr_tree` e o motor real (pulado se não estiver pronto):
  - com `enabled = true` e `rotate = "cw"`, `spdf e ... -q` encontra as páginas escaneadas e mostra a linha da configuração;
  - `--no-ocr` não faz OCR e produz o mesmo resultado da 0.3.0 sem `--ocr` (SC-009);
  - `--ocr --no-ocr` e `--no-ocr --ocr-dpi 400` saem com 2;
  - com `enabled = true`, `--ocr-dpi 400` sem `--ocr` é aceito;
  - com `rotate = "cw"` e `dpi = 400` gravados e sem `--ocr`, nenhum OCR e nenhum erro;
  - com `enabled = true` e `engine = "naoexiste"`, a busca sai com 2 e a mensagem sugere `--no-ocr` e `spdf config reset ocr.enabled`.
- [X] T038 [P] [US4] Em `tests/integration/test_config_cli.py`:
  - `set ocr.enabled sim` e `get ocr.enabled` (`sim`);
  - `set ocr.dpi 1000` e `set ocr.rotate diagonal` saem com 2, com faixa e valores aceitos.

### Implementação

- [X] T039 [US4] Em `src/spdf/shared/contracts.py`, acrescentar `ExtractOptions.ocr_source` (`data-model.md: ExtractOptions.ocr_source`) e `RunReport.ocr_from_config` (`data-model.md: RunReport.ocr_from_config`). Em `src/spdf/search/extract_pipeline.py`, preencher `RunReport.ocr_from_config` a partir de `options.ocr_source == "config"`; o agregador em `src/spdf/report/console.py` também recebe o campo.
- [X] T040 [US4] Em `src/spdf/search/config_admin.py`, completar o `effective_extract_settings` com a tabela do R4 (`data-model.md: ExtractRequest.ocr`, `ExtractRequest.no_ocr`, `ExtractRequest.dpi`, `ExtractRequest.rotate`, `ExtractRequest.min_chars`, `ExtractRequest.ocr_force`, `ExtractRequest.no_cache`; `ExtractSettings.ocr`, `ExtractSettings.ocr_source`, `ExtractSettings.dpi`, `ExtractSettings.rotate`, `ExtractSettings.min_chars`) e as mensagens de uso do [cli-ocr-config.md](contracts/cli-ocr-config.md). Com o OCR desligado e sem `ocr.enabled`, a mensagem é a da 0.3.0 (`<opção> só pode ser usado junto com --ocr.`). Em `src/spdf/search/ocr_admin.py`, acrescentar à recusa do `validate_ocr` a linha sobre `ocr.enabled` quando `options.ocr_source == "config"`. Faz passar T035.
- [X] T041 [US4] Em `src/spdf/report/console.py`, imprimir a linha `ℹ OCR ligado pela configuração ...` antes da linha do OCR, também em `QUIET`. Faz passar T036.
- [X] T042 [US4] Em `src/spdf/cli/app.py`:
  - criar a opção `--no-ocr`;
  - substituir o `_validate_ocr_flags` e as validações de faixa duplicadas pelo `effective_extract_settings`, cujo `ConfigUsageError` vira código 2;
  - preencher `ExtractOptions.ocr`, `.ocr_source`, `.ocr_dpi`, `.ocr_rotate` e `.ocr_min_chars` com os valores em vigor.

  Faz passar T037 e T038 e mantém verdes, **sem alteração**, os testes da 002 (`test_extract_ocr*.py`), inclusive a mensagem "só pode ser usado junto com --ocr" (FR-003).

**Checkpoint**: C6 a C10 do quickstart.

---

## Phase 7: User Story 5 — Arquivo com problema não trava o trabalho (Priority: P2)

**Goal**: arquivo ilegível, chave desconhecida ou valor inválido geram aviso visível (stderr, também com `-q`, e no log) e a busca segue; o `set`/`reset <chave>` não sobrescreve um arquivo ilegível; o `reset --all` guarda uma cópia.

**Independent Test**: escrever `dpi = 5000` e `cor = "azul"` à mão, rodar uma busca com `-q` e ver dois avisos com o resultado normal; escrever `[ocr`, tentar `set` (código 1) e depois `reset --all` (cópia `.bak`).

### Testes

- [X] T043 [P] [US5] Em `tests/unit/search/test_config_admin.py`:
  - com arquivo ilegível, `update_setting` e `reset_setting` levantam `ConfigFileError` sem alterar o arquivo (FR-015);
  - com arquivo ilegível, `reset_all()` devolve `UpdateOutcome.backup` com o caminho `.bak` e `removed_backups == 0`, mantendo as cópias anteriores (`data-model.md: UpdateOutcome.backup`, `UpdateOutcome.removed_backups`);
  - sem pasta de configuração (monkeypatch como no T005), `update_setting` e `reset_all` levantam `ConfigFileError`;
  - `OSError` na gravação vira `ConfigFileError`;
  - `ExtractSettings.warnings` traz os avisos da leitura (`data-model.md: ExtractSettings.warnings`).
- [X] T044 [P] [US5] Em `tests/integration/test_extract_config.py`:
  - com `dpi = 5000` e `cor = "azul"`, `spdf e ... -q` mostra os dois avisos no stderr, no formato do [config-file.md](contracts/config-file.md#regras), e sai com o mesmo código de uma busca sem configuração (SC-002);
  - com `--log`, o log contém `config-warning`;
  - com `[ocr` escrito, `spdf e` e `spdf check-ocr` avisam "Configuração ignorada" e seguem com os padrões;
  - `spdf clear-cache` não mostra aviso.
- [X] T045 [P] [US5] Em `tests/integration/test_config_cli.py`:
  - com `[ocr`, `spdf config` lista os padrões com o aviso no fim;
  - `set ocr.dpi 400` sai com 1 e o arquivo fica idêntico;
  - `reset --all` sai com 0, informa `config.toml.bak` e que o próximo `reset --all` apaga as cópias; um segundo ciclo com arquivo ilegível cria `config.toml.2.bak`; um `reset --all` final, sem arquivo, informa "2 cópias de segurança removidas" e a pasta fica vazia;
  - com a pasta de configuração sem permissão de escrita (pulado se não der para simular), `set` sai com 1.

### Implementação

- [X] T046 [US5] Em `src/spdf/search/config_admin.py`:
  - recusa com `ConfigFileError` quando `ConfigFile.readable` é falso no `update_setting`/`reset_setting` (`data-model.md: ConfigFile.readable`), ou quando `ConfigFile.path` é `None` (`data-model.md: ConfigFile.path`);
  - `reset_all()` com arquivo ilegível: `backup_unreadable()` sem apagar as cópias anteriores, preenchendo `UpdateOutcome.backup` (`data-model.md: UpdateOutcome.backup`);
  - repasse dos avisos em `SettingsListing.warnings` e `ExtractSettings.warnings` (`data-model.md: SettingsListing.warnings`, `ExtractSettings.warnings`).

  Faz passar T043.
- [X] T047 [US5] Em `src/spdf/shared/contracts.py`, acrescentar `ExtractOptions.config_warnings` (`data-model.md: ExtractOptions.config_warnings`). Em `src/spdf/search/extract_pipeline.py`, gravar cada aviso no log como `config-warning <mensagem>` logo depois de abrir o log.
- [X] T048 [US5] Em `src/spdf/cli/app.py` (`extract` e `check-ocr`) e `src/spdf/cli/config_cmd.py`:
  - imprimir os avisos no stderr com `⚠ Configuração:`, antes de qualquer outra saída e também com `-q`;
  - no `spdf config`, só no fim da listagem;
  - repassar `config_warnings` ao `ExtractOptions`;
  - no `reset --all`, imprimir o caminho da cópia e a frase "O próximo spdf config reset --all apaga as cópias."

  Faz passar T044 e T045.

**Checkpoint**: C12 a C14 do quickstart.

---

## Phase 8: User Story 6 — Etapas futuras acrescentam suas preferências (Priority: P3)

**Goal**: comprovar que acrescentar uma chave é só declarar uma entrada em `KEYS` (FR-023, SC-005).

**Independent Test**: uma chave fictícia, declarada só por monkeypatch, funciona em listagem, `get`, `set`, `reset`, validação e prioridade.

- [ ] T049 [P] [US6] Criar `tests/unit/config/test_extensibility.py`. Acrescentar por monkeypatch, em `spdf.config.keys.KEYS`, a chave fictícia `demo.level` (`int_range` de 1 a 9, padrão 5, `cli_option="--demo-level"`) e verificar:
  - `list_settings()` a mostra;
  - `update_setting("demo.level", "7")` grava em `[demo]`;
  - `"10"` levanta `ConfigUsageError`;
  - `reset_setting` remove a chave;
  - `config.resolve` dá prioridade ao valor da "linha de comando";
  - nenhum outro módulo precisou mudar (o teste não toca em nada além de `KEYS`).
- [ ] T050 [US6] Documentar "Como acrescentar uma chave de configuração" em `CONTRIBUTING.md`:
  - declarar em `KEYS`;
  - se houver opção de linha de comando, levar o valor em vigor ao `ExtractOptions`, como o `effective_extract_settings` faz para o OCR;
  - testes esperados.

  Citar a 003 (`fuzzy.threshold`) como próximo exemplo.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [ ] T051 [P] Criar `docs/adr/0012-configuracao-permanente.md`, com o TOML em `%APPDATA%`, a prioridade, o pacote `config` abaixo do `search`, as regras em `search/config_admin.py` para reuso pela futura interface de janela e o gravador TOML próprio. Pôr na lista de `docs/adr/README.md`.
- [ ] T052 [P] Atualizar `docs/ARQUITETURA.md`:
  - §4 (diagrama e regras com o `config` na camada dos filtros);
  - §9 (estrutura de pastas);
  - §10 (stack: `tomllib`);
  - local do arquivo de configuração ao lado do cache.
- [ ] T053 [P] Atualizar `docs/CLI.md` (FR-026):
  - nova seção `spdf config`, a partir do [cli-config.md](contracts/cli-config.md) e do [config-file.md](contracts/config-file.md);
  - `--no-ocr` e a regra "exige o OCR ligado" na tabela de OCR;
  - `check-ocr` com `(padrão, da configuração)` e o teto em vigor;
  - nota de prioridade.
- [ ] T054 [P] Atualizar `README.md`, com um exemplo curto de `spdf config set ocr.enabled sim` e `--no-ocr`, e `docs/ROADMAP.md`, marcando a 009 como ✅ Implementada (v0.4.0), com link para a spec, e mantendo "Próximas: 003".
- [ ] T055 Versão `0.4.0`:
  - `__version__` em `src/spdf/__init__.py`;
  - entrada em `CHANGELOG.md` (Added: `spdf config`, chaves, `--no-ocr`; Changed: opções `--ocr-*` exigem o OCR ligado, `check-ocr` mostra o motor e o teto em vigor).
- [ ] T056 Auditoria dos Princípios I e II:
  - busca em `src/spdf/config/` e `src/spdf/search/config_admin.py` por gravações (`open(` w/x/a, `os.replace`, `mkdir`, `remove`), confirmando que todas ficam dentro de `config_dir()`;
  - confirmar que todo arquivo criado na pasta de configuração (`config.toml`, temporários e cópias `.bak`) é apagado por `spdf config reset --all` (Princípio II);
  - confirmar que o arquivo não guarda termos nem caminhos (FR-025).

  Registrar em `specs/009-config/checklists/validation.md`.
- [ ] T057 Rodar `pytest`, `lint-imports` e `pytest -m benchmark -s` (sem regressão em relação à 0.3.0), e executar os cenários C1 a C15 do [quickstart.md](quickstart.md). Registrar o resultado de cada um em `specs/009-config/checklists/validation.md`.

---

## Dependencies & Execution Order

```
Setup (T001–T002) ──► Foundational (T003–T014) ──► US1 (T015–T024) ──┬──► US2 (T025–T028)
                                                                     ├──► US3 (T029–T034)
                                                                     ├──► US4 (T035–T042)
                                                                     └──► US5 (T043–T048) ──► US6 (T049–T050) ──► Polish (T051–T057)
```

- **US1** cria o `config_cmd.py`, o `effective_extract_settings` e a ligação do `extract`/`check-ocr` com o `search`; por isso as outras histórias dependem dela.
- **US2 a US5** são independentes entre si em comportamento, mas mexem nos mesmos arquivos (`config_admin.py`, `config_cmd.py`, `app.py`). A ordem recomendada é a das prioridades: US2 → US3 → US4 → US5.
- **US6** depende das funções do `config_admin` prontas (US2).
- **Dentro de cada história:** testes primeiro, depois `shared` → `config`/`extraction` → `search` → `report` → `cli`, a ordem das camadas do import-linter.

### Parallel Opportunities

| Fase | Grupo paralelo |
|---|---|
| Foundational (testes) | T003, T004, T005, T006 e T007 |
| Foundational (impl.) | T008 e T009; depois T010 → T011 → T012 → T013 → T014 |
| US1 (testes) | T015, T016, T017 e T018 (T015/T016 no mesmo arquivo: escrever em sequência) |
| US3 (testes) | T029, T030 e T031 |
| US4 (testes) | T035, T036, T037 e T038 |
| US5 (testes) | T043, T044 e T045 |
| Polish | T051 a T054 |

## Parallel Example: Foundational

```text
Task: "T003 tests/unit/config/test_values.py"
Task: "T004 tests/unit/config/test_toml_writer.py"
Task: "T005 tests/unit/config/test_store.py"
Task: "T006 tests/unit/config/test_resolve.py"
Task: "T007 tests/unit/config/test_keys.py"

Task: "T008 src/spdf/config/values.py"
Task: "T009 src/spdf/config/toml_writer.py"
```

## Implementation Strategy

1. **Setup e Foundational:** o pacote `spdf.config` completo e testado, sem mudança visível.
2. **US1 (MVP):** escolher o motor uma vez. **Validar** com C2 a C5.
3. **US2:** listar e desfazer, que fecha o mínimo utilizável do `spdf config`.
4. **US3, US4 e US5:** teto do cache, OCR sempre ligado e tolerância a arquivo com problema.
5. **US6 e Polish:** prova de extensibilidade, ADR, documentação, `0.4.0` e validação.

Ao final, a versão `0.4.0` está pronta na branch `feat/009-config`. **O merge na `main` só acontece a pedido do usuário.**

## Notes

- Commits por tarefa ou grupo lógico, em Conventional Commits em inglês, com o módulo como escopo (ex.: `feat(config): add value kinds and toml writer`).
- Evitar:
  - o `cli` importar `spdf.config` ou `extraction` (só `search` e `shared`);
  - funções do `search/config_admin.py` que imprimam ou chamem `typer.Exit`;
  - trocar de motor automaticamente;
  - gravar fora de `config_dir()`;
  - guardar termos ou caminhos de entrada na configuração.
