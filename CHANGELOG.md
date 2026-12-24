# Changelog

Todas as mudanças relevantes do `spdf` são registradas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e o projeto usa [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [1.0.0] - 2026-12-24

Funcionalidade 014: o **SearchPDF** vira um projeto público, para qualquer pessoa ([spec](specs/014-microsoft-store/spec.md), [ADR 0020](docs/adr/0020-pacote-e-dados-na-store.md), [ADR 0021](docs/adr/0021-protecao-dos-dados-guardados.md)). É a primeira versão pública, a mesma na Microsoft Store, no executável e na instalação pelo Python.

**Compromisso de compatibilidade:** a partir desta versão, o projeto segue o [Semantic Versioning](https://semver.org/lang/pt-BR/) para valer. Uma mudança incompatível nos subcomandos, nas opções, nos códigos de saída, na pasta de resultado ou nas colunas do `relatorio.csv` só entra numa 2.0.0.

### Added
- **Microsoft Store:** o SearchPDF no menu Iniciar e o comando `spdf` no terminal, num pacote só. Os dados do app da Store ficam numa pasta própria, que o Windows apaga ao desinstalar. `spdf --version` diz `(Microsoft Store)`.
- **Guardar ou não o texto lido** (`ocr.keep_text`: `ask`, `yes` ou `no`): antes da primeira leitura de páginas escaneadas, o terminal e a janela perguntam se o texto pode ficar guardado no computador. Com "Não", a busca lê as páginas e não guarda nada. Muda-se depois nas Preferências ou com `spdf config set ocr.keep_text`.
- **Grupo "Sobre"** nas Preferências da janela: a versão, a política de privacidade e a página do projeto.
- **Política de privacidade** publicada em `https://luanvelloza.github.io/SearchPDF/privacidade`.
- **Instalação pelo GitHub:** o executável, com a impressão digital, na página de versões, e a instalação pelo uv, sem conta no GitHub.

### Changed
- **Dados pessoais criptografados** com a conta do Windows, em todas as formas de instalação: o texto lido das páginas escaneadas e de quais PDFs ele veio (`ocr-texto.sqlite3`, no lugar do `ocr-cache.sqlite3`) e as últimas pastas e termos da janela (`historico.dat`). Copiados para outra conta ou outro computador, não abrem.
- **Sem terminal, o texto lido não é guardado** enquanto ninguém escolher, e um aviso diz como escolher. O resultado e o código de saída não mudam. O `spdf ocr fill` sem terminal e sem escolha sai com o código `2`: em scripts, grave antes `spdf config set ocr.keep_text yes`.
- **Componente da janela (WebView2) mais quieto:** a verificação de endereços (SmartScreen), o preenchimento automático, o salvamento de senhas e os relatórios de falha ficam desligados, só no SearchPDF.
- `spdf ocr` diz que o texto guardado é criptografado e, com `ocr.keep_text = no`, mostra `Guardar: não`. A dica sobre outros motores de OCR fala em "esta instalação", no executável e na Store.
- O nome **SearchPDF** no README, nos guias e na janela; `spdf` continua sendo o comando.

### Removed
- **O texto legível guardado pelas versões anteriores** é apagado na primeira execução, com um aviso único; as páginas escaneadas são lidas de novo quando forem necessárias. O histórico antigo da janela é convertido para a forma criptografada.

## [0.11.0] - 2026-12-16

Funcionalidade 013, a janela **SearchPDF** ([spec](specs/013-gui/spec.md), [ADR 0019](docs/adr/0019-janela-pywebview.md)), para quem não usa o terminal. A linha de comando continua igual, conferida pelo teste de ouro.

### Added
- **Janela SearchPDF**, com as mesmas regras, a mesma configuração e os mesmos resultados da linha de comando:
  - **Procurar e extrair:** o que procurar, onde estão os PDFs e onde salvar. O andamento mostra o PDF e a página em leitura e o tempo que falta; "Parar" guarda o que já foi encontrado. As últimas pastas usadas ficam à mão nos dois campos. O resumo abre a pasta, o relatório e cada PDF;
  - **Revisar antes de extrair:** a lista das páginas encontradas, com a página ao lado e o nome destacado, zoom e página ampliada, que também gira (para as digitalizadas de lado). Arraste a divisória para ver a página ao lado maior. Desmarque as que não são da pessoa e extraia só as outras;
  - **Listas salvas:** salvar a lista e abrir depois, também as do `spdf find --csv`. Cada página é conferida de novo ao abrir;
  - **Páginas escaneadas:** preparar uma pasta antes, com o tempo estimado, e ver ou apagar o texto guardado;
  - **Preferências:** as chaves do `spdf config` com explicação, tema claro ou escuro (também na barra de título), histórico e registros técnicos;
  - **Sem servidor:** a tela vem toda no programa, sem endereço de internet, e o SearchPDF não envia seus documentos, termos nem resultados a ninguém.
- **`spdf gui`** abre a janela. Pelo Python, com o extra opcional `gui`; no executável, o `spdf-gui.exe` já vem na mesma pasta.
- **`run.workers`** no `spdf config`: quantos PDFs ler ao mesmo tempo (`auto` ou um número), para deixar o computador mais leve sem digitar `-w` toda vez.
- `spdf.exe` com o ícone do SearchPDF. O `instalar.cmd` também percebe a janela aberta e não troca o programa com ela em uso.

### Fixed
- Duas execuções seguidas **no mesmo processo**, com um worker só, não perdem mais o texto guardado do OCR. Não afetava a linha de comando, que roda uma vez e termina.

## [0.10.0] - 2026-12-09

Funcionalidade 012, eventos e cancelamento nos pipelines ([spec](specs/012-pipeline-events/spec.md), [ADR 0018](docs/adr/0018-eventos-e-cancelamento.md)). Preparação da interface de janela (013): **nenhuma mudança na saída da linha de comando**, conferida por um teste de ouro com 31 casos gravados com a 0.9.0.

### Changed
- **Ctrl+C com OCR para depois da página em andamento,** não mais depois do PDF inteiro. O PDF parado no meio aparece como "execução interrompida", sem PDF parcial, e o texto das páginas já lidas fica guardado: rodar de novo lê só as páginas que faltaram. Sem OCR, nada muda. Vale para `extract`, `find`, `extract --from-csv` e `ocr fill`.
- O log (`--log`) registra em que página um PDF parou: `interrupted <arquivo> page=<n> of=<total>`.

### Added
- **Interface de avisos para outros apresentadores** (`spdf.shared.events`), usada pela futura janela:
  - os pipelines avisam um ouvinte de cada etapa, de cada PDF terminado e, com OCR, do andamento por página, e terminam com o resumo;
  - **cancelar** de outra thread (`RunControl.cancel()`) tem o mesmo efeito do Ctrl+C;
  - **confirmar** antes de baixar da nuvem do OneDrive e antes do OCR restante do `ocr fill`: "não" vale como `--skip-cloud` / `--dry-run`. A linha de comando responde "sim" sozinha;
  - todo aviso vai e volta pelo JSON.
- Se a apresentação no terminal falhar no meio de uma execução, o resultado do que terminou é gravado e a CLI mostra `✖ Erro ao mostrar o andamento: <tipo>: <mensagem>`, com o código 3.

### Fixed
- **Ctrl+C logo depois de começar** uma execução com vários processos não enche mais a tela de tracebacks, um por processo auxiliar, e não termina com `BrokenProcessPool`: no Windows, os processos auxiliares não recebem mais o Ctrl+C (o principal avisa que devem parar), e o resumo mostra os PDFs como "execução interrompida", com o código 3.

## [0.9.0] - 2026-12-09

Funcionalidade 005, instalação e empacotamento ([spec](specs/005-install-packaging/spec.md), [guia](docs/INSTALACAO.md), ADRs [0015](docs/adr/0015-empacotamento-e-distribuicao.md), [0016](docs/adr/0016-lugar-dos-dados-e-msix.md) e [0017](docs/adr/0017-dependencias-travadas.md)).

### Added
- **Instalação pelo Python com um comando:** `uv tool install --python 3.14 "spdf[windows-ocr] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.9.0"`. O uv instala o Python 3.14 se faltar; os extras escolhem os motores de OCR; atualizar é o mesmo comando com a tag nova e `--force`.
- **Executável para Windows, sem Python:** `spdf-0.9.0-windows-x64.zip`, com o `.sha256` para conferir.
  - **Instalação sem administrador:** o `instalar.cmd` copia o programa para `%LOCALAPPDATA%\Programs\spdf` e acrescenta essa pasta ao PATH do usuário, sem mudar as outras entradas. O `remover.cmd` desfaz os dois.
  - **Atualização:** o `instalar.cmd` de uma versão nova troca a anterior. Com o `spdf` aberto, recusa e não muda nada.
  - **Motores:** traz só o motor de OCR do Windows. `spdf --version` diz `(executável)`, e o `spdf ocr` aponta o guia para os outros motores.
  - **Pasta temporária:** nada é descompactado nela.
- **Guia de instalação** ([docs/INSTALACAO.md](docs/INSTALACAO.md)): qual forma escolher, executável, instalação pelo Python, motores de OCR, onde ficam os dados, qual `spdf` está rodando e problemas comuns.
- **Versões travadas:** `uv.lock`, com a versão exata e o hash de cada biblioteca, usado no desenvolvimento, nos testes e no executável.
- **Scripts de manutenção** (`scripts/`):
  - `update_deps.py`: atualização deliberada, com quarentena de 7 dias;
  - `audit_deps.py`: vulnerabilidades conhecidas, com exceções que vencem;
  - `licenses.py`: lista de licenças e conferência;
  - `build_exe.py`: geração do executável.
- `THIRD_PARTY_LICENSES.md` com as licenças das bibliotecas distribuídas.

### Changed
- **Python 3.14 ou mais novo** (antes, 3.12). A instalação com um Python mais antigo é recusada antes de instalar qualquer coisa.
- **Faixas de versão testadas:** cada dependência direta tem um mínimo e um teto no `pyproject.toml` (ex.: `typer>=0.29.3,<0.30`).
- **Ferramentas de desenvolvimento num grupo:** `dev` é um grupo do uv, não mais um extra (`spdf[dev]` deixou de existir). O ambiente de desenvolvimento é criado com `uv sync --locked --all-extras` ([CONTRIBUTING.md](CONTRIBUTING.md)).
- **Dicas dos motores de OCR:** apontam o guia de instalação ("Veja \"Motores de OCR\" no guia de instalação (INSTALACAO.md).") em vez de um comando `pip install`.

## [0.8.0] - 2026-12-07

Funcionalidade 011, comando `spdf ocr` ([spec](specs/011-ocr-command/spec.md), [ADR 0014](docs/adr/0014-comando-ocr.md)).

### Added
- `spdf ocr fill`: passa o OCR antes e **só guarda o texto**, para as buscas com `--ocr` ficarem rápidas depois. Não procura termos e não gera arquivos.
  - **Mesmas páginas e mesmo texto do `extract --ocr`:** as mesmas opções de origem e de OCR (`-i`, `-n`, `--include`, `--exclude`, `--skip-cloud`, `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate`, `--no-cache`) e a mesma configuração, sem precisar de `--ocr`. Um motor por execução.
  - **Levantamento sem OCR:** lê a camada de texto de cada PDF e conta as páginas que precisam de OCR, as já guardadas e as que têm texto. Um segundo `fill` só faz o levantamento (no máximo o dobro de um `find` sem OCR).
  - **Estimativa antes de começar:** volume estimado e teto. Acima de 90% do teto (o nível que o cache mantém depois do descarte), recusa antes de qualquer OCR e sugere o teto (código 2); se couber no teto mas não no espaço livre, avisa quanto texto antigo vai sair.
  - **Amostra de tempo:** até 16 páginas passam pelo OCR primeiro e dão o tempo estimado ("cerca de 3 h 10 min"); o texto delas fica guardado. Depois, barra por página com o tempo restante.
  - **`--dry-run`:** para depois da estimativa e da amostra.
  - **Ctrl+C** mantém o que já foi lido; rodar de novo continua de onde parou (código 3). Falhas de OCR e PDFs não verificados aparecem no resumo (código 3).
  - **Opções de busca e saída** (`-t`, `-o`, `--fuzzy`, `--csv`, `--from-csv`...) e `--ocr` são recusadas com uma explicação (código 2).
- `spdf ocr` mostra o uso do texto guardado **por motor** (páginas e espaço aproximado), inclusive de motores que não estão mais instalados.
- `spdf ocr clear --ocr-engine MOTOR` apaga só o texto daquele motor e compacta o arquivo, para o espaço voltar de fato. Útil depois de atualizar um motor.

### Changed
- `spdf check-ocr` virou `spdf ocr`, e `spdf clear-cache` virou `spdf ocr clear`, sem apelidos (os nomes antigos dão "comando desconhecido"). O `--help` principal lista `extract`, `find`, `config` e `ocr`.
- `spdf ocr clear` funciona com o cache aberto por outra execução do `spdf`: o texto é apagado por dentro do arquivo, e o comando avisa se o arquivo não pôde ser compactado (código 1). Antes, o `clear-cache` terminava com erro.

## [0.7.0] - 2026-12-07

Funcionalidade 010, extrair a partir da lista do `find` ([spec](specs/010-extract-from-csv/spec.md)). Ajustada depois de testes com casos reais: a lista passou a guardar o motor do OCR que leu cada página.

### Added
- `spdf extract --from-csv LISTA`: lê a lista do `spdf find --csv` (revisada no Excel ou feita à mão) e gera os PDFs **só com as páginas listadas**, sem varrer pastas.
  - **Da lista vêm** o termo, os PDFs e o modo da busca; `-t`, `-i`, `-n`, `--include` e `--exclude` não combinam com a opção (código 2).
  - **Mesmas regras do `extract`:** nomes, ` (2)`, `aproximados\`, `--per-page`, `--dry-run`, `relatorio.csv`, nunca sobrescrever e códigos de saída.
  - **Reconferência:** cada página é lida de novo e conferida no modo da lista, com OCR forçado nas linhas que trazem o motor em `via_ocr`, **com esse mesmo motor** (uma lista pode misturar motores), e busca aproximada nas `aproximado` (limiar da linha ou o em vigor, o menor). Só as páginas listadas são lidas. Página que não confere mais é pulada e avisada, com o motivo e a linha (código 3).
  - **Lista editada à mão:** lida também quando regravada pelo Excel em português (Windows-1252, `;` ou `,`); colunas achadas pelo nome; linhas inválidas puladas com o número da linha e o motivo (código 3); linhas repetidas consideradas uma vez; linha acrescentada só com `termo`, `arquivo` e `pagina`; `pagina` vazia (do `--files-only`) busca o PDF inteiro; linhas não verificadas pelo `find` ignoradas.
  - **Recusadas (código 2):** lista com mais de um termo ou mais de um modo, opção `--exact`/`--regex` que contradiz a lista, lista sem as colunas obrigatórias, motor de OCR da lista indisponível (sugere `--ocr-engine` ou `--no-ocr`).
  - **`--ocr-engine` sem `--ocr`:** com `--from-csv`, escolhe outro motor para todas as páginas de OCR da lista; se a página não conferir, o motivo diz com que motor ela foi lida na lista e com qual foi reconferida.
  - **Proteção:** a pasta de cada PDF listado é somente leitura (saída e `--log` fora delas); a lista só é lida, e `--log` não pode ser ela.
  - **Resumo:** linha `ℹ Lista: ...` com o modo e de onde ele veio, "N páginas reconferidas" e os blocos das páginas que não conferem, das linhas inválidas, das repetidas e das ignoradas.

### Changed
- A lista do `find --csv` ganhou a coluna `modo` (`tolerante`, `exato` ou `regex`), no fim, como manda o contrato. Listas antigas, sem a coluna, continuam sendo lidas.
- A trava da entrada aceita várias pastas protegidas; os usos de antes não mudam.
- A coluna `via_ocr` da lista do `find --csv` e do `relatorio.csv` traz o **nome do motor** que leu a página (`windows`, `rapidocr`) no lugar de `sim`; `não` continua igual. Ao ler uma lista, `sim` é linha inválida: gere a lista de novo.

### Fixed
- O resumo separa as páginas exatas das aproximadas sempre que houver página aproximada, mesmo sem `--fuzzy` (antes, as aproximadas da lista do `--from-csv` apareciam só no aviso).

## [0.6.0] - 2026-12-05

Funcionalidade 007, modo só pesquisa ([spec](specs/007-find/spec.md)).

### Added
- `spdf find` (atalho `spdf f`): como a pesquisa avançada do Acrobat, lista onde o termo aparece (arquivo e página), **sem gerar PDFs** nem pasta de saída.
  - **Mesmas regras do `extract`:** as mesmas opções de origem, busca, OCR, busca aproximada e execução, a mesma configuração (`spdf config`) e as mesmas páginas encontradas.
  - **Tabela no final:** ordenada por caminho e página. Colunas "Tipo" e "Similaridade" só com a busca aproximada e "OCR" só se alguma página veio do OCR; as aproximadas em amarelo; caminho clicável nos terminais que suportam.
  - **Contagem ao vivo** na barra de progresso (`37 páginas em 12 PDFs até agora`).
  - **Ctrl+C:** a tabela e a lista trazem tudo o que já foi encontrado.
  - **Muitos resultados:** acima de 200 linhas, o resumo sugere `--csv`.
- `--csv ARQUIVO`: grava a lista (`termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao`, UTF-8 com `;`).
  - **Arquivo ou pasta:** `--csv D:\Listas` cria `D:\Listas\lista-maria-jose.csv`.
  - **Caminho conferido antes da busca;** se a gravação falhar no fim, a tabela aparece mesmo assim e o resumo diz o motivo (código 3).
  - **Fora da entrada:** o arquivo não pode ficar dentro da pasta de entrada.
  - **Nunca sobrescreve:** cria `lista (2).csv` e o resumo mostra o nome usado.
  - **Contrato estável** para a etapa 010 (`spdf extract --from-csv`).
- `--files-only`: uma linha por PDF, com a 1ª página encontrada. Para de ler cada PDF ali (sem OCR nas páginas seguintes): cerca de 5× mais rápido no teste de desempenho.

### Changed
- A extração entrega o texto página a página, o que permite parar a leitura no meio de um PDF.
- `extract` e `find` compartilham o encanamento do pipeline, as opções da linha de comando e as regras do CSV (dialeto e linhas de não verificados). O `relatorio.csv` não muda.

## [0.5.0] - 2026-12-03

Funcionalidade 003, busca aproximada ([spec](specs/003-fuzzy-search/spec.md), [ADR 0013](docs/adr/0013-algoritmo-da-busca-aproximada.md)).

### Added
- `--fuzzy`: encontra o termo com erros típicos de OCR (`MARlA JOSE`, `Mraia Jose`, `Luis` por `Luiz`), espaços quebrados (`Ma ria`, `MariaJose`) e conectivo ausente ou trocado (`Maria José Silva`).
  - **Exato primeiro:** uma página com o termo exato nunca vira aproximada.
  - **Cada palavra conta:** no máximo 1 letra diferente até 5 letras, 2 acima; "Souza" não passa por "Silva".
  - **Números sempre exatos** (CPF, matrícula, `A1234`).
- Páginas aproximadas vão para a subpasta **`aproximados\`** da pasta da execução, com a mesma regra de nomes; um mesmo PDF pode gerar um arquivo de exatas e outro de aproximadas.
- Colunas `tipo` (`exato`/`aproximado`) e `similaridade` no fim do `relatorio.csv` (as 6 anteriores não mudam).
- Resumo com `páginas exatas` e `⚠ N páginas aproximadas em M PDFs, revisar em aproximados\`; `--dry-run` marca `(aprox. N%)`.
- `--fuzzy-threshold N` (0–100, padrão 85) e `--no-fuzzy`.
- Chaves de configuração `fuzzy.enabled` (busca aproximada sempre ligada, desligada por padrão) e `fuzzy.threshold`.
- `scripts/fuzzy_approval.py`: teste de aprovação com o mesmo lote e gabarito do OCR, imprimindo só métricas (limiares 80, 85 e 90 e possíveis falsos positivos).
- `scripts/make_sample.py --fuzzy`: massa de teste com nomes "mal lidos", iscas, CPFs e matrículas.

### Changed
- Nova dependência obrigatória: `rapidfuzz` (MIT, sem dependências, ~6 MB), carregada só com a busca aproximada ligada. Sem `--fuzzy`, nada fica mais lento.
- `spdf config` passa a listar 8 chaves.

## [0.4.0] - 2026-12-01

Funcionalidade 009, configuração permanente ([spec](specs/009-config/spec.md), [ADR 0012](docs/adr/0012-configuracao-permanente.md)).

### Added
- `spdf config`: lista as preferências (valor, `padrão` ou `alterado`, descrição e caminho do arquivo); `get <chave>`, `set <chave> <valor>`, `reset <chave>` e `reset --all`. Sem atalho de uma letra.
- Preferências em `%APPDATA%\spdf\config.toml` (só preferências, sem dados pessoais), gravadas de forma atômica:
  - `ocr.enabled`: OCR sempre ligado (o padrão do programa continua desligado);
  - `ocr.engine`: motor padrão (precisa estar instalado);
  - `ocr.dpi`, `ocr.rotate` e `ocr.min_chars`: padrões das opções `--ocr-*`;
  - `ocr.cache_max`: teto do texto guardado pelo OCR, de 100 MB a 100 GB (padrão 1 GB).
- Prioridade: opção digitada → `config.toml` → padrão do programa.
- `--no-ocr`: desliga o OCR numa busca, mesmo com `ocr.enabled`.
- Com o OCR ligado pela configuração, o resumo mostra `ℹ OCR ligado pela configuração`, também com `--quiet`.
- Arquivo de configuração ilegível, chave desconhecida ou valor inválido nunca impedem uma busca: geram um aviso (no console, também com `--quiet`, e no `--log`) e o programa usa os padrões. O `set` não sobrescreve um arquivo ilegível; o `reset --all` o guarda como `config.toml.bak`, e o `reset --all` seguinte apaga as cópias.

### Changed
- As opções `--ocr-*` e `--no-cache` passam a exigir o OCR **ligado** (por `--ocr` ou por `ocr.enabled`). Sem configuração, a mensagem de erro é a mesma da 0.3.0.
- `spdf check-ocr` marca o motor em vigor como padrão (`(padrão, da configuração)` quando vem do arquivo) e mostra o teto em vigor.
- Um motor gravado na configuração que não está disponível recusa a busca com OCR e explica como mudar; o `spdf` nunca troca de motor sozinho.

## [0.3.0] - 2026-11-26

Funcionalidade 002, OCR opcional com motores plugáveis e cache ([spec](specs/002-ocr-cache/spec.md)).

### Added
- `--ocr`: lê também páginas escaneadas. O OCR roda só nas páginas sem texto ou com menos de `--ocr-min-chars` caracteres (padrão 50); com `--ocr-force`, também nas que são ≥ 80% imagem. A página entra se o termo estiver no texto original ou no do OCR.
- Motores de OCR como plugins opcionais, descobertos automaticamente (API pública v1):
  - `windows` (**padrão**): `pip install spdf[windows-ocr]`, ~2 MB;
  - `rapidocr`: `pip install spdf[rapidocr]`, ~287 MB.
- `--ocr-engine` e `--ocr-dpi`.
- Orientação automática do conteúdo antes do OCR (`--ocr-rotate auto`, padrão): começa pelo giro horário (folhas em pé com o formulário deitado), aprende a orientação que mais acerta e aceita `cw`, `ccw`, `180` ou `none` para fixá-la.
- Cache local do texto do OCR (`%LOCALAPPDATA%\spdf`), por motor:
  - substituído quando o PDF muda;
  - teto de 1 GB com descarte dos menos usados;
  - `--no-cache` para não reaproveitar.
- `spdf check-ocr` (motores, padrão, uso do cache) e `spdf clear-cache`.
- Coluna `via_ocr` no `relatorio.csv` (ao fim; as 5 colunas anteriores não mudam) e linhas de páginas com falha no OCR.
- `scripts/ocr_approval.py`: teste de aprovação que compara os motores em páginas reais e imprime só métricas, com a mesma orientação automática, `--rotate`, `--dpi` e `--diagnostico` (números por linha do gabarito).
- Aprovado em páginas escaneadas reais: o motor `windows` encontrou 9 de 9 nomes (100%), 0,28 s por página.

### Changed
- Sem `--ocr`, o resumo sugere `--ocr` quando há páginas sem texto.
- O código de saída `3` também indica páginas com falha no OCR.

### Fixed
- Uma instalação limpa (`pip install spdf`, sem as dependências de desenvolvimento) falhava ao iniciar com `No module named 'click'`. O erro vinha da 0.2.0: o atalho `spdf e` importava o `click`, que o Typer 0.29 não instala mais. Um teste de arquitetura agora garante que os módulos só importam dependências declaradas.

### Security
- O cache fica fora da entrada (recusado se `SPDF_CACHE_DIR` apontar para dentro dela), não é sincronizado, não sai da máquina e pode ser apagado com `clear-cache`. Ele contém dados pessoais e não é cifrado (decisão registrada na spec).

## [0.2.0] - 2026-11-25

Funcionalidade 008, apelidos de subcomandos ([spec](specs/008-command-aliases/spec.md)).

### Added
- Atalho `spdf e`, idêntico a `spdf extract`: mesmas opções, mesmo resultado e mesmo código de saída.
- `spdf --help` mostra o atalho; `spdf e --help` mostra a ajuda do `extract`.
- As letras `f` (`find`) e `i` (`index`) ficam reservadas para os próximos subcomandos.
- Os atalhos são fixos: não há correspondência por prefixo (`spdf ex` é erro).

## [0.1.0] - 2026-11-24

Primeira versão: funcionalidade 001, extrair páginas por termo ([spec](specs/001-extract-pages/spec.md)).

### Added
- Subcomando `spdf extract -t TERMO [-i ENTRADA] [-o SAÍDA]`:
  - busca recursiva em todos os PDFs da entrada;
  - um PDF novo por PDF de origem, contendo só as páginas encontradas.
- Comparação tolerante por padrão: ignora maiúsculas e minúsculas, acentos, espaços repetidos e quebras de linha. Também `--exact` e `--regex`.
- Pasta de resultado única, `spdf_<termo>_<data-hora>`:
  - arquivos `<nome original>-<termo>.pdf`;
  - nomes repetidos numerados ` (2)`, ` (3)`, em ordem estável.
- `relatorio.csv`: UTF-8 com BOM, separador `;`, uma linha por página encontrada e uma por arquivo não verificado.
- `--dry-run`, `--no-report`, `--per-page`, `-n/--no-recursive`, `--include`/`--exclude`, `--skip-cloud`, `-w/--workers`, `-q/--quiet`, `-v/--verbose`, `--log`, `-V/--version`.
- Arquivos só na nuvem do OneDrive são baixados por padrão, com aviso de volume.
- Processamento paralelo por PDF. Ctrl+C grava o que já foi encontrado e lista os pendentes.
- Códigos de saída: `0` encontrou, `1` não encontrou, `2` erro de uso, `3` algum arquivo não verificado.

### Security
- A pasta de entrada é somente leitura:
  - a saída e o log nunca podem ficar dentro dela;
  - toda gravação é verificada antes;
  - nada é sobrescrito.
- Verificado por teste de integridade (hash) em todos os cenários.

[Unreleased]: https://github.com/luanvelloza/SearchPDF/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.11.0...v1.0.0
[0.11.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/luanvelloza/SearchPDF/releases/tag/v0.1.0
