# Contribuindo com o searchPDF (`spdf`)

Obrigado pelo interesse! Este guia resume como o projeto é desenvolvido. As regras de fundo estão na [constituição](.specify/memory/constitution.md); a arquitetura, em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

## Regra número um

A pasta de entrada é **somente leitura**. Nenhuma contribuição pode alterar, criar ou apagar nada dentro dela. Os testes de integração verificam isso por hash, e uma mudança que quebre esse teste não é aceita.

## Fluxo de trabalho

Cada funcionalidade passa pelo ciclo do [Spec Kit](https://github.com/github/spec-kit):

```
/speckit-specify → /speckit-clarify → /speckit-plan → /speckit-tasks → /speckit-implement
```

As próximas funcionalidades e o texto de entrada de cada uma estão no [ROADMAP](docs/ROADMAP.md). Decisões de arquitetura viram um ADR em [docs/adr/](docs/adr/README.md).

## Ambiente de desenvolvimento

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
```

Dependências novas precisam ter licença compatível com MIT (MIT, BSD, Apache-2.0). GPL e AGPL não são aceitas.

## Mensagens de commit

Usamos [Conventional Commits](https://www.conventionalcommits.org/), **inteiramente em inglês**:

```
type(scope): short imperative description

Optional body explaining what and why (not how).

Optional footer, e.g. BREAKING CHANGE: ... or Refs: #12
```

**Tipos:**

| Tipo | Quando |
|---|---|
| `feat` | Nova funcionalidade para o usuário |
| `fix` | Correção de bug |
| `docs` | Só documentação (inclui specs e ADRs) |
| `test` | Só testes |
| `refactor` | Mudança de código sem alterar comportamento |
| `perf` | Melhoria de desempenho |
| `build` | Empacotamento, dependências, `pyproject.toml` |
| `chore` | Manutenção que não se encaixa acima |

**Escopos:**
- os módulos do pipeline: `cli`, `search`, `discovery`, `extraction`, `matching`, `export`, `report`, `shared`;
- ou a área de documentação: `spec`, `adr`, `constitution`, `roadmap`.

**Exemplos:**

```
feat(matching): normalize accents and line breaks
fix(export): never overwrite an existing output file
docs(adr): record switch from PyMuPDF to pypdfium2
test(integration): assert input hashes are unchanged after --dry-run
feat(cli)!: rename --target short option

BREAKING CHANGE: the short option for --target is now -t only.
```

**Regras:**
- A descrição fica no imperativo ("add", não "added"), em minúsculas e sem ponto final, com até 72 caracteres.
- Um commit por mudança lógica.
- Mudanças que quebram compatibilidade levam `!` depois do escopo e/ou um rodapé `BREAKING CHANGE:`.

## Versionamento

O `spdf` segue [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`):

| Fase | Regra |
|---|---|
| Antes da `1.0.0` | Cada funcionalidade do roadmap incrementa o MINOR: `0.1.0` = 001 (MVP), `0.2.0` = 002 (OCR)... Correções incrementam o PATCH |
| A partir da `1.0.0` | **MAJOR**: mudança incompatível no que o usuário usa (subcomandos, opções, códigos de saída, layout da pasta de resultado, colunas do `relatorio.csv`). **MINOR**: funcionalidade nova compatível (ex.: colunas novas **no fim** do relatório). **PATCH**: correções |

- A versão é definida em **um único lugar**: `__version__` em `src/spdf/__init__.py`. O `pyproject.toml` a lê de lá.
- Cada versão publicada recebe uma tag git `vX.Y.Z` e uma entrada no [CHANGELOG.md](CHANGELOG.md).
- A constituição tem versionamento próprio, independente do programa.
