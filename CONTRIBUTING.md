# Contribuindo com o SearchPDF

Obrigado pelo interesse! Este guia resume como o SearchPDF (a janela e o comando `spdf`) é desenvolvido. As regras de fundo estão na [constituição](.specify/memory/constitution.md); a arquitetura, em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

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
uv sync --locked --all-extras     # cria ou atualiza o .venv (motores de OCR, janela e ferramentas)
uv run spdf gui                   # abre a janela a partir do código
uv run pytest                     # unidade, integração e arquitetura
uv run lint-imports               # regras de dependência entre os módulos
uv run pytest -m ui               # a tela da janela, no Microsoft Edge instalado
uv run pytest -m packaging        # gera e testa o executável e o pacote de teste da Store (leva minutos)
```

O ambiente de desenvolvimento é sempre criado pelo uv; outros jeitos (pip direto) não são
suportados. O `--locked` recusa um registro desatualizado em relação ao `pyproject.toml` e um
arquivo com hash diferente.

### Começar numa máquina nova

1. Instale o uv (`winget install --id=astral-sh.uv -e`) e o Git (`winget install --id=Git.Git -e`).
2. `git clone https://github.com/luanvelloza/SearchPDF.git` e entre na pasta.
3. `uv sync --locked --all-extras`: o uv instala o Python 3.14 se faltar e cria o `.venv` com as
   versões do registro.
4. `uv run pytest`.

As licenças das dependências são conferidas por `scripts/licenses.py` (seção
[Dependências](#dependências)).

Os testes nunca usam os dados reais: as fixtures `isolated_config`, `isolated_ocr_cache` e `isolated_window` apontam `SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR` e `SPDF_GUI_DIR` para pastas temporárias. Para rodar o `spdf` à mão sem tocar nos seus dados, defina as três variáveis antes. Por padrão, quem ainda não escolheu não guarda o texto lido pelo OCR; os testes sobre o texto guardado usam a fixture `keeps_text`.

## Gerar os pacotes

### Executável

```powershell
uv run python scripts/build_exe.py      # dist\spdf-<versão>-windows-x64.zip e o .sha256
```

### Pacote de teste da Microsoft Store

O pacote de teste se chama `SearchPDF.Teste` e não tem assinatura: só se instala com o **modo de
desenvolvedor** do Windows ligado (Configurações → Sistema → Para desenvolvedores). Ele usa o
programa do `build_exe.py` (o mesmo do `.zip`).

```powershell
uv run python scripts/build_msix.py                                  # build\msix\pacote e o .msix de teste
Add-AppxPackage -Register build\msix\pacote\AppxManifest.xml        # instala a partir da pasta
spdf --version                                                       # num terminal novo: "(Microsoft Store)"
uv run python scripts/check_installed_app.py --name SearchPDF.Teste --times 10   # abre e fecha a janela
Get-AppxPackage SearchPDF.Teste | Remove-AppxPackage                 # remove, com os dados dele
```

Na primeira vez, o `build_msix.py` baixa as ferramentas de empacotamento da Microsoft (NuGet
`Microsoft.Windows.SDK.BuildTools`), confere a impressão digital antes de usar e guarda em
`build\tools`. O `pytest -m packaging` instala, confere e remove o pacote de teste sozinho; ele pula
esses testes sem o modo de desenvolvedor ou com o `SearchPDF.Teste` já instalado.

O pacote de envio à Store (`--store`) usa a identidade da conta do mantenedor
(`packaging/msix/identity.toml`) e só é gerado a partir de uma tag `vX.Y.Z`.

## Dependências

As versões vêm sempre do registro (`uv.lock`), com o hash de cada arquivo. O `pyproject.toml`
declara as faixas testadas: um mínimo (a versão do registro na entrega) e um teto (a próxima
versão que pode quebrar). Nada muda de versão sem uma atualização deliberada
([constituição](.specify/memory/constitution.md), "Restrições de Arquitetura e Tecnologia";
[ADR 0017](docs/adr/0017-dependencias-travadas.md)).

### Atualizar (com quarentena)

```powershell
uv run python scripts/update_deps.py              # tudo
uv run python scripts/update_deps.py --package rich   # só um pacote (pode repetir)
```

O script põe em `[tool.uv] exclude-newer` a data de hoje − 7 dias (quarentena: uma versão
maliciosa costuma ser descoberta e retirada em horas ou dias), roda `uv lock --upgrade` e mostra o
que mudou e as dependências diretas com versão nova **fora da faixa testada**. Depois:

1. `uv sync --locked --all-extras`;
2. `uv run pytest`, `uv run lint-imports` e `uv run python scripts/audit_deps.py`;
3. se uma série nova passou nos testes, subir o teto no `pyproject.toml` e travar de novo;
4. commit `build(deps): ...` com o `pyproject.toml` e o `uv.lock`.

Quando revisar: antes de cada versão do `spdf` e imediatamente diante de um alerta de segurança.

### Correção de segurança dentro da quarentena

```powershell
uv run python scripts/update_deps.py --package NOME --security NOME=AAAA-MM-DD
```

O `--security` grava `exclude-newer-package` só para esse pacote, aceitando versões publicadas até
a data informada. Explique o motivo no commit (o id da vulnerabilidade).

### Vulnerabilidades

```powershell
uv run python scripts/audit_deps.py
```

Confere o registro inteiro (todos os extras e grupos) na base pública de vulnerabilidades do
Python, com o pip-audit. Só nomes e versões de pacotes saem da máquina. Códigos: 0 (nada
bloqueia), 1 (vulnerabilidade sem correção ou justificativa), 2 (a ferramenta falhou, ex.: sem
internet).

Se uma vulnerabilidade não tem correção e não afeta o `spdf`, registre uma exceção em
[`packaging/audit-exceptions.toml`](packaging/audit-exceptions.toml), com justificativa e data de
revisão (`review_by`). Depois da data, a exceção deixa de valer.

**Fontes de alerta:**
- os alertas do Dependabot no GitHub (Settings → Code security → **Dependabot alerts**, sem PRs
  automáticos de atualização);
- `audit_deps.py` no início de cada funcionalidade e antes de cada versão.

### Licenças

```powershell
uv run python scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md
uv run python scripts/licenses.py --tools
```

- O primeiro gera a lista do que é distribuído com o `spdf` (o programa e os extras) e falha com
  uma licença proibida ou desconhecida: GPL, AGPL, LGPL ou MPL-2.0 numa dependência direta.
  MPL-2.0 só é aceita em dependência indireta e não modificada.
- O segundo confere as ferramentas (grupos `dev`, `build` e `audit`), que não vão no pacote:
  copyleft fraco (LGPL, MPL) é aceito nelas; GPL e AGPL não.
- Uma biblioteca sem licença nos metadados é preenchida à mão em
  [`packaging/license-overrides.toml`](packaging/license-overrides.toml), com a origem.

### Aceitar uma dependência nova

Antes de acrescentar uma biblioteca (do programa, de um extra ou de um grupo), confira e registre
no plano da funcionalidade (`specs/NNN-.../plan.md` ou `research.md`):

1. **Nome exato** no PyPI. Cuidado com nomes parecidos e com nomes sugeridos por IA, que podem
   não existir ou ser imitações maliciosas;
2. **Autor e origem:** quem mantém, repositório oficial, se o projeto é ativo;
3. **Licença** compatível (seção anterior);
4. **Necessidade:** por que a biblioteca padrão ou uma dependência atual não resolve.

Depois, acrescente com faixa testada (mínimo e teto) e rode `uv lock`, os testes, a auditoria e
as licenças.

### Testes em cada versão do Python

A versão testada é a do `.python-version` (3.14). Se o `requires-python` cobrir mais de uma
versão, rode a suíte em cada uma declarada como testada:

```powershell
uv run --python 3.X pytest
```

De vez em quando, rode os testes com os avisos de descontinuação tratados como erro, para ver cedo
o que vai quebrar numa versão nova de uma dependência ou do Python:

```powershell
uv run pytest -W error::DeprecationWarning
```

### Trocar a versão do Python

É uma tarefa explícita, numa branch própria:

1. `uv python install 3.X` (fica ao lado da atual);
2. trocar o `.python-version` e rodar `uv run python scripts/update_deps.py`;
3. rodar a suíte nas duas versões (`uv run --python 3.14 pytest` e `uv run --python 3.X pytest`);
4. decidir entre **trocar** o mínimo (`requires-python = ">=3.X"`) ou **ampliar** a faixa (e então
   testar sempre nas versões declaradas);
5. registrar no guia de instalação ("Versão testada"), aqui e no CHANGELOG.

Com o `--locked`, um ambiente novo numa versão do Python sem suporte das bibliotecas compiladas
falha com erro claro; nada troca de versão em silêncio.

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

As regras ficam no `search` (e não no `cli`) para que a janela (`spdf.gui`) use as mesmas funções.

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
- a janela e as áreas transversais: `gui`, `config`, `ocr`, `privacy`, `msix`;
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

O SearchPDF segue [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`):

| Fase | Regra |
|---|---|
| Até a `0.11.0` | Cada funcionalidade do roadmap incrementou o MINOR: `0.1.0` = 001 (MVP), `0.2.0` = 002 (OCR)... Correções, o PATCH |
| A partir da `1.0.0` | **MAJOR**: mudança incompatível no que o usuário usa (subcomandos, opções, códigos de saída, layout da pasta de resultado, colunas do `relatorio.csv`). **MINOR**: funcionalidade nova compatível (ex.: colunas novas **no fim** do relatório). **PATCH**: correções |

- A versão é definida em **um único lugar**: `__version__` em `src/spdf/__init__.py`. O `pyproject.toml` a lê de lá.
- Cada versão publicada recebe uma tag git `vX.Y.Z` e uma entrada no [CHANGELOG.md](CHANGELOG.md). A mesma versão vale para a Store (`X.Y.Z.0` no pacote), o executável e a instalação pelo Python.
- A constituição tem versionamento próprio, independente do programa.

## Roteiro de uma versão

1. `uv run python scripts/update_deps.py` → testes → commit `build(deps): ...` (se houver
   atualização). Antes de qualquer versão do `spdf`.
2. Conferências:
   - `uv run python scripts/audit_deps.py`;
   - `uv run python scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md` e
     `uv run python scripts/licenses.py --tools`;
   - a suíte em cada versão do Python declarada como testada (`uv run --python 3.X pytest`),
     `uv run pytest -m ui` e `uv run pytest -m packaging` (com o modo de desenvolvedor ligado);
   - se a versão muda o que é guardado ou enviado, revisar a política de privacidade e a tabela
     de conferência dela (`specs/014-microsoft-store/checklists/politica.md`).
3. Versão no `src/spdf/__init__.py`, entrada no CHANGELOG, merge na `main` (só com o pedido do
   mantenedor) e a tag `vX.Y.Z`.
4. Na tag: `uv run python scripts/build_exe.py` e publicar o `.zip` com o `.sha256` na página de
   versões do GitHub; `uv run python scripts/build_msix.py --store` e enviar o pacote à Store. O
   passo a passo no Partner Center e no GitHub está em [docs/PUBLICACAO.md](docs/PUBLICACAO.md).
5. Atualizar a versão nas linhas de instalação do [README](README.md) e do
   [guia de instalação](docs/INSTALACAO.md).
