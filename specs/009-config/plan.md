# Implementation Plan: Configuração permanente (`spdf config`)

**Branch**: `feat/009-config` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/009-config/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Guardar preferências do usuário em `%APPDATA%\spdf\config.toml` e administrá-las pelo novo subcomando `spdf config` (listar, `get`, `set`, `reset`, `reset --all`).

- **Chaves iniciais:** `ocr.enabled` (padrão **desligado**), `ocr.engine`, `ocr.dpi`, `ocr.rotate`, `ocr.min_chars` e `ocr.cache_max`.
- **Prioridade:** linha de comando → arquivo → padrão do programa. As regras (prioridade, OCR ligado ou não, validações do `set`) ficam no `search`, em `search/config_admin.py`. O CLI só traduz argumentos e imprime, e a futura interface de janela poderá chamar as mesmas funções. O pipeline recebe um `ExtractOptions` com valores prontos, então os filtros não mudam.
- **Nova opção `--no-ocr`:** desliga o OCR numa execução. A regra da 002 "opções `--ocr-*` exigem `--ocr`" passa a ser "exigem o OCR ligado".
- **Arquivo com problema:** nunca trava. Gera aviso e usa os padrões. A gravação é atômica e o `reset --all` guarda uma cópia do arquivo ilegível.
- **Código:** novo pacote `spdf.config` (chaves, valores, arquivo), abaixo do `search` e independente dos filtros. As chaves são declaradas numa tupla, de modo que a 003 acrescenta a sua com uma entrada.
- **Sem dependências novas:** a leitura usa o `tomllib` e a gravação usa um gravador próprio mínimo.
- **Versão:** `0.4.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`, necessário para o `tomllib`), sem mudança

**Primary Dependencies**: nenhuma nova. Leitura com `tomllib` e sugestão de chave com `difflib`, ambos da biblioteca padrão; gravação TOML própria ([R2](research.md#r2-ler-e-gravar-toml))

**Storage**: um arquivo TOML em `%APPDATA%\spdf\config.toml`, com gravação atômica (`os.replace`). O cache de OCR da 002 não muda, exceto pelo teto, que passa a ser um parâmetro

**Testing**: pytest. Fixture `autouse` com `SPDF_CONFIG_DIR` isolado ([R10](research.md#r10-estratégia-de-testes)); motor falso da 002 para o `extract` com OCR; import-linter com a nova camada

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**: ler a configuração em < 50 ms (SC-006). O medido foi ~2 ms ([R11](research.md#r11-desempenho))

**Constraints**:
- nada dentro da entrada (I);
- arquivo sem dados pessoais (II);
- avisos sempre visíveis (III);
- OCR continua desligado por padrão (IV);
- sem dependência obrigatória nova (IV);
- arquivo nunca corrompido (SC-008).

**Scale/Scope**: 6 chaves, 1 subcomando com 4 formas, 1 opção nova (`--no-ocr`) e mudanças pontuais em `check-ocr` e no resumo

Não há itens `NEEDS CLARIFICATION`. Dois ajustes de redação na spec, encontrados na pesquisa, foram aplicados ([R7](research.md#r7-ocrengine-motor-não-instalado) e [R8](research.md#r8-avisos-e-mensagens)).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | A configuração só é gravada pelo `spdf config`, que não recebe pasta de entrada; o `extract` só **lê** o arquivo. O arquivo fica no perfil e não guarda caminhos nem termos (FR-025). A fixture de integridade continua em todos os testes com entrada | ✅ | ✅ |
| **II. 100% local** | O arquivo é local, sem dados pessoais. `%APPDATA%` pode acompanhar um perfil móvel corporativo; o que viaja são só preferências, e o texto do OCR continua em `%LOCALAPPDATA%`. Pode ser apagado por comando: `spdf config reset --all` apaga o arquivo e as cópias `.bak`, que aparecem na listagem (ajuste do `/speckit-analyze`) | ✅ | ✅ |
| **III. Nada em silêncio** | Arquivo ilegível, chave desconhecida e valor inválido geram aviso, também com `--quiet` e no log. O resumo diz quando o OCR foi ligado pela configuração. Um motor gravado e indisponível é **recusado**, nunca trocado em silêncio ([R7](research.md#r7-ocrengine-motor-não-instalado)) | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | O padrão do programa continua **OCR desligado**. `ocr.enabled = sim` é uma ativação explícita do usuário (como digitar `--ocr`), visível no resumo e desfeita com `--no-ocr` ou `reset`. Nenhuma dependência nova | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Local padrão do Windows para preferências (`%APPDATA%`), com alternativa se a variável faltar; caminhos via `pathlib` | ✅ | ✅ |
| **VI. Verificado por teste** | O import-linter ganha o `config` na camada dos filtros (independente deles, abaixo do `search`). O teste de dependências do núcleo continua valendo. Há testes de prioridade, de arquivo inválido e de gravação atômica | ✅ | ✅ |
| **VII. Simplicidade incremental** | Tupla de chaves declarativa, sem plugins nem biblioteca de esquema. Só as chaves pedidas; `--workers`, saída padrão e `--ocr-force` ficam fora | ✅ | ✅ |
| **Licença MIT** | Nenhuma dependência nova | ✅ | ✅ |
| **Estilo arquitetural / ADR** | Um pacote novo fora do pipeline (o `config` é um serviço do CLI, não um filtro). Registrado no ADR 0012 e na ARQUITETURA §4 e §9; está nas tarefas | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | `config`, `get`, `set`, `reset`, `--all`, `--no-ocr`; chaves em inglês; `0.4.0`, CHANGELOG, `docs/CLI.md` e ROADMAP (FR-026) | ✅ | ✅ |

**Resultado:** sem violações. Não há *Complexity Tracking*.

## Project Structure

### Documentation (this feature)

```text
specs/009-config/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-config.md           # spdf config: formas, saídas, códigos
│   ├── config-file.md          # formato e leitura do config.toml
│   └── cli-ocr-config.md       # --no-ocr, prioridade, mensagens, check-ocr
├── checklists/requirements.md
└── tasks.md                    # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml                      # import-linter: spdf.config na camada dos filtros e no contrato de independência

src/spdf/
├── __init__.py                     # __version__ = "0.4.0"
├── config/                         # NOVO: chaves, valores e arquivo (importa só shared + stdlib)
│   ├── __init__.py                 #   API: KEYS, load_config, resolve, set_value, reset_value, reset_all, config_path
│   ├── keys.py                     #   ConfigKey, ValueKind, KEYS (as 6 chaves iniciais)
│   ├── values.py                   #   parse/validação/exibição por tipo (bool, int_range, choice, size, engine_name)
│   ├── store.py                    #   local do arquivo, leitura tolerante + avisos, gravação atômica, cópia .bak
│   ├── toml_writer.py              #   gravador TOML mínimo (tabelas de um nível)
│   └── resolve.py                  #   EffectiveValue, prioridade cli → arquivo → padrão
├── shared/ocr.py                   # + CACHE_LIMIT_BYTES e ROTATE_CHOICES, movidos para cá (o config só importa shared)
├── shared/contracts.py             # ExtractOptions: ocr_source, ocr_engine_source, ocr_cache_limit,
│                                   #   config_warnings; RunReport: ocr_from_config
├── extraction/ocr/
│   ├── cache.py                    # stats(limit) com o teto recebido
│   └── registry.py                 # engine_statuses(default) marca o motor em vigor
├── search/
│   ├── ocr_admin.py                # ocr_status(default_engine, limit); mensagem de recusa citando a configuração
│   ├── config_admin.py             # NOVO: regras de configuração para qualquer interface (CLI hoje, janela depois):
│   │                               #   list_settings, update_setting, reset_setting, reset_all, effective_extract_settings
│   └── extract_pipeline.py         # teto em vigor no enforce_limit; config_warnings no log; ocr_from_config
├── report/console.py               # linha "OCR ligado pela configuração"
└── cli/
    ├── app.py                      # --no-ocr; pede os valores em vigor ao search; avisos no stderr; check-ocr
    └── config_cmd.py               # NOVO: subcomando config (só argumentos, impressão e códigos de saída)

tests/
├── conftest.py                     # fixture autouse SPDF_CONFIG_DIR isolado
├── unit/config/                    # values, toml_writer, store (leitura tolerante, atômica, .bak), resolve, chave fictícia
├── unit/search/test_config_admin.py  # regras do set/reset e do OCR ligado, chamando as funções diretamente
├── integration/test_config_cli.py  # spdf config de ponta a ponta
├── integration/test_extract_config.py  # extract/check-ocr com configuração, --no-ocr
└── architecture/                   # contratos do import-linter atualizados

docs/ARQUITETURA.md, docs/CLI.md, docs/adr/0012-configuracao-permanente.md, docs/adr/README.md,
docs/ROADMAP.md, README.md, CHANGELOG.md
```

**Structure Decision**:
- **`spdf.config` abaixo do `search`:** guarda chaves, valores e o arquivo, e importa só `shared`. Fica no contrato de independência junto com os filtros, que não o conhecem ([R5](research.md#r5-lugar-na-arquitetura)).
- **Regras no `search` (`config_admin.py`):** prioridade, decisão de OCR ligado, validação contra os motores instalados e aviso do teto do cache. É o mesmo padrão do `ocr_admin.py` da 002. As funções devolvem resultados e avisos ou levantam erros com mensagem; não imprimem nem encerram o programa. Assim a futura interface de janela (mesma máquina, convivendo com o CLI) reaproveita tudo ([R12](research.md#r12-reuso-por-outra-interface)).
- **CLI só como apresentação:** `cli/config_cmd.py` traduz argumentos, imprime `✔`/`⚠`/`✖` e escolhe o código de saída; o `app.py` faz o mesmo para o `extract` e o `check-ocr`.
- **Filtros sem mudança de regra:** só recebem dois parâmetros que antes eram constantes, o teto e o motor padrão.
