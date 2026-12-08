# Data Model: Instalação e empacotamento (005)

**Spec:** [spec.md](spec.md) · **Pesquisa:** [research.md](research.md)

A 005 não muda os dados do usuário (configuração e cache). As entidades abaixo são da
distribuição. Só uma delas existe no código do programa: a **Edição**.

---

## Edição (`spdf.shared.edition`)

A forma de distribuição em uso e os motores que ela traz ([R9](research.md#r9-edição-do-executável-e-motores)).

| Campo | Tipo | Regras |
|---|---|---|
| `name` | `str` | Hoje só `"executável"`. Aparece em `spdf --version` entre parênteses |
| `engines` | `tuple[str, ...]` | Nomes dos motores incluídos (hoje `("windows",)`). Não vazio. Cada nome precisa existir como *entry point* `spdf.ocr_engines` no próprio `spdf` |

- **Origem:** o arquivo `spdf/shared/edition.json`, gravado só pelo `scripts/build_exe.py`:
  `{"name": "executável", "engines": ["windows"]}`.
- **Para os testes:** a variável `SPDF_EDITION_FILE` aponta outro arquivo, como `SPDF_CONFIG_DIR`
  e `SPDF_CACHE_DIR` fazem com a configuração e o cache. Assim os testes de integração simulam o
  executável rodando `python -m spdf`.
- **`current_edition() -> Edition | None`:** `None` quando o arquivo não existe (instalação pelo
  Python e desenvolvimento). Um arquivo inválido (JSON quebrado, campo faltando, lista vazia) é
  erro do pacote: levanta `RuntimeError` com uma mensagem clara, e o teste do executável pega
  isso antes de distribuir.
- **Cache:** lido uma vez por processo.
- **Constante `OTHER_ENGINES_HINT`:** "Outros motores de OCR (ex.: rapidocr) não vêm no
  executável: veja \"Motores de OCR\" no guia de instalação (INSTALACAO.md)." É a única frase,
  usada no `spdf ocr` e no "motor desconhecido".

**Efeitos ([contracts/cli-changes.md](contracts/cli-changes.md)):**
- `discover_engines()` devolve só os *entry points* em `engines`.
- `load_engine(nome fora de engines)` → `ValueError` "Motor de OCR desconhecido: X. Disponíveis:
  windows." + `OTHER_ENGINES_HINT`.
- `spdf ocr` → uma linha com `OTHER_ENGINES_HINT` depois da lista de motores.
- `spdf --version` → `spdf 0.9.0 (executável)`.

---

## Registro de versões (`uv.lock`)

Gerado e lido pelo uv ([R3](research.md#r3-registro-de-versões-uvlock)); nunca editado à mão.

| Campo (por pacote) | Regras |
|---|---|
| nome, versão exata | Todas as bibliotecas, diretas e indiretas, de todos os extras e grupos |
| origem | Índice público (PyPI) ou, para o próprio `spdf`, o projeto local |
| arquivos + hash SHA-256 | Todo arquivo (wheel/sdist) tem hash; instalação com hash diferente é recusada |
| marcadores | Plataforma e versão do Python em que o pacote vale (universal) |

- **Coerência:** `uv sync --locked` falha se o registro não corresponder ao `pyproject.toml`.
- **Teste de arquitetura:** o arquivo existe, todo pacote externo tem pelo menos um arquivo com
  hash, e todo nome de dependência direta do `pyproject.toml` aparece nele.

## Faixa testada (`pyproject.toml`)

| Campo | Regras |
|---|---|
| mínimo | A versão do registro no momento da entrega |
| teto | Exclusivo: a próxima versão principal (ou a próxima menor, na série 0.x) |

Todas as dependências diretas, do programa e dos extras, têm mínimo e teto (teste de
arquitetura). O `requires-python` é `>=3.14`, sem teto ([R2](research.md#r2-python-314-como-mínimo)).

## Quarentena (`[tool.uv]`)

| Campo | Regras |
|---|---|
| `exclude-newer` | Data absoluta ISO-8601 em UTC; o `update_deps.py` a ajusta para hoje − 7 dias |
| `exclude-newer-package` | Opcional, por pacote, só para correção de segurança; justificada no commit |

## Exceção de vulnerabilidade (`packaging/audit-exceptions.toml`)

| Campo | Regras |
|---|---|
| `id` | Identificador da vulnerabilidade (GHSA, PYSEC ou CVE) |
| `package` | Nome da biblioteca |
| `reason` | Justificativa (ex.: "código afetado não é usado pelo spdf") |
| `review_by` | Data de revisão; depois dela, a exceção deixa de valer e a verificação falha |

## Resultado da verificação de vulnerabilidades

Saída do `scripts/audit_deps.py`, sem arquivo gravado:

| Campo | Regras |
|---|---|
| biblioteca, versão | Do registro |
| vulnerabilidade | id |
| versão que corrige | Ou "sem correção" |
| situação | `aceita` (exceção válida) ou `bloqueia` |

Código 0 se nada bloqueia; senão 1.

## Item da lista de licenças

Gerado pelo `scripts/licenses.py` ([R7](research.md#r7-lista-de-licenças)).

| Campo | Regras |
|---|---|
| biblioteca, versão | Do ambiente de origem (desenvolvimento ou executável) |
| licença | Expressão SPDX; origem: `License-Expression`, classificadores ou `packaging/license-overrides.toml` |
| relação | `direta` (dependência declarada do `spdf`) ou `indireta` |
| situação | `permitida`, `permitida-indireta` (MPL-2.0 só indireta), `proibida` (GPL/AGPL; MPL direta) ou `desconhecida` |

Qualquer `proibida` ou `desconhecida` → código 1 (impede a versão).

## Pacote do executável

| Item | Regras |
|---|---|
| nome | `spdf-<versão>-windows-x64.zip` |
| conteúdo | `programa\`, `licencas\`, `instalar.cmd`, `remover.cmd`, `spdf-path.ps1`, `LEIA-ME.txt`, `LICENCAS.txt` ([R11](research.md#r11-pacote-e-scripts-de-instalação)) |
| impressão digital | `spdf-<versão>-windows-x64.zip.sha256`: uma linha `<sha256>  <nome do zip>` |
| edição | `programa\lib\spdf\shared\edition.json` (ou onde o cx_Freeze puser o pacote `spdf`) |
| origem | Só o `uv.lock`, num ambiente novo; o mesmo commit gera as mesmas versões |

## Lugar dos dados

Decisão na ADR 0016 ([R13](research.md#r13-lugar-dos-dados-e-o-pacote-msix)):

| Forma de instalação | Configuração | Cache do OCR | Programa |
|---|---|---|---|
| Pelo Python (uv/pipx) | `%APPDATA%\spdf\config.toml` | `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3` | `%USERPROFILE%\.local\bin\spdf.exe` + ambiente do uv |
| Executável | as mesmas | as mesmas | `%LOCALAPPDATA%\Programs\spdf\` |
| Desenvolvimento | as mesmas (testes: `SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`) | as mesmas | `.venv\Scripts\spdf.exe` |
| Store (014, previsto) | as mesmas, excluídas da virtualização | as mesmas, excluídas da virtualização | pasta do pacote; alias `spdf` |

**Transições:** nenhuma migração. Trocar de forma de instalação mantém os dois arquivos.
