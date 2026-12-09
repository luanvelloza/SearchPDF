# ADR 0015 — Empacotamento e distribuição: uv a partir de tags e executável cx_Freeze em pasta

- **Status:** Aceito
- **Data:** 2026-12-08

## Contexto

Até a 0.8.0, o `spdf` só rodava a partir do código, num ambiente de desenvolvimento. A etapa 005
precisa de duas formas de instalação no Windows 10 e 11:
- **Pelo Python:** para quem já usa Python ou quer outros motores de OCR.
- **Sem Python:** para colegas que só querem usar o programa, sem administrador.

Restrições:
- **Licença:** a constituição proíbe copyleft forte no que vai com o `spdf`, inclusive o que é
  copiado para dentro do pacote.
- **Pasta temporária:** o FR-015 proíbe descompactar o programa no Temp a cada execução.
- **Processos:** o `spdf` usa vários processos (`-w`), e o executável precisa deles.
- **Repositório privado:** enquanto for privado, não há onde publicar no GitHub.
- **Janela:** uma interface com janela está prevista para a 013.

## Decisão

- **Instalação pelo Python com o uv, a partir de tags:**
  - comando: `uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@vX.Y.Z"`;
  - o uv instala o Python 3.14 se faltar;
  - os extras escolhem os motores;
  - não há publicação no PyPI nesta etapa.
- **Executável com o cx_Freeze, em pasta:**
  - `spdf.exe` (base `console`), `python314.dll` e `lib\`, gerados por `scripts/build_exe.py`
    só a partir do `uv.lock`, num ambiente novo (ADR 0017);
  - a configuração fica em `packaging/windows/freeze.py`;
  - nada é descompactado no Temp;
  - o runtime do Visual C++ vai na pasta (`include_msvcr`).
- **Edição:** o executável traz `spdf/shared/edition.json` (`{"name": "executável", "engines":
  ["windows"]}`). Com ela:
  - `spdf --version` diz `(executável)`;
  - os motores ficam restritos aos da edição;
  - o `spdf ocr` e a mensagem de motor desconhecido apontam o guia para os outros motores.

  Sem o arquivo (instalação pelo Python e desenvolvimento), nada muda.
- **Só o motor do Windows no executável:** o RapidOCR (~287 MB, numpy e onnxruntime) fica de
  fora. Quem precisa dele instala pelo Python.
- **Pacote `.zip` com scripts, sem instalador:** `spdf-X.Y.Z-windows-x64.zip`, com o
  `.sha256` ao lado. Dentro:
  - `programa\`;
  - `instalar.cmd` e `remover.cmd`, que chamam `spdf-path.ps1`;
  - `LEIA-ME.txt`;
  - `LICENCAS.txt` e `licencas\`.

  O `instalar.cmd` copia o programa para `%LOCALAPPDATA%\Programs\spdf` e troca a versão
  anterior por renomeação; com o `spdf` aberto, recusa e não muda nada. Depois, acrescenta a
  pasta ao PATH do usuário pelo Registro, sem expandir as entradas com `%VARIÁVEL%`, sem `setx`
  e sem administrador.
- **`multiprocessing.freeze_support()`** é a primeira instrução de `spdf.cli.main()`. Sem ela,
  os workers do executável quebram.
- **Distribuição:** enquanto o repositório for privado, o `.zip` e o `.sha256` vão por um canal
  interno (OneDrive ou Teams). Depois, vão anexados à release da tag.
- **Segundo executável previsto (013):**
  - `freeze.py` descreve os executáveis numa lista, hoje com um item;
  - a 013 acrescenta `spdf-gui` (base `gui`, sem console), na mesma pasta e com o mesmo `lib\`;
  - o `pyproject.toml` ganhará `[project.gui-scripts]`.

## Alternativas consideradas

| Opção | Por que não |
|---|---|
| PyInstaller | GPL-2.0+ com exceção para o carregador: exigiria emenda na constituição. O modo arquivo único descompacta no Temp. Fica como reserva se o cx_Freeze deixar de servir |
| Nuitka | Compila para C: exige um compilador (MSVC, ou um MinGW baixado na hora), e a geração leva muitos minutos |
| Briefcase | Pensado para apps com janela e instaladores MSI; a CLI é caso secundário |
| Python "embeddable" + lançador próprio | Exige escrever um `.exe` lançador, ou um `.cmd`, que pergunta "Deseja finalizar o arquivo em lotes?" no Ctrl+C |
| Instalador MSI ou Inno Setup | Recusado no `/speckit-specify`: mais uma ferramenta, e o `.zip` com scripts basta sem administrador |
| `setx` ou `[Environment]::SetEnvironmentVariable` para o PATH | Cortam em 1024 caracteres ou expandem as entradas com `%VARIÁVEL%` |
| RapidOCR no executável | Multiplica o tamanho do pacote para um motor alternativo |
| pipx | O uv instala o Python que falta e já é a ferramenta do projeto (ADR 0017) |

## Consequências

**Positivas:**
- Um colega sem Python instala com um clique duplo, sem administrador, e o Temp fica limpo.
- O pacote é gerado só a partir do registro: o mesmo commit dá o mesmo conteúdo.
- O hash publicado permite conferir o pacote enquanto não há assinatura digital.
- A janela da 013 entra na mesma pasta, sem mudar o formato (que é também o do MSIX, 014).

**Negativas / riscos:**
- **Sem assinatura digital** (fica para a 014): o Windows pode mostrar o aviso do SmartScreen,
  e antivírus podem desconfiar. O guia ensina a conferir o hash e a desbloquear o `.zip`.
- **Executável sem plugins:** quem quer outros motores precisa da instalação pelo Python.
- **Runtime do Visual C++ redistribuído:** os DLLs da Microsoft vão na pasta pela licença de
  redistribuição do Visual Studio (como no instalador oficial do Python). Não são código aberto,
  por isso não entram na lista do `licenses.py`.
- **Duas formas no mesmo computador:** o terminal usa a primeira no PATH. O guia recomenda
  manter uma só e mostra como saber qual está rodando.
