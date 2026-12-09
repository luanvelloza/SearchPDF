# Validação da 005 (instalação e empacotamento)

Resultados dos cenários do [quickstart](../quickstart.md). Data: 2026-12-08, máquina do
mantenedor (Windows 11, uv 0.13.13, Python 3.14.2).

## Q4. Instalação pelo Python (US1, SC-001) — T011

Instalado a partir do repositório local na branch (`git+file:///...@feat/005-install-packaging`,
commit `2cb821a`), em vez do GitHub, para não publicar a branch só para o teste. Pastas do uv
(`UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`) e do `spdf` (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`) isoladas,
para não mexer no PATH nem nos dados reais.

| Passo | Resultado |
|---|---|
| 1. `uv tool install --python 3.14 "spdf[windows-ocr] @ git+...@feat/005-install-packaging"` | ✅ 1 comando, ~6 s; "Installed 1 executable: spdf". Versões dentro das faixas (ex.: typer 0.29.3, dentro de `>=0.29.2,<0.30`). Com a pasta fora do PATH, o uv avisou e sugeriu `uv tool update-shell` (FR-003) |
| 2. `spdf --version` em `C:\` | ✅ `spdf 0.8.0` (a versão vai para 0.9.0 na T045), sem "(executável)" |
| 3. `spdf ocr` | ✅ windows pronto (padrão); rapidocr com a dica nova ("Veja \"Motores de OCR\" no guia de instalação (INSTALACAO.md)."); sem a linha de outros motores |
| 4. `config set` e `ocr fill` numa pasta de exemplo (`make_sample.py --scanned 5`) | ✅ 10 páginas guardadas no cache; código 3 por causa dos 2 PDFs inválidos da amostra (esperado) |
| 5. Reinstalar com `--force` | ✅ o cache continua com as mesmas 10 páginas; a configuração continua |
| 6. `uv tool uninstall spdf` | ✅ o executável some da pasta do uv; a pasta do cache continua |
| 7. `--python 3.12` | ✅ recusa antes de instalar: "the current Python version (3.12.16) does not satisfy Python>=3.14"; nada instalado |

**Falta conferir (no GitHub):** o mesmo comando com a URL do GitHub e o login do Git (repositório
privado), num terminal novo com o PATH real. Fica para a validação da tag (T047).

## Q1. Registro de versões (US2, SC-004) — T022

Num clone novo da branch (commit `b5c9b8d`), no scratchpad.

| Passo | Resultado |
|---|---|
| 1. `uv sync --locked --all-extras` | ✅ `.venv` criado; as 68 bibliotecas instaladas têm exatamente as versões do `uv.lock` (mais o próprio `spdf`) |
| 2. Hash alterado no `uv.lock` | ✅ Com os hashes do wheel e do sdist do `rich` alterados, o uv recusa ("Hash mismatch ... Computed"), código 1, com ou sem cache; nenhuma biblioteca fica instalada. Observação: alterar só o hash do sdist não é detectado, porque o uv instala o wheel (o sdist nem é baixado) |
| 3. `git checkout uv.lock` | ✅ |

## Q2. Atualização deliberada (US2, FR-010) — T022

| Passo | Resultado |
|---|---|
| 1. `uv run python scripts/update_deps.py` (no clone) | ✅ `exclude-newer` foi para hoje − 7 dias em UTC (2026-12-02: já era dia 9 em UTC); o resumo listou `rapidfuzz 3.14.6 → 3.14.7` e `reportlab 5.1.2 → 5.1.3`. Corrigido em seguida: o `reportlab`, do grupo `dev`, aparecia como "(indireta)"; os grupos passaram a contar como diretos |
| 2. `git diff pyproject.toml uv.lock` | ✅ só a linha `exclude-newer` e as versões listadas mudaram |
| 3. Descartado | ✅ o clone foi apagado; a atualização real fica para o roteiro de versão (T047) |

## Q3. Vulnerabilidades e licenças (US2, FR-011, FR-012) — T022

| Passo | Resultado |
|---|---|
| 1. `uv run python scripts/audit_deps.py` | ✅ código 0: "Nenhuma vulnerabilidade conhecida (68 pacotes verificados)." |
| 2. Exceção com `review_by` no passado | ➖ Sem vulnerabilidade real no relatório para testar com um id verdadeiro; o caso é coberto pelos testes de unidade (`test_audit_deps.py`: exceção vencida vira bloqueio, código 1) |
| 3. `uv run python scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md` | ✅ código 0: 42 bibliotecas, todas compatíveis. O certifi (MPL-2.0) e o tqdm (MPL-2.0 AND MIT) são indiretos, do RapidOCR; pypdfium2 e protobuf vêm do `license-overrides.toml` |
| `licenses.py --tools` | ✅ código 0: 26 ferramentas, todas aceitas |
