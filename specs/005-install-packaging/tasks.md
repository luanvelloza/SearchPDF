---

description: "Task list for feature 005 — installation and packaging"
---

# Tasks: Instalação e empacotamento

**Input**: Design documents from `specs/005-install-packaging/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI). Em cada história, os testes vêm primeiro e
devem falhar antes da implementação.
- O teste que gera o executável leva o marcador `packaging` e fica fora da execução padrão, como
  o `benchmark`.
- Os testes dos scripts do PATH nunca tocam o PATH real: só as funções puras de texto.
- Os cenários que exigem um Windows limpo são manuais ([quickstart](quickstart.md)).

**Organization**: tarefas agrupadas por história.
- Citações como `data-model.md: Edição.engines` apontam a definição canônica do campo.
- Comandos, saídas e códigos estão nos contratos: [distribution](contracts/distribution.md),
  [maintenance](contracts/maintenance.md) e [cli-changes](contracts/cli-changes.md).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**:
  - US1: instalação pelo Python;
  - US2: dependências travadas;
  - US3: executável;
  - US4: dados compartilhados.

---

## Phase 1: Setup

**Purpose**: governança e ferramenta antes de qualquer código.

- [X] T001 Emenda da constituição **2.2.1 → 2.3.0** (MINOR) via `/speckit-constitution`, em
  `.specify/memory/constitution.md`, com o texto do *Complexity Tracking* do [plano](plan.md).
  - "Restrições de Arquitetura e Tecnologia" troca a linha "Dependências instaladas via `pip`, em
    ambiente virtual (`.venv`)" pelo registro com versões exatas e hashes (`uv.lock`), pela
    instalação no `.venv` a partir dele, pela atualização deliberada (testes e verificação de
    vulnerabilidades) e pela conferência de nome, autor, origem e licença antes de aceitar uma
    dependência nova.
  - "Licença" ganha o alcance da regra: "A regra vale para o que é distribuído com o spdf: as
    dependências do programa e dos extras e tudo o que for copiado para dentro do pacote (ex.: o
    executável-base do empacotador). Ferramentas usadas só no desenvolvimento, nos testes, na
    verificação ou na geração do pacote, e que não vão nele, podem ter copyleft fraco (LGPL,
    MPL). Copyleft forte (GPL, AGPL) continua proibido também nelas."
  - O *Sync Impact Report* lista os follow-ups: `CONTRIBUTING.md`, ADR 0017.
  - Nenhum outro princípio muda.
- [X] T002 Instalar o uv na máquina do mantenedor (`winget install --id=astral-sh.uv -e`),
  conferir `uv --version` (≥ 0.9.17, por causa do `exclude-newer` e do `uv tool`) e anotar a
  versão para a T018 (`required-version`).

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: nenhuma história começa antes desta fase. O comportamento do programa não muda.

- [X] T003 Em `pyproject.toml`, mover `dev` de `[project.optional-dependencies]` para
  `[dependency-groups]` (PEP 735) com o mesmo conteúdo. O `dev` não inclui mais o
  `spdf[ocr]`: os motores vêm de `--all-extras`
  ([R3](research.md#r3-registro-de-versões-uvlock)). Registrar o marcador `packaging` em
  `[tool.pytest.ini_options]` (`markers`; `addopts = "-m 'not benchmark and not packaging'"`) e
  criar `tests/packaging/__init__.py`.
- [X] T004 Atualizar os comandos do ambiente de desenvolvimento em `CONTRIBUTING.md` ("Ambiente
  de desenvolvimento") e `README.md` (fim do arquivo) para
  `python -m pip install -e . --group dev` mais os extras de OCR (provisório até a T018, que troca
  pelo `uv sync`). Recriar o `.venv` e conferir a suíte verde (`pytest`, `lint-imports`).

**Checkpoint**: base pronta; `spdf[dev]` deixou de existir; mesma suíte verde.

---

## Phase 3: User Story 1 - Instalar pelo Python com um comando (Priority: P1) 🎯 MVP

**Goal**: o `spdf` é instalado de uma tag do GitHub com um comando, com os motores escolhidos,
exige Python 3.14 e recebe só versões dentro das faixas testadas; as dicas dos motores apontam o
guia.

**Independent Test**: [quickstart Q4](quickstart.md#q4-instalação-pelo-python-us1-sc-001). O
`uv tool install` a partir da branch instala, `spdf --version` funciona num terminal novo, e a
reinstalação mantém a configuração e o cache.

### Tests for User Story 1 ⚠️

- [X] T005 [P] [US1] Criar `tests/architecture/test_packaging_rules.py` com:
  - `requires-python == ">=3.14"` ([R2](research.md#r2-python-314-como-mínimo));
  - toda dependência direta (do `[project]` e de cada extra) tem mínimo e teto
    (`data-model.md: Faixa testada.mínimo`, `Faixa testada.teto`);
  - nenhum extra se chama `dev`.
- [X] T006 [P] [US1] Ajustar os testes das dicas de instalação para o texto do contrato
  ([cli-changes](contracts/cli-changes.md#dica-de-instalação-dos-motores)):
  - `tests/unit/extraction/ocr/test_rapidocr_engine.py` (razão "não está instalado. Veja ...");
  - um teste equivalente para o motor do Windows simulando a ausência do `winrt`;
  - `tests/integration/test_ocr_command.py`: a linha "nenhum motor instalado" aponta o guia
    (com `discover_engines` vazio).

### Implementation for User Story 1

- [X] T007 [US1] Em `pyproject.toml`, aplicar as faixas de
  [R4](research.md#r4-faixas-testadas-no-pyprojecttoml)
  (`data-model.md: Faixa testada.mínimo`, `Faixa testada.teto`):
  - o mínimo de cada uma é a versão hoje instalada no `.venv`;
  - os tetos são os da tabela da R4;
  - `requires-python = ">=3.14"`.

  Faz passar a T005. Atualizar `CORE_DEPENDENCIES` em
  `tests/architecture/test_core_dependencies.py` só se algum nome mudar.
- [X] T008 [US1] Trocar as dicas de instalação
  ([R15](research.md#r15-mensagens-que-citavam-pip-install)):
  - `INSTALL_HINT` em `src/spdf/extraction/ocr/engines/windows.py` e
    `src/spdf/extraction/ocr/engines/rapidocr.py`;
  - a linha "nenhum motor instalado" em `src/spdf/cli/ocr_cmd.py`.

  Faz passar a T006.
- [X] T009 [US1] Criar `docs/INSTALACAO.md` com as seções 1, 3, 4, 6 e 7 do
  [contrato](contracts/distribution.md#3-guia-docsinstalacaomd): qual forma escolher, instalação
  pelo Python (uv, motores, atualizar com a tag, `uv tool update-shell`, remover, repositório
  privado com Git e login, "Versão testada: Python 3.14"; só o uv, sem alternativa com pipx),
  motores de OCR, qual `spdf` está rodando e problemas comuns (Python antigo, `spdf` não
  reconhecido). As seções 2 e 5 ficam marcadas para a US3 e a US4.
- [X] T010 [US1] Em `README.md`, trocar a seção "Instalação" por um resumo de duas formas, com
  requisitos (Windows 10/11; Python 3.14 só na instalação pelo Python), apontando
  `docs/INSTALACAO.md`; a instalação para desenvolvimento passa para o fim, em "Desenvolvimento".
- [X] T011 [US1] Validar o [Q4](quickstart.md#q4-instalação-pelo-python-us1-sc-001) com a branch
  publicada: `uv tool install --python 3.14 "spdf[windows-ocr] @ git+...@feat/005-install-packaging"`.
  Anotar o resultado em `specs/005-install-packaging/checklists/validation.md` (criar).

**Checkpoint**: US1 entregue: o `spdf` instala de uma tag com um comando, sem lock ainda.

---

## Phase 4: User Story 2 - Dependências travadas, conferidas e atualizadas de propósito (Priority: P2)

**Goal**: `uv.lock` com hashes para tudo; ambiente de desenvolvimento a partir dele; quarentena
de 7 dias; scripts de atualização, de verificação de vulnerabilidades e de licenças; roteiro de
versão no `CONTRIBUTING.md`.

**Independent Test**: [quickstart Q1–Q3](quickstart.md#q1-registro-de-versões-us2-sc-004).
Recriar o `.venv` dá as versões do registro, um hash alterado é recusado, e a atualização, a
auditoria e as licenças rodam com os códigos do contrato.

### Tests for User Story 2 ⚠️

- [X] T012 [P] [US2] Em `tests/architecture/test_packaging_rules.py`, acrescentar
  (`data-model.md: Registro de versões`, `data-model.md: Quarentena.exclude-newer`):
  - `uv.lock` existe;
  - todo pacote externo tem pelo menos um arquivo com hash `sha256`;
  - todo nome de dependência direta do `pyproject.toml` aparece nele;
  - `[tool.uv] exclude-newer` é uma data ISO-8601 absoluta (não uma duração).
- [X] T013 [P] [US2] Criar `tests/unit/scripts/__init__.py` e
  `tests/unit/scripts/test_licenses.py`, com distribuições falsas (carregar `scripts/licenses.py`
  por caminho):
  - origem da licença, por ordem: `License-Expression`, classificador, `license-overrides.toml`
    (`data-model.md: Item da lista de licenças.licença`);
  - `direta` × `indireta` (`data-model.md: Item da lista de licenças.relação`);
  - situação (`data-model.md: Item da lista de licenças.situação`): MIT e Apache-2.0 permitidas,
    MPL-2.0 indireta permitida e direta proibida, GPL-3.0 proibida, sem licença desconhecida;
  - `--check` dá código 1 com proibida ou desconhecida;
  - as ferramentas (`dev`, `build`, `audit`) ficam fora da lista;
  - `--tools` confere só as ferramentas: LGPL e MPL aceitas, GPL e AGPL dão código 1.
- [X] T014 [P] [US2] Criar `tests/unit/scripts/test_audit_deps.py`, com a saída JSON do
  pip-audit simulada:
  - leitura de `packaging/audit-exceptions.toml` (`data-model.md: Exceção de vulnerabilidade.id`,
    `.package`, `.reason`, `.review_by`); exceção vencida vira bloqueio;
  - classificação `aceita`/`bloqueia` (`data-model.md: Resultado da verificação de
    vulnerabilidades.situação`);
  - códigos 0, 1 e 2 e as mensagens do
    [contrato](contracts/maintenance.md#scriptsaudit_depspy).
- [X] T015 [P] [US2] Criar `tests/unit/scripts/test_update_deps.py`:
  - a data da quarentena é hoje − 7 dias em UTC (`data-model.md: Quarentena.exclude-newer`);
  - `--security NOME=DATA` grava `exclude-newer-package`
    (`data-model.md: Quarentena.exclude-newer-package`);
  - resumo entre dois `uv.lock` de exemplo (versão antiga → nova, marcando indiretas);
  - detecção de versão fora da faixa testada.

### Implementation for User Story 2

- [X] T016 [US2] Criar `scripts/update_deps.py` conforme
  [contracts/maintenance.md](contracts/maintenance.md#scriptsupdate_depspy) e
  [R5](research.md#r5-atualização-deliberada-e-quarentena-de-7-dias): só biblioteca padrão
  (`tomllib`, `subprocess`), editando o `pyproject.toml` sem perder comentários (substituição da
  linha `exclude-newer`), com `data-model.md: Quarentena.exclude-newer` e
  `Quarentena.exclude-newer-package`. Faz passar a T015.
- [X] T017 [US2] Criar `scripts/audit_deps.py` e `packaging/audit-exceptions.toml` (vazio, com
  comentário de formato), conforme
  [contracts/maintenance.md](contracts/maintenance.md#scriptsaudit_depspy) e
  [R6](research.md#r6-verificação-de-vulnerabilidades): `uv export` com hashes para um arquivo
  temporário, pip-audit com `--format json`, exceções válidas como `--ignore-vuln`
  (`data-model.md: Exceção de vulnerabilidade.id`, `.package`, `.reason`, `.review_by`;
  `data-model.md: Resultado da verificação de vulnerabilidades.situação`). Faz passar a T014.
- [X] T018 [US2] Gerar o registro:
  - em `pyproject.toml`: `[dependency-groups] audit = ["pip-audit"]`;
    `[tool.uv] exclude-newer = "<hoje − 7 dias>"` (`data-model.md: Quarentena.exclude-newer`) e
    `required-version = ">=<versão da T002>"`;
  - criar `.python-version` na raiz com `3.14`;
  - `uv lock`, versionar o `uv.lock` (`data-model.md: Registro de versões.arquivos + hash
    SHA-256`, `Registro de versões.marcadores`);
  - recriar o `.venv` com `uv sync --locked --all-extras`;
  - `uv run pytest` e `uv run lint-imports` verdes;
  - trocar os comandos provisórios da T004 no `CONTRIBUTING.md` e no `README.md` pelos do
    [contrato](contracts/maintenance.md#ambiente-de-desenvolvimento).

  Faz passar a T012.
- [X] T019 [US2] Criar `scripts/licenses.py` e `packaging/license-overrides.toml` conforme
  [contracts/maintenance.md](contracts/maintenance.md#scriptslicensespy) e
  [R7](research.md#r7-lista-de-licenças) (`data-model.md: Item da lista de licenças.licença`,
  `.relação`, `.situação`), com o modo `--tools` para as ferramentas. Gerar
  `THIRD_PARTY_LICENSES.md` com todos os extras. Faz passar a T013.
- [X] T020 [US2] `CONTRIBUTING.md`: seções "Dependências" e "Roteiro de uma versão", conforme
  [contracts/maintenance.md](contracts/maintenance.md#roteiro-de-uma-versão-contributing):
  - atualizar com quarentena;
  - correção de segurança;
  - verificação de vulnerabilidades e exceções;
  - licenças;
  - **aceitar uma dependência nova** (FR-013: nome, autor, origem, licença, necessidade,
    registrados no plano da funcionalidade; cuidado com nomes sugeridos por IA);
  - **fontes de alerta**: os alertas do Dependabot no GitHub (Settings → Code security →
    Dependabot alerts, sem PRs automáticos) e `audit_deps.py` no início de cada funcionalidade;
  - a suíte em cada versão do Python declarada como testada (`uv run --python 3.X pytest`);
  - rodar os testes com avisos de descontinuação tratados como erro
    (`uv run pytest -W error::DeprecationWarning`), para ver cedo o que vai quebrar;
  - subseção **"Trocar a versão do Python"**: branch própria, `uv python install 3.X`, trocar o
    `.python-version`, `update_deps.py`, testar nas duas versões, decidir entre trocar o mínimo
    ou ampliar a faixa e registrar no guia, aqui e no CHANGELOG;
  - subseção **"Começar numa máquina nova"**: `winget install --id=astral-sh.uv -e`, Git,
    `git clone`, `uv sync --locked --all-extras`, `uv run pytest` (o uv instala o Python 3.14).

  Incluir a frase "O ambiente de desenvolvimento é sempre criado pelo uv; outros jeitos não são
  suportados." Trocar a frase de licenças da seção de ambiente pela referência ao script.
- [X] T021 [P] [US2] Criar `docs/adr/0017-dependencias-travadas.md`: `uv.lock`, faixas, quarentena
  com data absoluta, pip-audit, lista de licenças e alternativas (pip-tools, `pylock.toml`). Pôr
  no índice em `docs/adr/README.md`.
- [X] T022 [US2] Validar o [Q1–Q3](quickstart.md#q1-registro-de-versões-us2-sc-004) e anotar em
  `specs/005-install-packaging/checklists/validation.md`; rodar
  `scripts/audit_deps.py` e resolver ou justificar o que aparecer.

**Checkpoint**: US2 entregue: tudo travado e conferido; o desenvolvimento usa o uv.

---

## Phase 5: User Story 3 - Usar o `spdf` sem Python (executável empacotado) (Priority: P3)

**Goal**: pacote `.zip` gerado pelo cx_Freeze a partir do registro, só com o motor do Windows,
com `instalar.cmd`/`remover.cmd`, `LEIA-ME.txt`, licenças e SHA-256; a edição aparece no
`spdf ocr` e no `--version`; `-w` e Ctrl+C funcionam.

**Independent Test**: [quickstart Q5–Q11](quickstart.md#q5-gerar-o-executável-us3-fr-019).
`pytest -m packaging` passa, e num Windows limpo o guia leva ao primeiro `find` em até 10 min com
os mesmos resultados da instalação pelo Python.

### Protótipo (antes dos testes)

- [X] T023 [US3] Protótipo do cx_Freeze ([R8](research.md#r8-empacotador-cx_freeze-em-pasta),
  "verificar no protótipo"):
  - grupo `build = ["cx_Freeze"]` no `pyproject.toml`, `uv lock`;
  - `packaging/windows/freeze.py` mínimo, gerado à mão num ambiente
    `uv sync --locked --no-default-groups --no-editable --extra windows-ocr --group build`.

  Conferir no `spdf.exe`:
  - `spdf ocr` lista o windows (metadados e *entry points* presentes; se não, copiar a
    `dist-info`);
  - `find -w 4` com Ctrl+C sem processos sobrando (com `freeze_support` provisório);
  - partida ≤ 2 s;
  - nada no Temp;
  - tamanho da pasta.

  Conferir as licenças dos grupos `build` e `audit` com `scripts/licenses.py --tools` (ou à mão,
  se a T019 ainda não existir), pela regra das ferramentas da T001; com GPL ou AGPL, parar.

  Registrar o resultado numa seção "Resultado do protótipo" na R8 do `research.md`. **Se
  falhar**, parar e decidir com o usuário: PyInstaller com emenda de licença, ou outra opção.

### Tests for User Story 3 ⚠️

- [X] T024 [P] [US3] Criar `tests/unit/shared/test_edition.py`:
  - sem arquivo → `None`;
  - `SPDF_EDITION_FILE` com `{"name": "executável", "engines": ["windows"]}` → `Edition`
    (`data-model.md: Edição.name`, `Edição.engines`);
  - JSON inválido, campo faltando ou lista vazia → `RuntimeError` com mensagem clara;
  - `OTHER_ENGINES_HINT` com o texto do
    [contrato](contracts/cli-changes.md#spdf-ocr).
- [X] T025 [P] [US3] Criar `tests/unit/extraction/ocr/test_registry_edition.py`, com a edição
  simulada:
  - `discover_engines()` só devolve os motores de `Edição.engines`;
  - `load_engine("rapidocr")` → `ValueError` "Motor de OCR desconhecido: rapidocr. Disponíveis:
    windows." + dica;
  - sem edição, tudo como hoje.
- [X] T026 [P] [US3] Integração com `SPDF_EDITION_FILE` (fixture nova em `tests/conftest.py`):
  - `tests/integration/test_ocr_command.py`: a linha de outros motores aparece **uma vez** no
    `spdf ocr`, sem linha do rapidocr, e não aparece no `find` nem no `ocr fill`;
  - `--ocr-engine rapidocr` no `find` → código 2 com a dica;
  - `ocr.engine = rapidocr` na configuração → linha "não está instalado" + dica, código 1;
  - `ocr.engine = rapidocr` na configuração e `find --ocr` → código 2 com a dica;
  - `tests/integration/test_root_cli.py`: `--version` → `spdf {__version__} (executável)` com a
    edição e `spdf {__version__}` sem (sem número fixo no teste).
- [X] T027 [P] [US3] Em `tests/architecture/test_packaging_rules.py`: a primeira instrução de
  `spdf.cli.main()` é `multiprocessing.freeze_support()` (AST)
  ([R10](research.md#r10-processos-e-ctrlc-no-executável)).
- [X] T028 [P] [US3] Criar `tests/packaging/test_path_script.py`, chamando as funções puras de
  `packaging/windows/spdf-path.ps1` pelo PowerShell (`-NoProfile -Command`, com dot-source), sem
  tocar o Registro:
  - acrescenta no fim sem duplicar;
  - troca uma entrada antiga do `spdf`;
  - remove só a nossa;
  - mantém o texto e a ordem das outras entradas, inclusive com `%USERPROFILE%` e entradas
    vazias;
  - PATH vazio;
  - comparação sem diferenciar maiúsculas e minúsculas e com barra final.

  Os casos vêm do [contrato](contracts/distribution.md#instalarcmd).
- [X] T029 [US3] Criar `tests/packaging/test_exe.py` (marcador `packaging`): roda
  `scripts/build_exe.py --output <tmp>`, descompacta e confere:
  - o conteúdo (`data-model.md: Pacote do executável.conteúdo`);
  - o `.sha256` (`data-model.md: Pacote do executável.impressão digital`);
  - `--version` com "(executável)";
  - `spdf ocr`;
  - `find -w 2` numa árvore de `tests/pdf_factory.py` com o hash da entrada igual antes e depois;
  - Ctrl+C (`CTRL_BREAK_EVENT`) sem `spdf.exe` sobrando (psutil);
  - Temp sem novidades;
  - a lista de arquivos da pasta do programa é a mesma antes e depois dos comandos;
  - `--version` ≤ 2 s na segunda execução.

### Implementation for User Story 3

- [X] T030 [US3] Criar `src/spdf/shared/edition.py` (`Edition`, `current_edition()` com cache e
  `SPDF_EDITION_FILE`, `OTHER_ENGINES_HINT`) e exportar em `src/spdf/shared/__init__.py`
  ([R9](research.md#r9-edição-do-executável-e-motores);
  `data-model.md: Edição.name`, `Edição.engines`). Faz passar a T024.
- [X] T031 [US3] Em `src/spdf/extraction/ocr/registry.py`: filtro de `discover_engines()` pela
  edição e a dica na mensagem de motor desconhecido. Faz passar a T025.
- [X] T032 [US3] Mudanças na CLI:
  - `src/spdf/cli/ocr_cmd.py` (`show_status`): a linha `ℹ` com `OTHER_ENGINES_HINT` depois dos
    motores, só com edição;
  - `src/spdf/cli/app.py` (`_print_version`): sufixo `(executável)`;
  - `src/spdf/cli/__init__.py` (`main`): `multiprocessing.freeze_support()` como primeira
    instrução.

  Faz passar a T026 e a T027.
- [ ] T033 [US3] Finalizar `packaging/windows/freeze.py`
  ([R8](research.md#r8-empacotador-cx_freeze-em-pasta),
  [R14](research.md#r14-segundo-ponto-de-entrada-janela-013)):
  - lista de executáveis com um item (`spdf`, base `console`) e o comentário do `spdf-gui` da 013;
  - `packages` com `spdf` e `winrt`;
  - `excludes` (rapidocr, onnxruntime, numpy, tkinter, unittest);
  - `include_msvcr`;
  - cópia da `dist-info` se o protótipo mostrou que é preciso.
- [ ] T034 [US3] Criar `packaging/windows/spdf-path.ps1` (funções puras do PATH; `-Install` e
  `-Uninstall`), `packaging/windows/instalar.cmd` e `packaging/windows/remover.cmd`, conforme
  [R11](research.md#r11-pacote-e-scripts-de-instalação) e o
  [contrato](contracts/distribution.md#instalarcmd):
  - Registro com `DoNotExpandEnvironmentNames` e `ExpandString`; `WM_SETTINGCHANGE`;
  - `%LOCALAPPDATA%\Programs\spdf` com troca por renomeação; `spdf` em uso → código 1;
  - mensagens, lembrete dos dados e pausa no fim.

  Faz passar a T028.
- [ ] T035 [P] [US3] Criar `packaging/windows/LEIA-ME.txt`: o guia curto do executável (os
  passos de [distribution §2](contracts/distribution.md#passos-do-guia), atualizar, remover, onde
  ficam os dados, aviso do Windows) e o endereço do guia completo.
- [ ] T036 [US3] Criar `scripts/build_exe.py` conforme
  [contracts/maintenance.md](contracts/maintenance.md#scriptsbuild_exepy):
  - tag × versão (`-dev` fora da tag);
  - ambiente novo a partir do registro (`data-model.md: Pacote do executável.origem`);
  - cx_Freeze;
  - `edition.json` (`data-model.md: Pacote do executável.edição`; `Edição.engines` = `["windows"]`);
  - `licenses.py --check/--output/--texts`;
  - teste rápido;
  - montagem do pacote com o nome e o conteúdo (`data-model.md: Pacote do executável.nome`,
    `.conteúdo`), `.zip` e `.sha256` (`data-model.md: Pacote do executável.impressão digital`).

  Faz passar a T029 (`uv run pytest -m packaging`).
- [ ] T037 [US3] `docs/INSTALACAO.md`, seção 2 (executável: onde buscar enquanto o repositório for
  privado, `Get-FileHash`, Desbloquear, instalar, atualizar, remover, aviso do Windows,
  antivírus) e seção 4 (o que o executável traz e a dica de outros motores), conforme
  [R12](research.md#r12-conferência-do-pacote-e-aviso-do-windows) e
  [R17](research.md#r17-distribuição-enquanto-o-repositório-é-privado).
- [ ] T038 [P] [US3] Criar `docs/adr/0015-empacotamento-e-distribuicao.md`:
  - uv a partir de tags;
  - cx_Freeze em pasta (PyInstaller recusado pela licença; Nuitka, Briefcase e embeddable);
  - edição;
  - `.zip` com scripts;
  - só o motor do Windows;
  - segundo executável previsto para a 013.

  Pôr no índice em `docs/adr/README.md`.
- [ ] T039 [US3] Validar o Q5 na máquina do mantenedor e o Q6–Q11 num Windows limpo (máquina
  virtual ou computador de um colega); anotar em
  `specs/005-install-packaging/checklists/validation.md`, com o tempo do Q6 (SC-002) e o tamanho
  do pacote.

**Checkpoint**: US3 entregue: um colega sem Python instala e usa o `spdf`.

---

## Phase 6: User Story 4 - Os mesmos dados em qualquer forma de instalação (Priority: P4)

**Goal**: as pastas da configuração e do cache são as mesmas em todas as formas, sem migração,
e a decisão para a Store está registrada.

**Independent Test**: [quickstart Q12](quickstart.md#q12-partida-e-dados-compartilhados-sc-006-us4).
Uma preferência gravada pela instalação pelo Python é lida pelo executável, e a ADR 0016 descreve
a Store.

### Tests for User Story 4 ⚠️

- [ ] T040 [P] [US4] Criar `tests/unit/test_data_locations.py`: com e sem `SPDF_EDITION_FILE`,
  as pastas padrão da configuração (`src/spdf/config/store.py`) e do cache
  (`default_cache_dir`) são `%APPDATA%\spdf` e `%LOCALAPPDATA%\spdf`
  (`data-model.md: Lugar dos dados`), com `APPDATA`/`LOCALAPPDATA` simulados e sem as variáveis
  de teste.

### Implementation for User Story 4

- [ ] T041 [P] [US4] Criar `docs/adr/0016-lugar-dos-dados-e-msix.md`
  ([R13](research.md#r13-lugar-dos-dados-e-o-pacote-msix); `data-model.md: Lugar dos dados`):
  - as pastas não mudam;
  - tabela por forma de instalação;
  - para a 014, `ExcludedDirectories` + `unvirtualizedResources`, a reserva
    (`FileSystemWriteVirtualization` desligada) e o que acontece se a Store recusar.

  Pôr no índice em `docs/adr/README.md`.
- [ ] T042 [US4] Documentação dos dados:
  - `docs/INSTALACAO.md`, seção 5 ("Onde ficam os seus dados": iguais em todas as formas e como
    apagar);
  - `docs/CLI.md` (onde ficam a configuração e o cache, citando a ADR 0016);
  - `docs/ARQUITETURA.md` (seção nova "Distribuição": formas de instalação, edição, pacote,
    lugar dos dados).
- [ ] T043 [US4] Validar o
  [Q12](quickstart.md#q12-partida-e-dados-compartilhados-sc-006-us4) e anotar em
  `specs/005-install-packaging/checklists/validation.md`.

**Checkpoint**: US4 entregue.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T044 [P] Documentação restante:
  - `docs/CLI.md`: `--version` com a edição, a linha de outros motores no `spdf ocr`, a mensagem
    de motor desconhecido e as dicas novas ([cli-changes](contracts/cli-changes.md)); a instalação
    dos motores (linhas 134–135) aponta `docs/INSTALACAO.md`;
  - `docs/ROADMAP.md`: 005 implementada (v0.9.0); próxima: 012.
- [ ] T045 Versão `0.9.0` em `src/spdf/__init__.py` e entrada no `CHANGELOG.md`:
  - **Added:** instalação pelo Python com um comando, executável, `uv.lock`, scripts de
    manutenção, guia de instalação;
  - **Changed:** Python 3.14 mínimo, faixas de versão, `dev` como grupo, dicas dos motores
    apontam o guia;
  - links de comparação.

  Conferir que o teste de `--version` usa `__version__`.
- [ ] T046 Revisão dos Princípios I e II:
  - nos scripts e no programa, nada grava na pasta de entrada nem na pasta do programa;
  - os scripts do PATH só tocam `HKCU\Environment\Path` e `%LOCALAPPDATA%\Programs\spdf`;
  - a verificação de vulnerabilidades manda só nomes e versões de pacotes.

  Registrar em `specs/005-install-packaging/checklists/validation.md`.
- [ ] T047 Validação final em `specs/005-install-packaging/checklists/validation.md`:
  - `uv run pytest`, `uv run lint-imports`, `uv run python -W error -m compileall -q src tests
    scripts`;
  - `uv run pytest -m packaging`;
  - `scripts/audit_deps.py`;
  - `scripts/licenses.py --check`;
  - o resumo do Q1 ao Q12, com o resultado de cada um.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Fase 1):** a T001 (emenda) vem antes de qualquer mudança de dependências; a T002 (uv)
  antes da US2.
- **Foundational (Fase 2):** bloqueia todas as histórias.
- **US1 (Fase 3):** depende da Fase 2.
- **US2 (Fase 4):** depende da Fase 2 e da T007 (faixas no `pyproject.toml`, para o primeiro
  `uv lock` já sair com elas). Na prática, depois da US1.
- **US3 (Fase 5):** depende da US2 (o executável é gerado só a partir do registro, FR-019, e o
  `build_exe.py` usa o `licenses.py`). O protótipo (T023) pode começar assim que a T018 existir.
- **US4 (Fase 6):** independente no código (só testes e documentação). A validação Q12 precisa da
  US1 e da US3.
- **Polish (Fase 7):** depois de todas.

### Within Each Phase

- Testes primeiro (devem falhar), depois a implementação: `shared` → `extraction` → `cli` →
  `packaging/` → `scripts/` → documentação.
- Tarefas no mesmo arquivo não são paralelas entre si:
  - `pyproject.toml`: T003, T007, T018, T023;
  - `tests/architecture/test_packaging_rules.py`: T005, T012, T027;
  - `docs/INSTALACAO.md`: T009, T037, T042;
  - `tests/integration/test_ocr_command.py`: T006, T026.

### Parallel Opportunities

- **US1:** T005 e T006 juntos; depois T007 e T008 (arquivos diferentes); T009 e T010 juntos.
- **US2:** T012, T013, T014 e T015 juntos; depois T016, T017 e T019 em paralelo; T021 junto com
  qualquer uma.
- **US3:** depois da T023, T024 a T028 juntos; T030 → T031 → T032 em sequência; T034, T035 e T038
  em paralelo; T036 depois da T033 e da T034.
- **US4:** T040 e T041 juntos, em paralelo com a US3.

---

## Parallel Example: User Story 2

```bash
# Testes da US2 juntos:
Task: "T012 Regras do uv.lock em tests/architecture/test_packaging_rules.py"
Task: "T013 Licenças em tests/unit/scripts/test_licenses.py"
Task: "T014 Auditoria em tests/unit/scripts/test_audit_deps.py"
Task: "T015 Atualização em tests/unit/scripts/test_update_deps.py"

# Scripts em paralelo (arquivos diferentes):
Task: "T016 scripts/update_deps.py"
Task: "T017 scripts/audit_deps.py"
Task: "T019 scripts/licenses.py"
```

## Parallel Example: User Story 3

```bash
# Depois do protótipo (T023), testes juntos:
Task: "T024 tests/unit/shared/test_edition.py"
Task: "T025 tests/unit/extraction/ocr/test_registry_edition.py"
Task: "T026 tests/integration (edição)"
Task: "T027 freeze_support em test_packaging_rules.py"
Task: "T028 tests/packaging/test_path_script.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Fase 1 (emenda e uv) e Fase 2 (grupo `dev`, marcador `packaging`).
2. US1: faixas, Python 3.14, dicas, guia da instalação pelo Python.
3. **Parar e validar:** Q4. Você já instala o `spdf` de qualquer terminal.

### Incremental Delivery

1. Base + US1 → instalação pelo Python.
2. US2 → registro travado, quarentena, auditoria, licenças; desenvolvimento com o uv.
3. US3 → executável para os colegas (protótipo primeiro).
4. US4 → dados documentados e ADR da Store.
5. Polish → documentação, ADRs no índice, versão 0.9.0 e validação.

---

## Notes

- **[P]** = arquivos diferentes, sem dependência pendente.
- Commits no padrão Conventional Commits, em inglês, por tarefa ou grupo lógico (ex.:
  `build(deps): lock dependencies with uv (005 US2)`).
- Nada de merge na `main` sem pedido do usuário.
- Se o protótipo do cx_Freeze (T023) falhar, a troca de empacotador é uma decisão do usuário (a
  alternativa exige emenda de licença).
