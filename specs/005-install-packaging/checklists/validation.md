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

**No GitHub (2026-12-09):** ✅ depois de enviar a `main` e a tag, o comando do guia
(`uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"`)
instalou e funcionou na máquina do mantenedor, com o repositório privado e o PATH real.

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

## Q5. Gerar o executável (US3, FR-019) — T039

Na máquina do mantenedor, árvore com mudanças (pacote `spdf-0.8.0-dev-windows-x64.zip`: fora da
tag, o nome ganha `-dev`; a versão vai para 0.9.0 na T045).

| Passo | Resultado |
|---|---|
| 1. `uv run python scripts/build_exe.py` | ✅ código 0 em ~11 s; `.zip` (22,9 MB) e `.sha256` em `dist\`; teste rápido: `(executável)`, `ocr` ok, `find -w 2` ok, Temp vazio. Pasta `programa\` com 57 MB e 986 arquivos. `LICENCAS.txt`: 25 itens (Python, cx_Freeze, freeze-core e 22 bibliotecas), sem rapidocr |
| 2. `uv run pytest -m packaging` | ✅ 6 testes: conteúdo, `.sha256`, CRLF dos scripts, `--version` em 2 s na segunda vez, `ocr` com a linha de outros motores uma vez, `find -w 2` com a entrada intacta, CTRL_BREAK no `ocr fill -w 2` sem `spdf.exe` sobrando, Temp vazio, pasta do programa igual; instalar, reinstalar, `spdf` em uso (código 1, nada muda), remover, "Nada a remover." e pasta apagada à mão, com `LOCALAPPDATA` numa pasta com acento e espaço e o Registro trocado por uma variável |
| 3. Gerar de novo e comparar `LICENCAS.txt` | ✅ idênticos. O hash do `.zip` muda entre gerações (datas dos arquivos), o que o Q5 não exige |

## Q7. Motores no executável (US3, FR-021, FR-021a) — T039

Com o `spdf.exe` gerado no Q5, configuração e cache isolados.

| Passo | Resultado |
|---|---|
| 1. `spdf ocr` | ✅ windows pronto (padrão); uma linha "ℹ Outros motores de OCR (ex.: rapidocr) não vêm no executável: ..."; sem linha do rapidocr |
| 2. `find ... --ocr --ocr-engine rapidocr` | ✅ código 2: "✖ Motor de OCR desconhecido: rapidocr. Disponíveis: windows." + a dica |
| 3. `find ... --ocr` | ✅ a linha de outros motores não aparece |

## Q8. Mesmos resultados que a instalação pelo Python (US3, SC-003) — T039

Na máquina do mantenedor (não num Windows limpo): o executável do Q5 contra o ambiente de
desenvolvimento, na pasta de `make_sample.py --scanned 6`, cada um com o seu cache.

| Passo | Resultado |
|---|---|
| `find --ocr --csv -w 4`, `extract --ocr -w 4`, `extract --from-csv`, `ocr fill -w 4` | ✅ mesmos códigos (3, 3, 0, 3: os PDFs inválidos da amostra); `lista.csv` idêntica (13 linhas); mesmos arquivos gerados (10, com as mesmas páginas) nas duas extrações; relatórios iguais, salvo a pasta de saída |
| Entrada | ✅ hash da pasta igual antes e depois |

## Q11. Ambiente difícil — parcial (T039)

| Passo | Resultado |
|---|---|
| 1. Perfil com acento e espaço | ➖ Parcial: o teste de pacote instala em `...\Local Ação\Programs\spdf` e roda o `spdf.exe` de lá. Falta o Q6 e o Q8 num usuário `João Silva` |
| 2. Caminho com mais de 260 caracteres | ✅ o executável achou o nome num arquivo com caminho de 363 caracteres, como o ambiente de desenvolvimento |
| 3. Sem internet | ⏳ manual |
| 4. `%USERPROFILE%\bin` no PATH | ✅ nas funções puras (`test_path_script.py`) e no teste de pacote; ⏳ falta conferir no Registro real (Q10) |

## Teste num computador de terceiro — T039 (2026-12-09)

O pacote `spdf-0.9.0-dev-windows-x64.zip` (mesmo conteúdo do pacote da tag; só o nome muda) foi enviado a um amigo do mantenedor, que o instalou e usou no computador dele, seguindo o `LEIA-ME.txt`. Resultado relatado pelo mantenedor: ✅ tudo certo.

## Pendências anteriores ao teste de terceiro (referência)

- **Q6:** instalar o executável num Windows limpo, cronometrado (SC-002), seguindo o `LEIA-ME.txt`.
- **Q9:** Ctrl+C de verdade no `ocr fill -w 4 --no-cache` do executável (resumo "Interrompido",
  código 3). O CTRL_BREAK já é coberto pelo teste de pacote.
- **Q10:** `instalar.cmd` e `remover.cmd` com clique duplo, no PATH real do usuário: atualizar,
  `spdf` em uso, remover, remover de novo; comparar o PATH com uma cópia de antes.
- **Q11:** passos 1 (usuário `João Silva`), 3 (sem internet) e 4 (no Registro real).

## Q12. Partida e dados compartilhados (SC-006, US4) — T043

Com o executável do Q5 e o ambiente de desenvolvimento (instalação pelo Python) ao mesmo tempo,
cada um chamado pelo caminho completo, num perfil simulado (`APPDATA` e `LOCALAPPDATA` numa pasta
de teste, sem `SPDF_CONFIG_DIR` nem `SPDF_CACHE_DIR`).

| Passo | Resultado |
|---|---|
| 1. `spdf.exe --version` duas vezes | ✅ 0,20 s e 0,20 s (SC-006: ≤ 2 s) |
| 2. Preferência gravada por um, lida pelo outro | ✅ `config set ocr.dpi 200` pelo Python → o executável mostra `200 alterado`; `config set ocr.rotate cw` pelo executável → o Python mostra `cw alterado`. `ocr fill` pelo executável (6 páginas) → os dois mostram o mesmo uso do cache (12,0 KB, 6 páginas). Só dois arquivos no perfil: `Roaming\spdf\config.toml` e `Local\spdf\ocr-cache.sqlite3` |
| 3. ADR 0016 | ✅ tabela por forma de instalação; para a Store, `ExcludedDirectories` + `unvirtualizedResources`, a reserva e o caso de recusa |

## Revisão dos Princípios I e II — T046

| Ponto | Resultado |
|---|---|
| O programa não grava na pasta de entrada | ✅ hash da entrada igual antes e depois no teste de pacote (`find -w 2`) e no Q8 (`find`, `extract`, `ocr fill`) |
| O programa não grava na pasta do programa nem no Temp | ✅ lista de arquivos de `programa\` igual antes e depois dos comandos; Temp privado vazio (teste de pacote e teste rápido do `build_exe.py`) |
| Os scripts de manutenção | ✅ gravam só no projeto (`pyproject.toml`, `uv.lock`, `THIRD_PARTY_LICENSES.md`), em `build\` e na pasta de saída do pacote; o `audit_deps.py` usa uma pasta temporária própria, apagada no fim |
| Os scripts do PATH | ✅ só `HKCU\Environment\Path` e `%LOCALAPPDATA%\Programs\spdf` (com as irmãs `spdf.new` e `spdf.old` da troca). Corrigido na revisão: sem `LOCALAPPDATA` (ou com um caminho relativo), o script recusa, em vez de copiar e apagar a partir da pasta atual (teste novo em `test_path_script.py`). Observação: o aviso `WM_SETTINGCHANGE` usa `Add-Type`, que o próprio PowerShell compila com arquivos temporários no Temp e apaga |
| A verificação de vulnerabilidades | ✅ o pip-audit recebe a lista exportada do `uv.lock` (nomes, versões e hashes) e consulta a base pública só com nomes e versões; nenhum dado do usuário sai da máquina |

## Validação final — T047

Commit da 0.9.0, máquina do mantenedor.

| Verificação | Resultado |
|---|---|
| `uv run pytest` | ✅ 710 passaram (12 fora: benchmark e packaging) |
| `uv run lint-imports` | ✅ 2 contratos mantidos |
| `python -W error -m compileall -q src tests scripts` | ✅ |
| `uv run pytest -m packaging` | ✅ 6 passaram (pacote `spdf-0.9.0-dev`, gerado do `uv.lock`) |
| `scripts/audit_deps.py` | ✅ nenhuma vulnerabilidade conhecida (75 pacotes) |
| `scripts/licenses.py --check` | ✅ 42 bibliotecas compatíveis; `--tools`: 33 ferramentas aceitas |

**Resumo do Q1 ao Q12:**

| Cenário | Resultado |
|---|---|
| Q1 Registro de versões | ✅ |
| Q2 Atualização deliberada | ✅ |
| Q3 Vulnerabilidades e licenças | ✅ (exceção vencida: coberta por teste de unidade) |
| Q4 Instalação pelo Python | ✅ a partir do repositório local e pelo GitHub, na tag `v0.9.0` |
| Q5 Gerar o executável | ✅ |
| Q6 Executável num Windows limpo | ✅ no computador de um terceiro (2026-12-09) |
| Q7 Motores no executável | ✅ |
| Q8 Mesmos resultados | ✅ na máquina do mantenedor; ⏳ repetir no Windows limpo |
| Q9 Ctrl+C no executável | ✅ CTRL_BREAK no teste de pacote; ⏳ Ctrl+C de verdade, manual |
| Q10 Atualizar e remover | ✅ com o Registro simulado no teste de pacote; ⏳ com clique duplo e o PATH real |
| Q11 Ambiente difícil | ✅ caminho longo; ➖ acento parcial; ⏳ sem internet e `%USERPROFILE%` no Registro real |
| Q12 Partida e dados compartilhados | ✅ |
