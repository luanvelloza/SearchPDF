# Contrato: manutenção (005)

Os comandos do mantenedor. Todos rodam da raiz do repositório e terminam com código 0 quando dá
certo. O roteiro completo vai para o `CONTRIBUTING.md`.

## Ambiente de desenvolvimento

| Ação | Comando |
|---|---|
| Criar ou atualizar o `.venv` a partir do registro | `uv sync --locked --all-extras` (inclui o grupo `dev`; usa o Python do `.python-version`, instalando-o se faltar) |
| Testes | `uv run pytest` · `uv run lint-imports` |
| Teste do executável | `uv run pytest -m packaging` (gera o pacote; leva minutos) |

O ambiente de desenvolvimento é criado **só** pelo uv; outros jeitos (pip direto) não são
suportados.

**Máquina nova:** `winget install --id=astral-sh.uv -e`, Git, `git clone`, `uv sync --locked
--all-extras`, `uv run pytest`. O Python 3.14 não precisa ser instalado antes.

`uv sync --locked` recusa:
- um registro desatualizado em relação ao `pyproject.toml`, com a mensagem do uv sugerindo
  `uv lock`;
- um arquivo com hash diferente.

## `scripts/update_deps.py`

```text
uv run python scripts/update_deps.py [--package NOME ...] [--security NOME=DATA]
```

1. Ajusta `[tool.uv] exclude-newer` para hoje − 7 dias, em UTC.
2. `--security NOME=DATA` acrescenta `exclude-newer-package` para uma correção de segurança
   dentro da quarentena.
3. `uv lock --upgrade` (ou `--upgrade-package` para cada `--package`).
4. Mostra o resumo, sem gravar nada além do `pyproject.toml` e do `uv.lock`:

   ```text
   Atualizadas: 3
     rich        15.0.1 → 15.1.0
     typer       0.29.2 → 0.29.4
     markdown-it-py 4.0.0 → 4.0.1   (indireta)
   Fora da faixa testada (precisa subir o teto e testar): onnxruntime 2.0.0
   Próximos passos: uv sync --locked --all-extras; uv run pytest; uv run python scripts/audit_deps.py
   ```

5. Código 0 com ou sem atualização; código 1 se o uv falhar.

## `scripts/audit_deps.py`

```text
uv run python scripts/audit_deps.py
```

1. `uv export --format requirements-txt --all-extras --all-groups --no-emit-project` para um
   arquivo temporário.
2. `pip-audit -r <arquivo> --require-hashes --disable-pip --format json`. O script classifica cada
   vulnerabilidade: `aceita` se uma exceção válida cobre o pacote e o id (ou um alias), senão
   `bloqueia`. Assim a saída mostra também as exceções aceitas (em vez de escondê-las com
   `--ignore-vuln`).
3. Saída:

   ```text
   ✔ Nenhuma vulnerabilidade conhecida (74 pacotes verificados).
   ```

   ou

   ```text
   ✖ 1 vulnerabilidade sem correção ou justificativa:
       pacote 1.2.3 — GHSA-xxxx — corrigida em 1.2.4
   ℹ 1 exceção aceita (packaging/audit-exceptions.toml), revisar até 2027-01-31.
   ```

4. Uma exceção vencida (`review_by` no passado) vira bloqueio.
5. Códigos: 0 (nada bloqueia), 1 (algo bloqueia), 2 (falha da ferramenta, ex.: sem internet).

## `scripts/licenses.py`

```text
uv run python scripts/licenses.py [--output THIRD_PARTY_LICENSES.md] [--texts PASTA] [--check] [--tools] [--bundle]
```

- Lê as distribuições do ambiente em que roda (desenvolvimento ou o do executável).
- **`--output`:** grava a lista (Markdown no repositório; texto simples, `LICENCAS.txt`, no
  pacote).
- **`--texts`:** copia os textos das licenças para a pasta.
- **`--check`:** só confere. Código 1 com alguma licença `proibida` ou `desconhecida`, listando
  quais.
- **Escopo:** só as distribuições necessárias ao `spdf` (dependências do programa e dos extras
  instalados), nunca as ferramentas (`dev`, `build`, `audit`). O cx_Freeze entra só com a licença
  do executável-base que vai dentro do pacote.
- **`--bundle`:** para o pacote do executável: acrescenta à lista e aos textos o Python, o
  executável-base (freeze-core) e o código de inicialização do cx_Freeze, que são copiados para
  dentro do pacote.
- **`--tools`:** confere só as ferramentas (os grupos e suas dependências que não são do
  programa), pela regra da constituição 2.3.0 para ferramentas: copyleft fraco (LGPL, MPL)
  aceito; GPL e AGPL → código 1.

## `scripts/build_exe.py`

```text
uv run python scripts/build_exe.py [--output dist]
```

1. Confere que a árvore está limpa e em uma tag `vX.Y.Z` igual a `spdf.__version__`. Fora disso,
   avisa: "pacote de teste, não distribuir"; o nome ganha `-dev`.
2. Cria o ambiente novo `build/exe-env` (`UV_PROJECT_ENVIRONMENT`) com
   `uv sync --locked --no-default-groups --no-editable --extra windows-ocr --group build`.
3. Roda o cx_Freeze com `packaging/windows/freeze.py`.
4. Grava `edition.json` com `{"name": "executável", "engines": ["windows"]}`.
5. Roda `licenses.py --check --bundle`, `--output LICENCAS.txt` e `--texts licencas` no ambiente
   do pacote.
6. Teste rápido do `spdf.exe` gerado:
   - `--version` deve dizer `(executável)`;
   - `ocr` deve listar o windows;
   - `find` com `-w 2` numa pasta de exemplo gerada;
   - nada pode sobrar no Temp.
7. Monta a pasta do pacote (`programa\`, scripts, `LEIA-ME.txt`, licenças), compacta e grava o
   `.sha256`.
8. Saída: o caminho do `.zip`, o tamanho e o SHA-256. Qualquer passo que falhe → código 1, sem
   `.zip`.

## Roteiro de uma versão (CONTRIBUTING)

1. `scripts/update_deps.py` → testes → commit `build(deps): ...` (se houver atualização).
2. `scripts/audit_deps.py`, `scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md` e
   `scripts/licenses.py --tools`; a suíte em cada versão do Python declarada como testada
   (`uv run --python 3.X pytest`).
3. Versão no `__init__.py`, CHANGELOG, merge na `main` (só quando o usuário pedir), tag.
4. `scripts/build_exe.py` na tag → distribuir o `.zip` e o `.sha256`.
5. Atualizar no `docs/INSTALACAO.md` a linha de instalação com a tag nova.
