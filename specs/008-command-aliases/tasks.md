---

description: "Task list for feature 008 — command aliases"
---

# Tasks: Apelidos de subcomandos (`spdf e`)

**Input**: Design documents from `specs/008-command-aliases/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli-aliases.md](contracts/cli-aliases.md)

**Tests**: incluídos (constituição, Princípio VI). Devem falhar antes da implementação.

## Format: `[ID] [P?] [Story] Description`

Sem fases de Setup e Foundational: o projeto e a CLI já existem (feature 001).

---

## Phase 1: User Story 1 — Digitar menos no uso diário (Priority: P1) 🎯 MVP

**Goal**: `spdf e` equivale a `spdf extract`; `f` e `i` reservados; sem prefixo.

**Independent Test**: os cenários 1 a 6 da [spec](spec.md#user-story-1---digitar-menos-no-uso-diário-priority-p1) em `tests/integration/test_aliases.py`.

### Tests for User Story 1 ⚠️

- [ ] T001 [US1] Criar `tests/integration/test_aliases.py`, usando as fixtures `clean_tree` e `run_spdf`:
  - `spdf e` e `spdf extract`, com as mesmas opções, geram os mesmos arquivos, as mesmas páginas e o mesmo código;
  - `spdf e` sem `--target` dá a mesma mensagem e o código 2;
  - `spdf --help` contém "Atalho: spdf e";
  - `spdf e --help` mostra `spdf extract`;
  - `spdf f`, `spdf i`, `spdf ex` e `spdf E` saem com código 2;
  - todo apelido de `data-model.md: ALIASES` aponta para o subcomando planejado, e nenhum subcomando registrado tem como nome uma letra do mapa.

### Implementation for User Story 1

- [ ] T002 [US1] Criar `src/spdf/cli/aliases.py`, conforme o [research R1 e R2](research.md#r1-como-implementar-apelidos-no-typer):
  - a constante `ALIASES` (`data-model.md: ALIASES`);
  - a classe `AliasGroup(TyperGroup)`, que sobrescreve `get_command`, para traduzir o apelido, e `resolve_command`, para devolver o nome completo.
- [ ] T003 [US1] Em `src/spdf/cli/app.py`, usar `typer.Typer(cls=AliasGroup, ...)` e acrescentar "Atalho: spdf e." ao help do `extract` ([research R3](research.md#r3-como-mostrar-o-apelido-na-ajuda-geral)). Depende de T002.

**Checkpoint**: `pytest` e `lint-imports` verdes.

---

## Phase 2: Polish & Cross-Cutting Concerns

- [ ] T004 [P] Registrar a decisão em `docs/adr/0010-apelidos-de-subcomandos.md` e incluí-la no índice `docs/adr/README.md`.
- [ ] T005 [P] Atualizar a documentação:
  - `docs/CLI.md`: tabela de subcomandos com apelidos e exemplos com `spdf e`;
  - `README.md`: uso com o atalho;
  - `docs/ROADMAP.md`: linha da 008;
  - [contracts/cli-extract.md da 001](../001-extract-pages/contracts/cli-extract.md): link para o contrato de apelidos.
- [ ] T006 Versão `0.2.0`: `__version__` em `src/spdf/__init__.py`, o selo de versão no `README.md` e a seção `[0.2.0]` no `CHANGELOG.md`.
- [ ] T007 Rodar `pytest` e `lint-imports` e executar os cenários A1 a A5 do [quickstart](quickstart.md). Registrar os resultados em `specs/008-command-aliases/checklists/validation.md`.

---

## Dependencies & Execution Order

```
T001 (testes, falham) → T002 → T003 → checkpoint → T004 ∥ T005 → T006 → T007
```

## Implementation Strategy

Uma única história: implementar, validar e liberar como `0.2.0`. A tag `v0.2.0` é criada só a pedido do usuário.
