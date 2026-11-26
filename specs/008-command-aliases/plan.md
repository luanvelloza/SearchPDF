# Implementation Plan: Apelidos de subcomandos (`spdf e`)

**Branch**: `008-command-aliases` *(sem branch git)* | **Date**: 2026-11-25 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/008-command-aliases/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Aceitar `spdf e` como apelido de `spdf extract`, com comportamento idêntico, e reservar `f` (`find`) e `i` (`index`). Abordagem: uma subclasse de `TyperGroup` traduz o apelido para o nome completo e devolve o nome completo para a ajuda e as mensagens de uso ([research R1](research.md#r1-como-implementar-apelidos-no-typer)). A mudança fica **inteiramente na camada `cli`**; nenhum filtro do pipeline é alterado. Versão `0.2.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: Typer 0.29 / Click 8.5 (já em uso). Nenhuma dependência nova

**Storage**: N/A

**Testing**: pytest (integração via subprocesso, como na 001)

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**: N/A (a resolução do apelido é instantânea)

**Constraints**: Sem correspondência por prefixo. O `cli` continua importando só `search` e `shared`

**Scale/Scope**: 1 apelido ativo, 2 reservados

Não há itens `NEEDS CLARIFICATION`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.0**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| I. Entrada somente leitura | Nenhuma mudança no caminho de gravação; o apelido chama exatamente o mesmo `extract` | ✅ | ✅ |
| II. Local | Sem mudança | ✅ | ✅ |
| III. Nada em silêncio | Apelido inválido gera erro de uso visível, código 2 | ✅ | ✅ |
| IV. Núcleo enxuto | Nenhuma dependência nova | ✅ | ✅ |
| V. Windows | Sem mudança | ✅ | ✅ |
| VI. Verificado por teste | Testes de equivalência `e` × `extract`; o `lint-imports` continua verde (só o `cli` muda) | ✅ | ✅ |
| VII. Simplicidade | Um dicionário e uma subclasse; prefixo automático rejeitado | ✅ | ✅ |
| CLI em inglês, subcomandos | Apelidos de uma letra derivados dos nomes em inglês | ✅ | ✅ |
| Commits e versionamento | `0.2.0`, CHANGELOG, Conventional Commits | ✅ | ✅ |
| ADRs | Decisão registrada no [ADR 0010](../../docs/adr/0010-apelidos-de-subcomandos.md) | ✅ | ✅ |

**Resultado:** sem violações.

## Project Structure

### Documentation (this feature)

```text
specs/008-command-aliases/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── cli-aliases.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py              # __version__ = "0.2.0"
└── cli/
    ├── aliases.py           # NOVO: ALIASES + AliasGroup
    └── app.py               # app = typer.Typer(cls=AliasGroup); help do extract cita o atalho

tests/
└── integration/
    └── test_aliases.py      # NOVO: equivalência, ajuda, reservas, sem prefixo

docs/CLI.md, README.md, CHANGELOG.md, docs/ROADMAP.md, docs/adr/0010-*.md
```

**Structure Decision**: tudo na camada `cli`, já existente. O pipeline (`search` e os filtros) não muda.

## Complexity Tracking

Não se aplica.
