# Research: Instalação e empacotamento (005)

**Data:** 2026-12-08 · **Spec:** [spec.md](spec.md) · **Plano:** [plan.md](plan.md)

Cada item segue o formato **Decisão / Motivo / Alternativas**. Versões e comportamentos de
ferramentas externas foram conferidos na documentação em 2026-12-08. O que só se confirma
construindo o executável fica marcado como **verificar no protótipo** (tarefa de protótipo,
antes do resto da história 3).

---

## R1. Instalação pelo Python: `uv tool install` a partir de uma tag

**Decisão:** o guia recomenda o **uv** (Astral; licença MIT ou Apache-2.0) para instalar o `spdf`
como programa isolado:

```powershell
uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"
```

- **Motores:** o extra escolhe os motores (`[windows-ocr]`, `[rapidocr]`, `[ocr]` para os dois, ou
  nenhum).
- **Atualizar:** é o mesmo comando com a tag nova e `--force` (ou `uv tool install --reinstall`).
  O guia mostra a linha pronta da versão mais recente.
- **Remover:** `uv tool uninstall spdf`.
- **PATH:** o uv instala os comandos em `%USERPROFILE%\.local\bin`. Se essa pasta não estiver no
  PATH, o próprio uv avisa e `uv tool update-shell` corrige com um comando (FR-003).
- **Um caminho só:** o guia ensina só o uv (e o executável). Não há alternativa com pipx: menos
  texto, uma resposta para cada situação, e nenhum risco de instalar num Python mais novo e não
  testado (decisão de 2026-12-08).

**Motivo:**
- O uv instala sozinho o Python 3.14 quando ele não existe (`--python 3.14`). Com isso, o caso
  "Python ausente ou antigo" se resolve na própria instalação, e o FR-001a vira só a recusa de
  quem força um Python antigo (`--python 3.12`) ou instala por fora do guia.
- O uv é a mesma ferramenta do registro de versões (R3): uma ferramenta só para o mantenedor e
  para quem instala.
- A URL `git+...@vX.Y.Z` fixa a tag (decisão do `/speckit-clarify`). O repositório privado exige o
  Git e um login no GitHub com acesso; o Git Credential Manager, que vem com o Git para Windows,
  pede o login uma vez.

**Alternativas:**
- **pipx (como padrão ou como alternativa):** exige um Python 3.14 já instalado, não resolve a
  versão do Python sozinho e, com um Python mais novo instalado, tentaria instalar numa versão não
  testada. Recusado: o guia fica com um caminho só.
- **Publicar no PyPI:** recusado no `/speckit-specify` por enquanto.
- **Wheel anexado à release:** dois passos e atualização manual.

## R2. Python 3.14 como mínimo

**Decisão:** `requires-python = ">=3.14"`, sem teto.
- O uv (e o pip, para quem instala por fora do guia) recusa um Python mais antigo antes de
  instalar qualquer coisa, com uma mensagem que cita a versão exigida (FR-001a).
- Os testes rodam no 3.14 (o único declarado como testado no guia e no `CONTRIBUTING.md`).
- O arquivo `.python-version` (`3.14`) na raiz faz o uv usar essa versão no desenvolvimento sem
  precisar de `--python`; trocar de Python começa por ele.
- **Trocar de Python** (ex.: 3.17) é uma tarefa explícita numa branch: instalar a versão nova ao
  lado (`uv python install`), atualizar o registro (R5), testar nas duas versões, decidir entre
  trocar o mínimo ou ampliar a faixa (ampliar exige rodar os testes em cada versão declarada), e
  registrar no guia, no `CONTRIBUTING.md` e no CHANGELOG. Com o `--locked`, um ambiente novo
  numa versão sem suporte das bibliotecas compiladas falha com erro claro; nunca troca versões
  em silêncio.

**Motivo:** declarar só o que é testado (clarificação). Um teto no `requires-python` (`<3.15`)
faz os instaladores escolherem versões antigas do pacote em vez de recusar, o que é pior; a
compatibilidade com o 3.15 é tratada quando ele sair, com teste.

**Alternativas:** manter `>=3.12` (promessa não verificada) ou testar três versões à mão (sem CI).

## R3. Registro de versões: `uv.lock`

**Decisão:** o registro é o **`uv.lock`**, na raiz e versionado.
- Ele tem a versão exata, a origem e o hash SHA-256 de cada arquivo (wheel e sdist) de todas as
  bibliotecas, diretas e indiretas, de todos os extras e grupos.
- **Ambiente de desenvolvimento:** `uv sync --locked --all-extras`. Isso cria o `.venv` de sempre
  só com as versões do registro e recusa um arquivo com hash diferente.
- **Testes e geração do executável:** usam o mesmo registro.
- **Ferramentas de desenvolvimento:** `dev` sai de `[project.optional-dependencies]` e passa a
  `[dependency-groups]` (PEP 735), com os grupos:
  - `dev`: pytest, import-linter, reportlab, psutil;
  - `build`: cx_Freeze;
  - `audit`: pip-audit.

  Assim, `spdf[dev]` deixa de ser oferecido a quem instala o programa.

**Motivo:**
- O lock do uv é "universal": um arquivo só para todas as plataformas e extras, com hashes por
  padrão.
- `uv sync --locked` falha se o lock não corresponder ao `pyproject.toml`, o que pega um lock
  esquecido.
- `uv export --format requirements-txt` gera, quando preciso, a lista com hashes para o pip e para
  o pip-audit (R6).

**Alternativas:**
- **pip-tools (`pip-compile --generate-hashes`):** mantém só o pip, mas gera um arquivo por
  plataforma e por combinação de extras, não tem quarentena de versões nem instala o Python, e
  exigiria o pipx para quem instala.
- **`pylock.toml` (PEP 751):** é o padrão oficial, mas o suporte do pip ainda é experimental. O
  uv exporta esse formato se um dia for preciso.

**Constituição:** a restrição "Dependências instaladas via `pip`, em ambiente virtual (`.venv`)"
precisa de emenda (ver o plano, *Complexity Tracking*).

## R4. Faixas testadas no `pyproject.toml`

**Decisão:** cada dependência direta ganha um teto na próxima versão que pode quebrar:

| Dependência | Hoje | Faixa | Por quê |
|---|---|---|---|
| typer | `>=0.29` | `>=0.29,<0.30` | Série 0.x; o spdf usa partes internas (`TyperCommand`, Click embutido) |
| rich | `>=15` | `>=15,<16` | SemVer |
| pypdfium2 | `>=5.15` | `>=5.15,<6` | Já mudou de interface entre versões principais |
| rapidfuzz | `>=3.14` | `>=3.14,<4` | SemVer |
| winrt-* (5) | `>=3.0` | `>=4!10.0.28000.2957,<5!0` | Projeção gerada; versão principal muda a interface. As versões têm época: `4!10.0.x` é o pywinrt 4 (exige `winrt-runtime>=4,<5`), então o teto é a época seguinte (conferido na T007; o `<4` previsto excluiria a versão instalada) |
| rapidocr | `>=3.10` | `>=3.10,<4` | Modelos e interface mudam entre versões principais |
| onnxruntime | `>=1.32` | `>=1.32,<2` | SemVer |

- **O mínimo de cada faixa** passa a ser a versão do registro na entrega (o `uv lock` confirma).
- **O teto sobe** junto com a atualização do registro, quando os testes passam (R5).
- **Teste de arquitetura:** toda dependência direta tem mínimo e teto (FR-007).

**Motivo:** quem instala pelo Python não lê o `uv.lock`. Para um *aplicativo* instalado num
ambiente isolado, o teto só protege; os conflitos que tornam tetos ruins em bibliotecas não
existem aqui.

**Alternativa:** versões exatas (`==`) no `pyproject.toml`. Isso impede correções de segurança
dentro da série e duplica o lock.

## R5. Atualização deliberada e quarentena de 7 dias

**Decisão:**
- **Quarentena:** `[tool.uv] exclude-newer` recebe uma **data absoluta** (por exemplo
  `"2026-12-01T00:00:00Z"`).
- **Atualização:** o procedimento (`scripts/update_deps.py` e o `CONTRIBUTING.md`) é:
  1. pôr hoje − 7 dias nessa data;
  2. `uv lock --upgrade` (ou `--upgrade-package X`);
  3. mostrar o que mudou (`git diff uv.lock`, resumido pelo script como "pacote: versão antiga →
     nova");
  4. `uv sync --locked --all-extras`;
  5. rodar todos os testes, o `lint-imports` e a verificação de vulnerabilidades (R6);
  6. subir os tetos (R4) se uma série nova passou.
- **Correção de segurança dentro da quarentena:** `[tool.uv] exclude-newer-package = { pacote =
  "data" }`, com a justificativa no commit.
- **Quando revisar:** antes de cada versão do `spdf` e imediatamente diante de um alerta
  (clarificação).

**Motivo:**
- Uma duração relativa (`"7 days"`, aceita pelo uv desde a 0.9.17) muda de resultado a cada dia,
  e há relato de o `uv lock --check` passar a falhar sem nada mudar.
- A data absoluta é reproduzível e aparece no diff, como "até quando" a quarentena vale.

**Alternativa:** atualizar sem quarentena. Uma versão maliciosa costuma ser descoberta e retirada
em horas ou dias.

## R6. Verificação de vulnerabilidades

**Decisão:** **pip-audit** (PyPA, Apache-2.0), no grupo `audit` do registro, roda por
`scripts/audit_deps.py`:
1. `uv export --format requirements-txt --all-extras --no-emit-project` (com hashes);
2. `pip-audit -r <lista> --require-hashes --disable-pip`, contra a base pública de
   vulnerabilidades do Python (PyPI/OSV);
3. as exceções aceitas ficam em `packaging/audit-exceptions.toml`, cada uma com id,
   justificativa e data de revisão; o script classifica cada vulnerabilidade como `aceita` ou
   `bloqueia` (na implementação, em vez de `--ignore-vuln`, para a saída mostrar as aceitas);
4. saída: biblioteca, versão, vulnerabilidade, versão que corrige. Código ≠ 0 com qualquer
   vulnerabilidade não justificada.

Roda antes de cada versão (no roteiro de versão do `CONTRIBUTING.md`) e quando o mantenedor
quiser. Os alertas automáticos do GitHub (Dependabot alerts, sem PRs automáticos) podem ser
ligados no repositório para avisar entre versões, mas são opcionais.

**Motivo:** é a ferramenta da própria PyPA e funciona sobre a lista travada com hashes, sem
instalar nada além do que está no registro. A verificação só manda nomes e versões de pacotes
públicos para a base de vulnerabilidades, nunca dados do usuário (Princípio II não se aplica a
metadados do projeto).

**Alternativas:** `safety` (base comercial e licença menos clara); auditoria só pelos alertas do
GitHub (depende do repositório e não cobre a hora da versão).

## R7. Lista de licenças

**Decisão:** `scripts/licenses.py`, só com a biblioteca padrão (`importlib.metadata`), roda no
ambiente de geração do executável (R8) e no ambiente de desenvolvimento.

1. **Lista:** para cada distribuição, gera `nome · versão · licença (SPDX) · direta ou indireta`.
   - A licença sai de `License-Expression` (PEP 639), senão dos classificadores, senão do
     arquivo `packaging/license-overrides.toml` (preenchido à mão, com a origem).
   - O resultado vai para `THIRD_PARTY_LICENSES.md` (repositório; com todos os extras) e para
     `LICENCAS.txt` (dentro do pacote; só o que vai nele).
   - **Ferramentas** (grupos `dev`, `build` e `audit`, que não vão no pacote): conferidas à parte
     com `--tools`, pela regra da emenda 2.3.0 (copyleft fraco aceito; GPL e AGPL recusadas).
2. **Textos:** copia os arquivos de licença das `*.dist-info` (`licenses/`, `LICENSE*`,
   `COPYING*`) para `licencas/` dentro do pacote. Inclui também a licença do Python (PSF) e a
   do executável-base do cx_Freeze.
3. **Regra da constituição:**
   - permitido: MIT, BSD-2/3, Apache-2.0, ISC, PSF-2.0, Unlicense, HPND e afins;
   - MPL-2.0 só em dependência indireta;
   - GPL e AGPL recusadas;
   - licença desconhecida também recusa a versão.

**Motivo:**
- Redistribuir binários (Python, PDFium, as bibliotecas) obriga a levar os avisos de copyright
  e as licenças.
- Sem dependência nova: ferramentas como `pip-licenses` resolvem o mesmo com mais superfície.

**Alternativa:** `pip-licenses` (MIT). Exigiria mais uma dependência só para isso.

## R8. Empacotador: cx_Freeze, em pasta

**Decisão:** **cx_Freeze** (licença derivada da PSF, permissiva; 8.5+ suporta o Python 3.14).
- `build_exe` gera uma **pasta**: `spdf.exe` (base `console`), `python314.dll` e `lib\` com os
  pacotes. Não há descompactação em pasta temporária: o FR-015 é atendido pelo formato.
- A configuração fica em `packaging/windows/freeze.py` (ou `[tool.cxfreeze]` no `pyproject.toml`):
  - `packages = ["spdf", "winrt"]`, inclusive os pacotes `winrt` de namespace, cujos imports são
    feitos só na hora do uso;
  - `excludes` para o que não vai: `rapidocr`, `onnxruntime`, `numpy`, `tkinter`, `unittest`;
  - `include_msvcr = True`, para não depender do Visual C++ Redistributable.
- **Gerado só a partir do registro**, por `scripts/build_exe.py` (R11 descreve o pacote final):
  1. cria um ambiente novo em `build/exe-env` com `uv sync --locked --no-default-groups
     --extra windows-ocr --group build` (`UV_PROJECT_ENVIRONMENT`), com o projeto instalado não
     editável (`--no-editable`). O `--no-default-groups` é preciso porque o `pyproject.toml` liga
     todos os grupos por padrão no desenvolvimento;
  2. roda o cx_Freeze;
  3. grava o arquivo de edição (R9);
  4. gera as licenças (R7);
  5. roda o teste rápido do próprio executável (`--version`, `ocr`, um `find` com `-w 2` numa
     pasta de exemplo);
  6. compacta e grava o SHA-256.

**Motivo:**
- **Licença:** é a única opção madura sem copyleft e sem compilador de C. O PyInstaller é
  GPL-2.0+ com exceção para o bootloader, o que esbarra na regra "copyleft não pode ser adotado"
  da constituição e exigiria emenda.
- **Formato:** gera pasta por natureza (o formato decidido e o do MSIX).
- **Menos alertas:** os antivírus reclamam menos dele do que do PyInstaller.

**Verificar no protótipo:**
- os metadados (`spdf-*.dist-info`, com os *entry points* `spdf.ocr_engines`) e os pacotes
  `winrt` precisam ir junto (se o cx_Freeze não copiar, o script copia a `dist-info` para `lib\`);
- `-w 4` e Ctrl+C no executável (R10);
- partida ≤ 2 s (SC-006);
- tamanho;
- caminhos longos e perfil com acento.

**Resultado do protótipo (T023, 2026-12-08):** aprovado, com cx_Freeze 8.7.4 e freeze-core
0.8.1 a partir do `uv.lock`.
- **Metadados e motores:** o `spdf.exe` lista o motor windows (pronto) sem copiar a
  `dist-info` à mão; os *entry points* `spdf.ocr_engines` vão junto.
- **`-w 4`:** sem `multiprocessing.freeze_support()`, os workers quebram (`BrokenProcessPool`),
  como previsto na R10. Com a chamada, 4 workers `spdf.exe` processam o lote.
- **Interrupção:** com CTRL_BREAK no meio do `ocr fill -w 4`, o processo sai e nenhum `spdf.exe`
  sobra. O Ctrl+C real (resumo "Interrompido", código 3) não pôde ser enviado de dentro da
  sessão automatizada nem ao `spdf` do ambiente de desenvolvimento; fica no Q9 (manual).
- **Partida:** `spdf --version` em 0,20 s; `spdf ocr` em 0,33 s (SC-006: ≤ 2 s).
- **Temp:** nada novo depois das execuções (FR-015).
- **Tamanho:** pasta de 57 MB, 984 arquivos. Os maiores: pypdfium2 (7,6 MB), `python314.dll`
  (6,5 MB), rapidfuzz e pydantic-core (5,8 MB cada; o pydantic é dependência obrigatória do typer
  0.29), OpenSSL (5,8 MB).
- **Ajuste encontrado:** o rich importa as tabelas de Unicode pelo nome
  (`rich._unicode_data.unicode17-0-0`), o que o cx_Freeze não acha sozinho: sem `rich` em
  `packages`, o `--help` quebrava. O `--help` de todos os comandos passou depois disso.
- **Licenças das ferramentas:** `licenses.py --tools` sem GPL/AGPL. O cabarchive (LGPL-2.0+,
  dependência do freeze-core para gerar MSI) é aceito pela regra das ferramentas (2.3.0); o lief
  entrou no `license-overrides.toml` (Apache-2.0). O executável-base vem do freeze-core (MIT) e
  vai no pacote com a licença, junto com a do cx_Freeze (PSF-2.0).

**Alternativas:**

| Opção | Por que não |
|---|---|
| PyInstaller | Mais conhecido, mas a licença exige emenda na constituição, e o modo arquivo único é o padrão da documentação. Fica como **alternativa se o protótipo do cx_Freeze falhar**, com emenda explícita |
| Nuitka (Apache-2.0) | Compila para C: exige MSVC ou baixa um compilador MinGW64/zig na hora (mais uma origem externa), e a geração leva muitos minutos |
| Briefcase (BSD) | Pensado para apps com janela e instaladores MSI; a CLI é caso secundário |
| Python "embeddable" + atalho próprio | Licença limpa e metadados intactos, mas exige escrever um lançador `.exe` (ou um `.cmd`, que pergunta "Deseja finalizar o arquivo em lotes?" no Ctrl+C) |

## R9. Edição do executável e motores

**Decisão:** um módulo novo, `spdf/shared/edition.py`, lê um arquivo de dados opcional,
`spdf/shared/edition.json`. Esse arquivo só existe no executável: `build_exe.py` o grava com
`{"name": "executável", "engines": ["windows"]}`.

`current_edition()` devolve `Edition(name, engines)`, ou `None` na instalação pelo Python. Com
uma edição:

| Onde | O que muda |
|---|---|
| `extraction/ocr/registry.discover_engines()` | Filtra os *entry points* para os motores da edição. O RapidOCR deixa de aparecer, em vez de aparecer como "não instalado" |
| `load_engine("rapidocr")` | A mensagem de "motor desconhecido" ganha a indicação única `OTHER_ENGINES_HINT`. O código 2 vem do caminho de hoje (FR-021a) |
| `spdf ocr` | Uma linha depois dos motores (FR-021). Só nesse comando |
| `spdf --version` | `spdf 0.9.0 (executável)`, para o caso "qual `spdf` está rodando" |

**Motivo:**
- O arquivo de dados não depende do empacotador (`sys.frozen` muda entre ferramentas).
- O `shared` continua sem importar nada do projeto.
- Testes simulam a edição sem gerar o executável.

**Alternativas:**
- Remover o *entry point* `rapidocr` dos metadados no executável: frágil e invisível.
- Detectar pelo `sys.frozen`: não diz quais motores vão dentro.

## R10. Processos e Ctrl+C no executável

**Decisão:** `spdf.cli.main()` chama `multiprocessing.freeze_support()` antes de tudo. Fora do
executável a chamada não faz nada.
- O `ProcessPoolExecutor` usa *spawn* no Windows: cada worker relança o `spdf.exe`, e o
  `freeze_support` desvia esse relançamento para o worker em vez da linha de comando.
- O teste de arquitetura confere a chamada.
- O teste do executável (R16) roda `find -w 2` e um Ctrl+C simulado, e confere que nenhum
  `spdf.exe` sobra (psutil, já no grupo `dev`).

**Motivo:** sem a chamada, cada worker executaria a CLI de novo (com `--help`, porque não tem
argumentos do usuário), e o processamento travaria ou se multiplicaria.

## R11. Pacote e scripts de instalação

**Decisão:** o pacote é `spdf-0.9.0-windows-x64.zip`, com o `spdf-0.9.0-windows-x64.zip.sha256`
ao lado:

```text
spdf-0.9.0-windows-x64\
├── programa\           # a pasta do cx_Freeze (spdf.exe, python314.dll, lib\ ...)
├── licencas\           # textos das licenças (R7)
├── instalar.cmd        # clique duplo
├── remover.cmd         # clique duplo
├── spdf-path.ps1       # funções usadas pelos dois .cmd
├── LEIA-ME.txt         # o guia do executável, curto (aponta o INSTALACAO.md completo)
└── LICENCAS.txt        # lista: biblioteca, versão, licença
```

**`instalar.cmd`:**
- chama `powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0spdf-path.ps1" -Install`,
  porque o Windows costuma bloquear `.ps1` baixados com clique duplo;
- copia `programa\` para `%LOCALAPPDATA%\Programs\spdf.new`;
- se `%LOCALAPPDATA%\Programs\spdf\spdf.exe` estiver em uso (o `spdf` aberto), para com a mensagem
  "Feche o spdf e rode de novo", apaga a `.new` e deixa a versão anterior intacta;
- senão, troca as pastas por renomeação (`spdf` → `spdf.old`, `spdf.new` → `spdf`) e apaga a
  `.old`;
- acrescenta a pasta ao PATH do usuário;
- mostra "✔ spdf 0.9.0 instalado. Abra um terminal novo e digite: spdf --version".

**`remover.cmd`:** tira a entrada do PATH e apaga `%LOCALAPPDATA%\Programs\spdf`. Funciona mesmo
se a pasta já não existir. Lembra que a configuração e o texto guardado ficam no perfil e como
apagá-los (`spdf ocr clear` antes de remover, ou as duas pastas).

**PATH com segurança:**
- **Leitura e gravação pelo Registro** (`HKCU\Environment`, valor `Path`), com
  `DoNotExpandEnvironmentNames` na leitura e gravação como `REG_EXPAND_SZ`. Isso preserva entradas
  com `%VARIÁVEL%`. O `[Environment]::SetEnvironmentVariable(...,'User')` não serve: grava como
  `REG_SZ` e expande essas entradas.
- **Sem `setx`,** que corta em 1024 caracteres.
- **A lógica de editar a lista** (acrescentar sem duplicar, trocar uma entrada antiga do `spdf`,
  remover só a nossa, não reordenar) fica em funções puras de texto no `spdf-path.ps1`, testadas
  pelo pytest chamando o PowerShell.
- **Aviso às janelas abertas:** depois de gravar, transmite `WM_SETTINGCHANGE` ("Environment")
  para os terminais novos verem o PATH sem reiniciar a sessão.
- **Sem administrador:** o PATH do sistema nunca é tocado.

**Motivo:** cumprir o FR-017 e os casos limite (PATH longo, entrada antiga, programa em uso,
pasta apagada à mão) sem instalador nem permissão de administrador.

**Alternativas:** instalador MSI ou Inno Setup (recusado no `/speckit-specify`); `setx`
(destrutivo).

## R12. Conferência do pacote e aviso do Windows

**Decisão:**
- **Impressão digital:** o `.sha256` acompanha o `.zip`. O guia mostra como conferir:
  `Get-FileHash .\spdf-0.9.0-windows-x64.zip` e comparar com o arquivo.
- **Aviso do Windows:** o arquivo baixado da internet ou do Teams leva a "marca da Web". Depois
  de conferir o hash, o guia ensina **Propriedades → Desbloquear** no `.zip` antes de
  descompactar, o que evita o aviso do SmartScreen em cada arquivo.
- **Se o aviso aparecer mesmo assim:** "Mais informações → Executar assim mesmo", só depois de
  conferir o hash.
- **Antivírus:** o guia explica o que fazer e como conferir o hash.

**Motivo:** sem assinatura digital (fica para a 014), o hash publicado é o que permite saber que
o pacote é o original (FR-020).

## R13. Lugar dos dados e o pacote MSIX

**Decisão (ADR 0016):** nesta etapa as pastas não mudam (FR-022). A instalação pelo Python e o
executável são programas comuns e leem e gravam:
- `%APPDATA%\spdf\config.toml` (configuração);
- `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3` (cache).

**Para a 014:**
- O pacote MSIX declara `virtualization:ExcludedDirectories` com `$(KnownFolder:RoamingAppData)\spdf`
  e `$(KnownFolder:LocalAppData)\spdf`, mais a capacidade restrita `unvirtualizedResources`, que a
  Store aceita com justificativa.
- Com isso, a janela e a CLI do pacote (alias de execução `spdf`) gravam nas **mesmas pastas
  reais**, também compartilhadas com uma instalação pelo Python ou pelo executável na mesma
  máquina.
- **Alternativa de reserva:** desligar a virtualização de gravação inteira
  (`desktop6:FileSystemWriteVirtualization` = disabled), com a mesma capacidade.
- **Se a Store recusar as duas:** os dados do pacote ficam na pasta privada dele (o padrão do
  MSIX), e o guia avisa que o pacote não enxerga os dados de outra forma de instalação. A versão
  mínima do Windows exigida pela exclusão por pasta é conferida na 014, com um pacote de teste.

**Motivo:**
- Por padrão, o que um app empacotado grava em `AppData` vai para uma pasta privada do pacote.
  Um `spdf` instalado de outra forma não veria a mesma configuração e o mesmo cache.
- A exclusão por pasta resolve sem mudar o lugar dos dados de ninguém: nenhuma migração, nem
  agora nem na 014.

**Alternativas:**
- Mudar os dados para uma pasta fora de `AppData` (por exemplo, Documentos): exige migração, e o
  cache tem dados pessoais (não deve ir para uma pasta sincronizada).
- Uma variável de ambiente para o lugar dos dados: já existe para os testes
  (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`), mas não resolve a virtualização.

## R14. Segundo ponto de entrada (janela, 013)

**Decisão:** a configuração do cx_Freeze descreve os executáveis numa lista, com hoje um item
(`spdf`, base `console`). A ADR 0015 registra que a 013 acrescenta `spdf-gui` com base `gui` (sem
console), na mesma pasta e com o mesmo `lib\`. O `pyproject.toml` ganhará
`[project.gui-scripts]` na 013. Nada de janela é entregue agora (FR-024).

**Motivo:** prever sem entregar código morto; os dois executáveis compartilham a pasta, o que
também é o formato do MSIX.

## R15. Mensagens que citavam `pip install`

**Decisão:** as indicações de instalação dos motores deixam de citar
`pip install spdf[windows-ocr]` e `pip install spdf[rapidocr]`, que não são mais o jeito de
instalar. Passam a apontar o guia: `não está instalado. Veja "Motores de OCR" no guia de
instalação (INSTALACAO.md).`

Isso vale para os `INSTALL_HINT` dos dois motores e para a linha "nenhum motor instalado" do
`spdf ocr`. É a única mudança de mensagem fora das da edição (R9). O teste do motor RapidOCR é
ajustado.

**Motivo:** a mensagem antiga mandaria o usuário rodar um comando que não funciona
(Princípio III, mensagem clara).

## R16. Estratégia de testes

| Nível | O que confere | Onde |
|---|---|---|
| Unidade | `current_edition()` com e sem arquivo; filtro do registro; dica no "motor desconhecido"; linha do `spdf ocr`; `--version` com edição | `tests/unit/shared/test_edition.py`, `tests/unit/extraction/ocr/test_registry_edition.py`, `tests/integration/test_ocr_command.py`, `test_root_cli.py` |
| Arquitetura | `freeze_support` em `main()`; todas as dependências diretas com mínimo e teto; `requires-python >=3.14`; `uv.lock` presente, com hash em todo pacote e coerente com o `pyproject.toml` (nomes); `dev` fora dos extras | `tests/architecture/test_packaging_rules.py` |
| Scripts | Edição do PATH: acrescentar, sem duplicar, trocar entrada antiga, remover só a nossa, preservar `%VAR%` e a ordem (funções puras do `spdf-path.ps1`, pelo PowerShell) | `tests/packaging/test_path_script.py` |
| Licenças | Classificação (permitida, MPL indireta, proibida, desconhecida) com metadados falsos | `tests/unit/scripts/test_licenses.py` |
| Executável | Gera o pacote e roda `--version`, `ocr`, `find -w 2`, Ctrl+C sem sobras, nada no Temp, hash da entrada inalterado | `tests/packaging/test_exe.py`, marcador `packaging` (fora da execução padrão, como o `benchmark`) |
| Manual | Windows limpo sem Python: guia do executável e da instalação pelo Python | `quickstart.md` |

## R17. Distribuição enquanto o repositório é privado

**Decisão:**
- **Enquanto o repositório é privado:** o mantenedor distribui o `.zip` e o `.sha256` por um canal
  interno (OneDrive ou Teams). O guia diz onde buscar.
- **Quando for público:** os dois arquivos vão anexados à release da tag no GitHub, e o guia passa
  a apontar para lá.
- **Instalação pelo Python:** funciona com o repositório privado para quem tem acesso (R1).

**Motivo:** decisão do `/speckit-specify`; nada no pacote depende do canal.
