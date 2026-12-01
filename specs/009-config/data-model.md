# Data Model: Configuração permanente (`spdf config`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Research**: [research.md](research.md)

As entidades novas ficam em `spdf/config/`; os campos novos de contratos existentes ficam em `spdf/shared/contracts.py`.

---

## ConfigKey (`spdf/config/keys.py`)

Declaração de uma chave configurável. Todas ficam na tupla `KEYS`; acrescentar uma chave = acrescentar uma entrada (FR-023).

| Campo | Tipo | Regra |
|---|---|---|
| `name` | `str` | `seção.nome`, minúsculas e `_` (ex.: `ocr.min_chars`); único em `KEYS` (FR-024) |
| `kind` | `ValueKind` | `choice`, `int_range`, `bool`, `size`, `engine_name` ([R6](research.md#r6-declaração-das-chaves-e-validação)) |
| `default` | `str \| int \| bool` | Valor do programa quando nada foi informado; DEVE passar na própria validação |
| `description` | `str` | Uma linha, em português, para a listagem |
| `cli_option` | `str \| None` | Opção do `extract` que vence a chave numa execução (ex.: `--ocr-dpi`) |
| `choices` | `tuple[str, ...]` | Só para `choice` |
| `minimum`, `maximum` | `int \| None` | Para `int_range` (valor) e `size` (bytes) |

Comportamento derivado do `kind` (sem código por chave):
- `parse(text) -> value`: converte o texto digitado no `set`; levanta `ConfigValueError` com a mensagem dos valores aceitos.
- `from_file(raw) -> value`: valida o valor lido do TOML (tipo e faixa).
- `to_file(value)` e `display(value)`: formato gravado e formato exibido.

### Chaves iniciais

| `name` | `kind` | `default` | Faixa / valores | `cli_option` | Origem |
|---|---|---|---|---|---|
| `ocr.enabled` | `bool` | `false` | sim/não | `--ocr` / `--no-ocr` | FR-022a |
| `ocr.engine` | `engine_name` | `windows` | nome bem formado; no `set`, instalado | `--ocr-engine` | FR-017, R7 |
| `ocr.dpi` | `int_range` | `300` | 72 a 600 | `--ocr-dpi` | FR-022 |
| `ocr.rotate` | `choice` | `auto` | `auto`, `cw`, `ccw`, `180`, `none` | `--ocr-rotate` | FR-022 |
| `ocr.min_chars` | `int_range` | `50` | 0 ou mais | `--ocr-min-chars` | FR-022 |
| `ocr.cache_max` | `size` | 1 GB (`1 << 30`) | 100 MB a 100 GB | — | FR-020 |

Os padrões vêm das constantes que já existem (`DEFAULT_ENGINE`, `LIMIT_BYTES`, `ROTATE_CHOICES` e os padrões do `ExtractOptions`). Um teste garante que os dois lugares concordam.

**Constantes que mudam de lugar:** como o `config` só pode importar `shared`, `LIMIT_BYTES` (hoje em `extraction/ocr/cache.py`) e `ROTATE_CHOICES` (hoje em `cli/app.py`) passam para `spdf/shared/ocr.py`, como `CACHE_LIMIT_BYTES` e `ROTATE_CHOICES`. Os módulos atuais continuam expondo os nomes antigos, importando-os do `shared`.

---

## ConfigFile (`spdf/config/store.py`)

O resultado de ler o arquivo uma vez.

| Campo | Tipo | Regra |
|---|---|---|
| `path` | `Path \| None` | `config_dir() / "config.toml"` ([R1](research.md#r1-local-do-arquivo)); `None` quando nem `APPDATA` nem a pasta do usuário existem |
| `exists` | `bool` | O arquivo existe |
| `readable` | `bool` | `False` se o TOML for inválido, não for UTF-8 ou não puder ser aberto |
| `values` | `dict[str, value]` | Só as chaves **conhecidas e válidas** gravadas |
| `warnings` | `tuple[ConfigWarning, ...]` | Na ordem em que aparecem no arquivo |
| `backups` | `tuple[Path, ...]` | Cópias `config.toml.bak` e `config.toml.N.bak` existentes na pasta, em ordem ([R3](research.md#r3-gravação-atômica-concorrência-e-cópia-de-segurança)) |

Estados:

```
ausente ──set──▶ válido ◀──set/reset <chave>──▶ válido
   ▲               │
   └──reset --all──┘   (apaga o arquivo e as cópias .bak)

ilegível ──set / reset <chave>──▶ recusado, código 1 (arquivo intacto)
ilegível ──reset --all──▶ cópia config.toml[.N].bak + ausente  (o próximo reset --all apaga as cópias)
indisponível (sem pasta) ──set / reset──▶ recusado, código 1
```

- **Arquivo vazio:** `exists=True`, `readable=True`, `values={}`, sem avisos.
- **Gravação:** só as chaves com valor diferente do padrão (FR-004). Se não sobrar nenhuma, o arquivo é apagado.

---

## ConfigWarning (`spdf/config/store.py`)

| Campo | Tipo | Regra |
|---|---|---|
| `kind` | `WarningKind` | `unreadable`, `unknown_key`, `invalid_value`, `no_location` (sem pasta de configuração) |
| `key` | `str \| None` | Nome completo (`ocr.dpi`) ou da seção desconhecida |
| `raw` | `str \| None` | O valor encontrado, como texto (cortado em 40 caracteres) |
| `message` | `str` | Uma linha em português, com o caminho do arquivo quando `unreadable` |

---

## EffectiveValue (`spdf/config/resolve.py`)

O valor de uma chave numa execução, após a prioridade (FR-002).

| Campo | Tipo | Regra |
|---|---|---|
| `key` | `ConfigKey` | |
| `value` | `str \| int \| bool` | |
| `source` | `ValueSource` | `cli`, `config` ou `default` |

`resolve(key, cli_value, config_file) -> EffectiveValue`: o `cli_value` é `None` quando a opção não foi informada.

---

## Resultados e erros das regras (`spdf/search/config_admin.py`)

Usados por qualquer interface ([R12](research.md#r12-reuso-por-outra-interface)). Nenhuma função imprime ou encerra o programa.

| Entidade | Campos | Uso |
|---|---|---|
| `SettingView` | `key: ConfigKey`, `value`, `display: str`, `source: ValueSource` | Uma linha de `list_settings()` |
| `SettingsListing` | `settings: tuple[SettingView, ...]`, `path: Path \| None`, `file_exists: bool`, `warnings: tuple[ConfigWarning, ...]`, `backups: tuple[Path, ...]` | Resultado de `list_settings()`; `backups` vem de `ConfigFile.backups` |
| `UpdateOutcome` | `key: ConfigKey \| None`, `value`, `display: str`, `back_to_default: bool`, `path: Path`, `warnings: tuple[str, ...]`, `backup: Path \| None`, `removed_backups: int` | Resultado de `update_setting`, `reset_setting` e `reset_all`. Só no `reset_all`: `key` é `None`; `backup` vem preenchido quando o arquivo era ilegível; `removed_backups` conta as cópias apagadas quando o arquivo era legível ou ausente (senão, 0) |
| `ExtractRequest` | `ocr: bool`, `no_ocr: bool`, `engine`, `dpi`, `rotate`, `min_chars` (`None` = não informado), `ocr_force: bool`, `no_cache: bool` | O que o usuário pediu nesta execução |
| `ExtractSettings` | `ocr: bool`, `ocr_source: str \| None`, `engine: str`, `engine_source: ValueSource`, `dpi`, `rotate`, `min_chars`, `cache_limit: int`, `warnings: tuple[ConfigWarning, ...]` | Resultado de `effective_extract_settings(request)`; o CLI monta o `ExtractOptions` com ele |
| `ConfigUsageError` | `message: str` | Chave desconhecida, valor inválido, motor não instalado, combinação inválida de opções → código 2 no CLI |
| `ConfigFileError` | `message: str` | Arquivo ilegível no `set`/`reset <chave>`, falha ao gravar → código 1 no CLI |

`ConfigUsageError` e `ConfigFileError` são subclasses de `ValueError`, como os erros que o `search` já devolve ao CLI.

---

## Campos novos em contratos existentes (`spdf/shared/contracts.py`)

Todos têm padrão que reproduz a 0.3.0 (FR-003).

| Contrato | Campo novo | Tipo | Padrão | Uso |
|---|---|---|---|---|
| `ExtractOptions` | `ocr_source` | `str \| None` | `None` | `"cli"` ou `"config"` quando `ocr=True`: mensagens (FR-019, FR-022d) |
| `ExtractOptions` | `ocr_engine_source` | `str` | `"default"` | De onde veio o motor: mensagem de recusa (FR-019) |
| `ExtractOptions` | `ocr_cache_limit` | `int` | `1 << 30` | Teto em vigor (FR-021) |
| `ExtractOptions` | `config_warnings` | `tuple[str, ...]` | `()` | Gravados no log (FR-016) |
| `RunReport` | `ocr_from_config` | `bool` | `False` | Linha do resumo (FR-022d) |

`ocr_engine` deixa de ser `None` quando o motor vem da configuração: o CLI passa o nome em vigor. `engine_name()` continua com o `DEFAULT_ENGINE` como último recurso.

Sem mudança em `CacheStats`: o `OcrCache.stats(limit)` passa a preencher `limit_bytes` com o teto recebido. O `EngineStatus.is_default` passa a seguir o motor em vigor, que o `ocr_status(default_engine, limit)` recebe.
