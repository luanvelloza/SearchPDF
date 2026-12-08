# Implementation Plan: Instalação e empacotamento

**Branch**: `feat/005-install-packaging` (a partir de `main` em `2fcbb75`) | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-install-packaging/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

O `spdf` passa a ter duas formas de instalação e um controle das dependências. O comportamento
do programa quase não muda.

- **Instalação pelo Python:** `uv tool install` direto de uma tag do GitHub, com os motores como
  extras e o Python 3.14 instalado pelo próprio uv quando faltar
  ([R1](research.md#r1-instalação-pelo-python-uv-tool-install-a-partir-de-uma-tag),
  [R2](research.md#r2-python-314-como-mínimo)).
- **Dependências travadas:**
  - `uv.lock` com hashes, usado no desenvolvimento, nos testes e no executável;
  - tetos no `pyproject.toml`;
  - atualização deliberada com quarentena de 7 dias;
  - verificação de vulnerabilidades com pip-audit;
  - lista de licenças gerada por um script.

  Ver [R3](research.md#r3-registro-de-versões-uvlock) a [R7](research.md#r7-lista-de-licenças).
- **Executável:** pasta gerada pelo cx_Freeze a partir do registro, só com o motor do Windows.
  Vai num `.zip` com `instalar.cmd`/`remover.cmd`, que copiam para
  `%LOCALAPPDATA%\Programs\spdf` e editam só o PATH do usuário, com o SHA-256 ao lado
  ([R8](research.md#r8-empacotador-cx_freeze-em-pasta),
  [R11](research.md#r11-pacote-e-scripts-de-instalação),
  [R12](research.md#r12-conferência-do-pacote-e-aviso-do-windows)).
- **Mudanças no programa:**
  - a "edição" do executável (lista de motores, uma linha no `spdf ocr`, `--version`)
    ([R9](research.md#r9-edição-do-executável-e-motores));
  - `freeze_support()` na entrada ([R10](research.md#r10-processos-e-ctrlc-no-executável));
  - as dicas de instalação dos motores passam a apontar o guia
    ([R15](research.md#r15-mensagens-que-citavam-pip-install)).
- **Dados:** as pastas não mudam. A ADR 0016 registra como o pacote da Store (014) vai
  compartilhá-las ([R13](research.md#r13-lugar-dos-dados-e-o-pacote-msix)).
- **Governança:** emenda MINOR na constituição (**2.3.0**) antes do código; ADRs 0015, 0016 e
  0017.
- **Versão:** `0.9.0`.

## Technical Context

**Language/Version**: Python 3.14. O `requires-python` passa de `>=3.12` para `>=3.14` (R2).

**Primary Dependencies**:
- **Do programa:** nenhuma nova; ganham teto as atuais (R4).
- **Ferramentas novas:**
  - **uv** (MIT/Apache-2.0): fora do registro, porque é a ferramenta que o lê;
  - **cx_Freeze** (licença derivada da PSF): grupo `build`;
  - **pip-audit** (Apache-2.0): grupo `audit`.

**Storage**: sem mudança: `%APPDATA%\spdf\config.toml` e `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3`.
Novo arquivo de dados só no executável: `spdf/shared/edition.json` (R9).

**Testing**: pytest, como hoje, mais:
- testes de arquitetura das regras de empacotamento;
- testes dos scripts do PATH (PowerShell chamado pelo pytest);
- teste do executável com o marcador `packaging`, fora da execução padrão;
- `quickstart.md` manual num Windows limpo (R16).

**Target Platform**: Windows 10/11 x64.

**Project Type**: CLI, com empacotamento (pasta compactada) e um guia de instalação.

**Performance Goals**: SC-006 (`spdf --version` no executável ≤ 2 s a partir da segunda execução);
SC-002 (primeiro `find` em ≤ 10 min seguindo o guia, num Windows limpo).

**Constraints**:
- o executável não grava na própria pasta nem no Temp (FR-015);
- os scripts nunca tocam o PATH do sistema e preservam as entradas `%VAR%` do usuário (R11);
- nada é baixado na primeira execução, e tudo funciona sem internet (FR-016, SC-009);
- o executável é gerado só a partir do `uv.lock` (FR-019).

**Scale/Scope**:
- 1 módulo novo (`shared/edition.py`) e 4 arquivos alterados no programa (registro, `ocr_cmd`,
  `app`, `cli/__init__`), mais as dicas dos 2 motores;
- 4 scripts de manutenção;
- 1 pasta `packaging/`;
- 1 guia novo (`docs/INSTALACAO.md`);
- 3 ADRs;
- 1 emenda na constituição.

Não há itens `NEEDS CLARIFICATION`. O que só se confirma construindo o executável (metadados no
cx_Freeze, `-w`, partida, tamanho) é a primeira tarefa da história 3, com o PyInstaller como
alternativa de reserva (R8).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1** (passa a **2.3.0** com a emenda do *Complexity Tracking*).

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | O executável roda o mesmo código; a integridade da entrada (hash antes e depois, nada criado) é conferida também no executável (teste `packaging` e quickstart) | ✅ | ✅ |
| **II. 100% local; cache apagável** | Nada sai da máquina durante o uso; nada é baixado na primeira execução. Os dados continuam no perfil e apagáveis por comando. O guia de remoção explica como apagá-los. A verificação de vulnerabilidades manda só nomes e versões de pacotes públicos, em manutenção, nunca dados do usuário | ✅ | ✅ |
| **III. Nada em silêncio** | Motor não incluído recusado com mensagem e código 2; dicas de instalação corretas (R15); scripts avisam quando o `spdf` está aberto; vulnerabilidade ou licença incompatível impede a versão | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | Motores continuam extras na instalação pelo Python. O executável leva só o motor do Windows (~2 MB); o RapidOCR (~287 MB) fica fora | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Caminhos longos, perfil com acento e OneDrive conferidos no executável; PATH pelo Registro, sem `setx`; sem administrador | ✅ | ✅ |
| **VI. Verificado por teste** | Contratos do import-linter inalterados (`edition` no `shared`, lido pelo `extraction` e pelo `cli`). Novos testes de arquitetura: `freeze_support`, tetos, `requires-python`, `uv.lock` com hashes. Teste do executável com o marcador `packaging` | ✅ | ✅ |
| **VII. Simplicidade incremental** | Sem instalador MSI, sem atualização automática, sem MSIX nesta etapa; scripts de licença e auditoria só com a biblioteca padrão e uma ferramenta da PyPA | ✅ | ✅ |
| **Restrição: "dependências instaladas via `pip`, em `.venv`"** | O registro e o ambiente passam a ser do **uv** (que cria o mesmo `.venv`) | ⚠️ | ✅ após a emenda 2.3.0 |
| **Licença MIT** | cx_Freeze (derivada da PSF), uv (MIT/Apache), pip-audit (Apache). PyInstaller (GPL com exceção) **não** é adotado. A lista de licenças passa a ser gerada e conferida a cada versão | ✅ | ✅ |
| **ADR / ARQUITETURA** | ADR 0015 (empacotamento e distribuição), 0016 (lugar dos dados e MSIX), 0017 (dependências travadas). ARQUITETURA ganha a seção de distribuição | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | Nenhuma opção nova; `0.9.0`; CHANGELOG, README, `docs/CLI.md`, `docs/INSTALACAO.md`, `CONTRIBUTING.md`, ROADMAP | ✅ | ✅ |

**Resultado:** uma restrição precisa de emenda, que é a primeira tarefa, antes do código (ver
*Complexity Tracking*). Não há violação de princípio.

## Project Structure

### Documentation (this feature)

```text
specs/005-install-packaging/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── distribution.md     # instalação pelo Python, pacote .zip, scripts, guia: comandos e saídas
│   ├── maintenance.md      # registro, atualização, auditoria, licenças, geração do executável
│   └── cli-changes.md      # --version, spdf ocr e mensagens dos motores (edição e dicas)
├── checklists/requirements.md
└── tasks.md                # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml                      # requires-python >=3.14; tetos; [dependency-groups] dev, build,
                                    # audit; [tool.uv] exclude-newer; versão 0.9.0 (via __init__)
uv.lock                             # NOVO: registro de versões com hashes

src/spdf/
├── __init__.py                     # 0.9.0
├── shared/
│   ├── edition.py                  # NOVO: Edition, current_edition(), OTHER_ENGINES_HINT
│   └── __init__.py                 # exporta os nomes acima
├── extraction/ocr/
│   ├── registry.py                 # filtro pela edição; dica no "motor desconhecido"
│   └── engines/{windows,rapidocr}.py   # INSTALL_HINT aponta o guia
└── cli/
    ├── __init__.py                 # main(): multiprocessing.freeze_support()
    ├── app.py                      # --version com a edição
    └── ocr_cmd.py                  # linha única de outros motores; "nenhum motor" aponta o guia

packaging/
├── windows/
│   ├── freeze.py                   # NOVO: configuração do cx_Freeze (lista de executáveis)
│   ├── instalar.cmd                # NOVO
│   ├── remover.cmd                 # NOVO
│   ├── spdf-path.ps1               # NOVO: funções puras do PATH + instalar/remover
│   └── LEIA-ME.txt                 # NOVO: guia curto dentro do pacote
├── audit-exceptions.toml           # NOVO: vulnerabilidades aceitas, com justificativa
└── license-overrides.toml          # NOVO: licenças sem metadados, preenchidas à mão

scripts/
├── build_exe.py                    # NOVO: ambiente do registro → cx_Freeze → edição → licenças →
│                                   # teste rápido → .zip + .sha256
├── update_deps.py                  # NOVO: quarentena, uv lock --upgrade, resumo do que mudou
├── audit_deps.py                   # NOVO: uv export + pip-audit + exceções
└── licenses.py                     # NOVO: lista e textos das licenças; regra da constituição

THIRD_PARTY_LICENSES.md             # NOVO: gerado por scripts/licenses.py

tests/
├── architecture/test_packaging_rules.py     # NOVO: freeze_support, tetos, requires-python,
│                                            # uv.lock com hashes, dev fora dos extras
├── unit/shared/test_edition.py              # NOVO
├── unit/extraction/ocr/test_registry_edition.py  # NOVO
├── unit/extraction/ocr/test_rapidocr_engine.py   # dica nova
├── unit/scripts/test_licenses.py            # NOVO: classificação das licenças (programa e --tools)
├── unit/scripts/test_audit_deps.py          # NOVO: exceções, vencimento, códigos
├── unit/scripts/test_update_deps.py         # NOVO: data da quarentena, resumo, fora da faixa
├── unit/test_data_locations.py              # NOVO: pastas de dados iguais com e sem edição
├── integration/test_ocr_command.py          # + linha de outros motores na edição
├── integration/test_root_cli.py             # + --version com a edição
├── packaging/test_path_script.py            # NOVO: funções do spdf-path.ps1
└── packaging/test_exe.py                    # NOVO: marcador packaging (gera e testa o pacote)

docs/INSTALACAO.md (NOVO), docs/adr/0015, 0016, 0017 (NOVOS), docs/ARQUITETURA.md, docs/CLI.md,
README.md, CONTRIBUTING.md, CHANGELOG.md, docs/ROADMAP.md, .specify/memory/constitution.md (2.3.0)
```

**Structure Decision**:
- **A edição é um dado, não um empacotador:** o `shared/edition.py` lê um arquivo que só o
  executável tem. O registro de motores (`extraction`) e a CLI (`cli`) consultam a edição. Nenhum
  contrato do import-linter muda, e a futura janela (013) usará a mesma função (R9).
- **Tudo o que é distribuição fica fora do `src/`:** `packaging/` (configuração e scripts que vão
  no pacote) e `scripts/` (ferramentas do mantenedor). O programa instalado não leva código de
  empacotamento.
- **Scripts de manutenção em Python, só com a biblioteca padrão, chamando o uv e o pip-audit:**
  rodam iguais na máquina do mantenedor e em uma CI futura.
- **Scripts do PATH em PowerShell com funções puras:** a regra de edição da lista é testável sem
  tocar no PATH real (R11).

## Complexity Tracking

| Ponto | Por que é preciso | Alternativa mais simples recusada porque |
|---|---|---|
| **Emenda da constituição 2.2.1 → 2.3.0** (MINOR). Na seção "Restrições de Arquitetura e Tecnologia", a linha "Dependências instaladas via `pip`, em ambiente virtual (`.venv`)" passa a: "Dependências com versões exatas e hashes no registro (`uv.lock`), instaladas no `.venv` a partir dele; atualização deliberada, validada pelos testes e pela verificação de vulnerabilidades; dependência nova só depois de conferidos nome, autor, origem e licença." Na seção "Licença", a regra passa a dizer o alcance: vale para o que é distribuído com o spdf (dependências do programa e dos extras e o que for copiado para dentro do pacote); ferramentas que não vão no pacote podem ter copyleft fraco, e copyleft forte continua proibido também nelas. É a primeira tarefa, via `/speckit-constitution` | O pip sozinho não gera um registro universal com hashes nem faz quarentena de versões; o uv faz, e é o mesmo para quem instala (R1, R3, R5). A regra nova de aceitar dependências (FR-013) é uma orientação nova: MINOR | Manter só o pip com pip-tools: um arquivo travado por plataforma e combinação de extras, sem quarentena, e quem instala ainda precisaria de outra ferramenta (pipx) |
| **cx_Freeze em vez do PyInstaller** | Licença sem copyleft (a constituição proíbe adotar GPL) | PyInstaller: mais documentado, mas GPL com exceção exigiria uma segunda emenda. Fica como reserva se o protótipo falhar (R8) |
