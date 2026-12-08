# Quickstart: validação da 005 (instalação e empacotamento)

Roteiro para provar, de ponta a ponta, que a 005 funciona. Os detalhes de cada comando estão nos
contratos ([distribution](contracts/distribution.md), [maintenance](contracts/maintenance.md),
[cli-changes](contracts/cli-changes.md)); aqui ficam só os passos e o resultado esperado.

## Ambientes

| Nome | O que é | Usado em |
|---|---|---|
| **Dev** | A máquina do mantenedor, com o repositório, o uv e o Python 3.14 | Q1–Q5, Q12 |
| **Limpo** | Windows 10/11 sem Python, sem o `spdf` e com o idioma português: máquina virtual, Windows Sandbox (Pro/Enterprise) ou o computador de um colega | Q6–Q11 |
| **Pasta de exemplo** | `uv run python scripts/make_sample.py --scanned 5 <pasta>`, com PDFs de texto e escaneados (o nome "MARIA DA SILVA" aparece em alguns) | Q5, Q8, Q9 |

Em cada cenário, anote o resultado na `checklists/validation.md` (criada na validação final).

---

## Q1. Registro de versões (US2, SC-004)

1. `uv sync --locked --all-extras` num clone novo do repositório.
   - **Esperado:** o `.venv` é criado; `uv pip list` mostra exatamente as versões do `uv.lock`.
2. Trocar à mão um hash no `uv.lock`, apagar o `.venv` e repetir o passo 1.
   - **Esperado:** a instalação é recusada (hash não confere) e nada fica instalado.
3. Desfazer com `git checkout uv.lock`.

## Q2. Atualização deliberada (US2, FR-010)

1. `uv run python scripts/update_deps.py`.
   - **Esperado:** `exclude-newer` vai para hoje − 7 dias; o resumo lista o que mudou (ou "nenhuma
     atualização").
2. `git diff pyproject.toml uv.lock`.
   - **Esperado:** só a data e as versões listadas mudaram.
3. Descartar ou seguir o roteiro (testes, auditoria).

## Q3. Vulnerabilidades e licenças (US2, FR-011, FR-012)

1. `uv run python scripts/audit_deps.py`.
   - **Esperado:** código 0 e "Nenhuma vulnerabilidade conhecida (N pacotes verificados)", ou a
     lista com a versão que corrige.
2. Acrescentar em `packaging/audit-exceptions.toml` uma exceção com `review_by` no passado.
   - **Esperado:** se o id existir no relatório, a exceção é tratada como bloqueio (código 1).
     Remover depois.
3. `uv run python scripts/licenses.py --check --output THIRD_PARTY_LICENSES.md`.
   - **Esperado:** código 0; todas as bibliotecas listadas, nenhuma `proibida` ou `desconhecida`.

## Q4. Instalação pelo Python (US1, SC-001)

Numa conta do Windows sem o `spdf` no PATH. Pode ser a Dev, com o `.venv` desativado.

1. Rodar o comando do guia: `uv tool install --python 3.14 "spdf[windows-ocr] @ git+...@v0.9.0"`,
   ou, antes da tag, `@feat/005-install-packaging` (só para este teste).
   - **Esperado:** 1 comando instala.
2. Abrir um terminal novo, em `C:\`, e rodar `spdf --version`.
   - **Esperado:** `spdf 0.9.0` (sem "(executável)").
3. `spdf ocr`.
   - **Esperado:** windows pronto; sem a linha de outros motores.
4. `spdf config set ocr.rotate auto` e `spdf ocr fill -i <pasta de exemplo>`.
   - **Esperado:** a configuração e o cache ficam em `%APPDATA%\spdf` e `%LOCALAPPDATA%\spdf`.
5. Reinstalar com `--force`.
   - **Esperado:** `spdf config` e `spdf ocr` mostram a mesma configuração e as mesmas páginas.
6. `uv tool uninstall spdf`.
   - **Esperado:** `spdf` deixa de ser reconhecido num terminal novo; as pastas de dados continuam.
7. Python antigo: repetir o passo 1 forçando `--python 3.12` (o uv baixa o 3.12 se faltar).
   - **Esperado:** recusa antes de instalar, citando `>=3.14`.

## Q5. Gerar o executável (US3, FR-019)

1. `uv run python scripts/build_exe.py`.
   - **Esperado:** código 0; o `.zip` e o `.sha256` em `dist\`; o tamanho é informado; o teste
     rápido passou.
2. `uv run pytest -m packaging`.
   - **Esperado:** passa: `-w 2`, Ctrl+C sem processos sobrando, nada no Temp, entrada com o mesmo
     hash.
3. Gerar de novo, no mesmo commit, e comparar as versões das bibliotecas em `LICENCAS.txt` das
   duas gerações.
   - **Esperado:** idênticas.

## Q6. Instalar o executável num Windows limpo (US3, SC-002)

Cronometrar do download ao primeiro `find`.

1. Copiar o `.zip` e o `.sha256`.
2. Seguir o `LEIA-ME.txt`: `Get-FileHash` (igual ao `.sha256`), Desbloquear, descompactar, clique
   duplo em `instalar.cmd`.
   - **Esperado:** "✔ spdf 0.9.0 instalado em ...\Programs\spdf".
3. Apagar o `.zip` e a pasta descompactada. Abrir um terminal novo e rodar
   `spdf --version`.
   - **Esperado:** `spdf 0.9.0 (executável)`.
4. Rodar o `find` do Q8.
   - **Esperado:** em até 10 minutos no total, sem instalar nada além do `spdf`.

## Q7. Motores no executável (US3, FR-021, FR-021a)

1. `spdf ocr`.
   - **Esperado:** windows pronto; **uma** linha "Outros motores de OCR (ex.: rapidocr) não vêm no
     executável: ..."; sem linha do rapidocr.
2. `spdf find -t MARIA -i <pasta> --ocr --ocr-engine rapidocr`.
   - **Esperado:** código 2; "Motor de OCR desconhecido: rapidocr. Disponíveis: windows." + a dica.
3. `spdf find -t MARIA -i <pasta> --ocr`.
   - **Esperado:** a linha de outros motores **não** aparece.

## Q8. Mesmos resultados que a instalação pelo Python (US3, SC-003)

Copiar a pasta de exemplo para o ambiente Limpo e rodar, no executável e na Dev (instalação pelo
Python):

```powershell
spdf find -t "MARIA DA SILVA" -i <pasta> --ocr --csv lista.csv -w 4
spdf extract -t "MARIA DA SILVA" -i <pasta> -o <saída> --ocr -w 4
spdf extract --from-csv lista.csv -o <saída2>
spdf ocr fill -i <pasta> -w 4
```

**Esperado:** mesmas páginas na lista, mesmos arquivos gerados (nomes e número de páginas), mesmo
relatório e mesmos códigos de saída. O hash dos arquivos da pasta de entrada é o mesmo antes e
depois (SC-008).

## Q9. Processos e Ctrl+C no executável (US3, FR-018)

1. `spdf ocr fill -i <pasta> -w 4 --no-cache` e Ctrl+C no meio.
   - **Esperado:** "Interrompido..." no resumo, código 3.
2. No Gerenciador de Tarefas.
   - **Esperado:** nenhum `spdf.exe` sobrando em alguns segundos.
3. `Get-ChildItem $env:TEMP` antes e depois.
   - **Esperado:** nada novo do `spdf`.

## Q10. Atualizar e remover o executável (US3, US4, SC-005)

1. Com a versão instalada, gravar `spdf config set ocr.dpi 300` e preencher o cache.
2. Rodar o `instalar.cmd` de um pacote mais novo (ou do mesmo, gerado de novo).
   - **Esperado:** substitui; o PATH tem uma entrada só (`$env:Path -split ';'` num terminal novo);
     `spdf config` e `spdf ocr` mantêm os dados.
3. Com um terminal rodando `spdf ocr fill` (em andamento), rodar o `instalar.cmd`.
   - **Esperado:** "✖ O spdf está aberto..." e código 1; a versão anterior continua funcionando.
4. `remover.cmd`.
   - **Esperado:** a pasta `...\Programs\spdf` some; `spdf` não é reconhecido num terminal novo; o
     lembrete dos dados aparece; as outras entradas do PATH do usuário ficam iguais (comparar com
     uma cópia tirada antes do passo 2).
5. Rodar o `remover.cmd` de novo.
   - **Esperado:** "Nada a remover.", código 0.

## Q11. Ambiente difícil (casos limite)

1. Num usuário do Windows com acento e espaço no nome (`João Silva`), repetir Q6 e Q8 (um `find`).
2. Pasta de entrada com caminho de mais de 260 caracteres.
   - **Esperado:** o `find` e o `extract` funcionam.
3. Sem internet (rede desligada), repetir o `find --ocr`.
   - **Esperado:** funciona; nada é baixado.
4. Antes de instalar, acrescentar ao PATH do usuário uma entrada com `%USERPROFILE%\bin`.
   - **Esperado:** depois de instalar e remover, a entrada continua escrita com `%USERPROFILE%`.

## Q12. Partida e dados compartilhados (SC-006, US4)

1. No executável, rodar `Measure-Command { spdf --version }` duas vezes.
   - **Esperado:** a segunda ≤ 2 s.
2. Na Dev, com a instalação pelo Python e o executável instalados ao mesmo tempo, gravar uma
   preferência por um e ler pelo outro (chamar cada um pelo caminho completo).
   - **Esperado:** a mesma configuração e o mesmo uso do cache.
3. Ler a ADR 0016.
   - **Esperado:** diz onde ficam os dados em cada forma e como a Store (014) vai compartilhá-los.

## Regressão

```powershell
uv run pytest            # tudo, menos benchmark e packaging
uv run lint-imports      # contratos de camadas inalterados
uv run python -W error -m compileall -q src
```
