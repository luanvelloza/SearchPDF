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

O ambiente é criado pelo [uv](https://docs.astral.sh/uv/) a partir do registro de versões
(`uv.lock`), com o Python do `.python-version` (3.14):

```powershell
uv sync --locked --all-extras     # cria ou atualiza o .venv (motores de OCR e todas as ferramentas)
uv run pytest                     # unidade, integração e arquitetura
uv run lint-imports               # regras de dependência entre os módulos
uv run pytest -m packaging        # gera e testa o executável (leva minutos)
```

O ambiente de desenvolvimento é sempre criado pelo uv; outros jeitos (pip direto) não são
suportados. O `--locked` recusa um registro desatualizado em relação ao `pyproject.toml` e um
arquivo com hash diferente.

Dependências novas precisam ter licença compatível com MIT (MIT, BSD, Apache-2.0). GPL e AGPL não são aceitas.

Os testes nunca usam a configuração nem o cache reais: as fixtures `isolated_config` e `isolated_ocr_cache` apontam `SPDF_CONFIG_DIR` e `SPDF_CACHE_DIR` para pastas temporárias.

## Como acrescentar uma chave de configuração

As preferências do `spdf config` são declaradas em [`src/spdf/config/keys.py`](src/spdf/config/keys.py) ([spec 009](specs/009-config/spec.md)). Listagem, `get`, `set`, `reset`, validação, avisos de arquivo inválido e a ordem de prioridade (linha de comando → `config.toml` → padrão) já funcionam para qualquer chave declarada.

1. **Declare a chave** em `KEYS`, com nome `seção.nome` em inglês, tipo (`ValueKind`), padrão, descrição de uma linha e, se houver, a opção de linha de comando que a substitui numa execução. Exemplo real, da etapa 003:

   ```python
   ConfigKey("fuzzy.threshold", ValueKind.INT_RANGE, 85,
             "Similaridade mínima da busca aproximada (0 a 100)", "--fuzzy-threshold",
             minimum=0, maximum=100),
   ```

2. **Se houver opção de linha de comando**, leve o valor em vigor até o pipeline como o OCR faz: acrescente o campo ao `ExtractRequest`/`ExtractSettings` e resolva-o em `effective_extract_settings` ([`search/config_admin.py`](src/spdf/search/config_admin.py)) com `resolve(find_key(...), valor_digitado, config_file)`. O CLI só repassa o que foi digitado e preenche o `ExtractOptions`.
3. **Testes esperados:** o valor padrão passa na própria validação (`tests/unit/config/test_keys.py`), valores fora da faixa são recusados, e a prioridade vale para a nova opção. O teste [`test_extensibility.py`](tests/unit/config/test_extensibility.py) mostra o mínimo com uma chave fictícia.

As regras ficam no `search` (e não no `cli`) para que outra interface, como uma futura janela, use as mesmas funções.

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
