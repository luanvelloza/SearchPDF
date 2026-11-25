# Feature Specification: Extrair páginas por termo (`spdf extract`)

**Feature Branch**: `001-extract-pages` *(sem branch git; a funcionalidade ativa fica em `.specify/feature.json`)*

**Created**: 2026-11-24

**Status**: Draft

**Input**: User description: "MVP do spdf: aplicativo de console que, a partir de uma pasta de entrada, procura recursivamente em todos os PDFs as páginas que contêm um termo (nome, CPF, matrícula, qualquer texto) e gera, para cada PDF de origem com ocorrências, um novo PDF contendo só essas páginas. Sem OCR. A pasta de entrada é somente leitura. Inclui simulação (--dry-run), relatório CSV, busca não recursiva, filtros de caminho, busca exata/regex e formato alternativo de saída (--per-page)."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/CLI.md` (comandos), `docs/ARQUITETURA.md`, `docs/ROADMAP.md`.

## Clarifications

### Session 2026-11-24

- Q: `--target` deve aceitar mais de um termo na mesma execução? → A: Não no MVP; um termo por
  execução. Vários termos ficam no roadmap.
- Q: Os nomes gerados para o usuário ficam em português ou inglês? → A: Português
  (`relatorio.csv`, colunas, subpastas do resultado). As opções do console continuam em inglês.
- Q: Nome final do comando: `spdf` ou `pspdf`? → A: `spdf`.
- Q: Arquivos do OneDrive que estão só na nuvem devem ser baixados por padrão? → A: Sim. Baixar
  e verificar por padrão, com aviso de quantidade e tamanho; `--skip-cloud` pula. (Constituição
  2.0.0, ADR 0008.)
- Q: Como organizar a pasta de resultado? → A: Uma pasta só, sem espelhar subpastas. Cada PDF se
  chama `<nome original>-<termo>.pdf`; nomes repetidos recebem ` (2)`, ` (3)`, como no Windows.
  A opção `--flat` deixa de existir.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Extrair as páginas de um funcionário de todo o arquivo (Priority: P1)

O analista de RH recebe um processo de um funcionário e precisa reunir todas as páginas em que
ele aparece: folhas de pagamento, recibos de ponto, vale-transporte etc. Esses documentos estão
espalhados em milhares de PDFs, organizados em pastas por ano, mês e tipo. Hoje ele abre PDF por
PDF e separa as páginas manualmente. Com um único comando, ele informa o termo e a pasta do
arquivo e recebe, numa pasta de resultado, um PDF novo para cada PDF de origem que contém o
termo, com apenas as páginas relevantes.

**Why this priority**: é o problema central. Sozinha, esta história já substitui o processo
manual para todos os documentos que têm camada de texto.

**Independent Test**: montar uma pasta de teste com subpastas em vários níveis e PDFs com
texto, alguns contendo o termo em páginas conhecidas; executar o comando e verificar que a
pasta de resultado contém exatamente as páginas esperadas, na estrutura esperada, e que a pasta
de entrada continua idêntica.

**Acceptance Scenarios**:

1. **Given** a pasta `D:\RH` com subpastas `2025\03-Marco\Folha de Pagamento\` e PDFs com texto,
   em que `folha_lote2.pdf` contém "MARIA JOSÉ" nas páginas 47 e 82, **When** o usuário executa
   `spdf extract --target "Maria Jose" --input "D:\RH" --output "C:\Caso"`, **Then** é criada a
   pasta `C:\Caso\spdf_Maria-Jose_<data-hora>\` contendo, diretamente nela (sem subpastas), um
   `folha_lote2-Maria-Jose.pdf` novo, só com as páginas 47 e 82, nessa ordem.
2. **Given** um PDF cujo texto contém "MARIA  JOSÉ" (maiúsculas, acento, espaço duplo) ou
   "Maria" no fim de uma linha e "José" no início da seguinte, **When** o usuário busca
   `"maria jose"`, **Then** a página é encontrada.
3. **Given** o terminal aberto em `C:\Processos`, **When** o usuário executa
   `spdf extract -t "Maria Jose" -i "D:\RH"` sem `--output`, **Then** o resultado é criado em
   `C:\Processos\spdf_Maria-Jose_<data-hora>\`.
4. **Given** o terminal aberto em `D:\RH`, **When** o usuário executa `spdf extract -t "Maria"`
   sem `--input` nem `--output` (entrada e saída = `D:\RH`), **Then** a execução é recusada
   antes de qualquer processamento, com uma mensagem que explica que a saída não pode ficar
   dentro da entrada e sugere `--output`; nada é criado e o código de saída indica erro de uso.
5. **Given** um termo que não aparece em nenhum PDF, **When** o usuário executa a busca,
   **Then** o programa informa que nada foi encontrado, não cria pasta de resultado e o código
   de saída indica "não encontrado".
6. **Given** qualquer execução, inclusive com falhas, **When** ela termina, **Then** todos os
   arquivos da pasta de entrada estão byte a byte idênticos ao que eram antes e nenhum arquivo
   ou pasta foi criado dentro dela.
7. **Given** uma execução em andamento sobre milhares de PDFs, **When** o processamento avança,
   **Then** o usuário vê o progresso e, ao final, um resumo com PDFs verificados, páginas
   verificadas, páginas encontradas e o caminho da pasta de resultado.
8. **Given** a pasta de entrada sincronizada pelo OneDrive com 37 PDFs só na nuvem, **When** o
   usuário executa a busca, **Then** antes de começar o programa informa que 37 arquivos
   (com o tamanho total) serão baixados, baixa e verifica todos, e o resumo inclui esses
   arquivos. **When** o usuário usa `--skip-cloud`, **Then** nada é baixado e os 37 arquivos
   aparecem como não verificados.
9. **Given** `2025\03-Marco\folha.pdf` e `2025\04-Abril\folha.pdf`, ambos com o termo, **When** o
   usuário busca `"maria jose"`, **Then** a pasta de resultado contém `folha-maria-jose.pdf`
   (origem: março, que vem primeiro na ordem do caminho de origem) e `folha-maria-jose (2).pdf`
   (origem: abril), e o relatório indica a origem de cada um. Repetir a mesma busca produz a
   mesma numeração.

---

### User Story 2 - Conferir antes e rastrear depois (Priority: P2)

Antes de gerar dezenas de arquivos, o analista quer ver onde o termo aparece. Depois de gerar,
ele precisa de um registro de onde veio cada página, para anexar ao processo e para saber quais
arquivos não puderam ser verificados.

**Why this priority**: dá confiança no resultado e rastreabilidade, essenciais num contexto
jurídico. Mas o valor principal (P1) já existe sem isso.

**Independent Test**: executar com `--dry-run` e verificar que nada é criado e que a listagem
bate com as páginas esperadas; executar sem `--dry-run` e conferir o relatório contra os PDFs
gerados.

**Acceptance Scenarios**:

1. **Given** uma pasta com ocorrências do termo, **When** o usuário executa com `--dry-run`,
   **Then** o programa lista cada PDF de origem e as páginas encontradas, não cria nenhum
   arquivo ou pasta, e o código de saída é o mesmo que uma execução real teria.
2. **Given** uma execução real com ocorrências, **When** ela termina, **Then** a pasta de
   resultado contém um relatório CSV com uma linha por página encontrada, informando o caminho
   completo do PDF de origem, o número da página e o arquivo gerado correspondente.
3. **Given** uma execução em que alguns PDFs estão corrompidos ou protegidos por senha,
   **When** ela termina, **Then** esses arquivos aparecem no resumo e no relatório com o motivo,
   e os demais foram processados normalmente.
4. **Given** uma execução com `--no-report`, **When** ela termina, **Then** nenhum relatório é
   gerado e o resumo no console continua sendo exibido.

---

### User Story 3 - Refinar a busca e o formato do resultado (Priority: P3)

Em situações específicas, o analista quer limitar onde procurar (só uma pasta, só um ano,
ignorar backups), controlar como o termo é comparado (literal ou por padrão) e receber um
arquivo por página em vez de um por PDF de origem.

**Why this priority**: são refinamentos; o comportamento padrão (P1) atende a maioria dos casos.

**Independent Test**: cada opção pode ser testada isoladamente contra a mesma pasta de teste,
comparando o resultado com o da execução padrão.

**Acceptance Scenarios**:

1. **Given** uma pasta com PDFs nela e em subpastas, **When** o usuário usa `--no-recursive`,
   **Then** só os PDFs diretamente na pasta de entrada são verificados.
2. **Given** pastas de vários anos, **When** o usuário usa `--include "*2025*"`, **Then** só
   PDFs cujo caminho casa com o padrão são verificados; **When** usa `--exclude "*backup*"`,
   **Then** PDFs cujo caminho casa com o padrão são ignorados. Ambas as opções podem ser
   repetidas e combinadas.
3. **Given** um PDF com "MARIA JOSÉ", **When** o usuário busca `"Maria Jose"` com `--exact`,
   **Then** a página **não** é encontrada; **When** busca `"MARIA JOSÉ"` com `--exact`,
   **Then** é encontrada.
4. **Given** PDFs com CPFs, **When** o usuário busca `"\d{3}\.\d{3}\.\d{3}-\d{2}"` com
   `--regex`, **Then** todas as páginas com um CPF formatado são encontradas.
5. **Given** um PDF de origem `folha_lote2.pdf` com as páginas 12, 47 e 82 encontradas,
   **When** o usuário busca `"maria jose"` com `--per-page`, **Then** são gerados 3 PDFs de uma
   página cada: `folha_lote2-maria-jose-p012.pdf`, `folha_lote2-maria-jose-p047.pdf` e
   `folha_lote2-maria-jose-p082.pdf`.

---

### Edge Cases

- **PDF corrompido ou protegido por senha:** pulado, listado no resumo e no relatório com o
  motivo; o lote continua.
- **Arquivo do OneDrive que está só na nuvem:** é baixado e verificado normalmente (o aviso
  inicial informa quantidade e tamanho). Com `--skip-cloud`, é pulado e listado como "não
  verificado (só na nuvem)".
- **Falha ao baixar do OneDrive** (sem internet, arquivo removido da nuvem): o arquivo é listado
  como "não verificado" com o motivo; o lote continua.
- **Download grande:** os arquivos baixados permanecem no disco depois da execução (comportamento
  do OneDrive); o aviso inicial deixa o volume visível.
- **Páginas sem camada de texto (escaneadas):** não podem ser verificadas nesta funcionalidade;
  a quantidade é informada no resumo, para que o usuário saiba que existe uma parte não coberta.
- **Arquivos com o mesmo nome em pastas diferentes:** geram o mesmo nome de saída; o primeiro na
  ordem do caminho de origem fica com o nome simples e os seguintes recebem ` (2)`, ` (3)`...,
  como o Windows faz. A origem de cada um fica no relatório.
- **Arquivo de destino já existente:** nunca é sobrescrito; o novo recebe sufixo ` (2)`, ` (3)`...
- **Duas execuções no mesmo minuto:** a segunda pasta de resultado recebe sufixo ` (2)`, sem
  sobrescrever a primeira.
- **Nome de saída longo demais** (nome original + termo): o nome original é encurtado para que
  o nome final caiba no limite do sistema de arquivos, mantendo o termo e o sufixo.
- **Busca com `--regex`:** como um padrão não serve como nome de arquivo, o nome usa `regex` no
  lugar do termo (ex.: `folha_lote2-regex.pdf`).
- **Caminho com mais de 260 caracteres** (entrada ou saída): funciona normalmente.
- **Caminho digitado com barra final entre aspas** (`"D:\RH\"`): interpretado corretamente.
- **Saída dentro da entrada**, inclusive com outra grafia (`d:\rh\..\RH\saida`): recusada antes
  de começar.
- **Pasta de entrada inexistente, ou que é um arquivo:** erro de uso, nada é processado.
- **Pasta de entrada sem nenhum PDF:** mensagem informando isso e código "não encontrado".
- **Termo vazio ou só com espaços; regex inválida; `--exact` junto com `--regex`:** erro de uso
  com mensagem explicativa.
- **Extensão em maiúsculas** (`.PDF`): o arquivo é considerado.
- **Termo aparece várias vezes na mesma página:** a página entra uma única vez.
- **Atalhos ou links de pasta:** não são seguidos (evita laços e varreduras fora da entrada).
- **Interrupção pelo usuário (Ctrl+C):** o processamento para; os PDFs já gerados permanecem
  válidos e o resumo indica que a execução foi interrompida.
- **Encerramento abrupto** (computador desligado, janela do terminal fechada, queda de energia):
  nenhum resultado é gravado e nenhum arquivo parcial fica na saída, porque a gravação acontece
  só no fim. A entrada continua intacta. Para obter o resultado, basta executar o comando de
  novo; a execução recomeça do início, sem retomar de onde parou.
- **Falta de espaço ou erro ao gravar na saída:** a falha é informada; a entrada continua intacta.

## Requirements *(mandatory)*

### Functional Requirements

**Comando e argumentos**

- **FR-001**: O sistema DEVE oferecer o subcomando `extract`, com as opções `--target`/`-t`
  (obrigatória), `--input`/`-i` e `--output`/`-o` (opcionais; padrão: pasta atual do terminal).
- **FR-002**: O sistema DEVE oferecer `--version`/`-V` e `--help`/`-h` no nível raiz e
  `--help` em cada subcomando.
- **FR-003**: O sistema DEVE aceitar caminhos digitados com barra final entre aspas e caminhos
  com mais de 260 caracteres.
- **FR-004**: O sistema DEVE aceitar exatamente um termo por execução. Informar `--target` mais
  de uma vez é erro de uso. (Vários termos por execução ficam no `docs/ROADMAP.md`.)

**Proteção da entrada**

- **FR-005**: O sistema NÃO DEVE alterar, mover, renomear ou apagar nenhum arquivo da pasta de
  entrada, nem criar nada dentro dela.
- **FR-006**: O sistema DEVE recusar a execução, antes de qualquer processamento, quando a pasta
  de saída for igual à de entrada ou estiver dentro dela. A comparação considera caminhos
  relativos, diferenças de maiúsculas e minúsculas e componentes como `..`.
- **FR-007**: O sistema DEVE abortar a gravação de qualquer arquivo cujo destino coincida com um
  arquivo de origem (verificação final de segurança).

**Descoberta dos PDFs**

- **FR-008**: O sistema DEVE verificar, por padrão, todos os PDFs da pasta de entrada e de todas
  as suas subpastas, em qualquer profundidade.
- **FR-009**: Com `--no-recursive`/`-n`, o sistema DEVE verificar apenas os PDFs diretamente na
  pasta de entrada.
- **FR-010**: O sistema DEVE aceitar `--include` e `--exclude` com padrões de caminho, repetíveis
  e combináveis.
- **FR-011**: O sistema DEVE, por padrão, baixar e verificar arquivos que estão só na nuvem do
  OneDrive. Antes de iniciar o processamento, DEVE informar quantos arquivos e quantos bytes serão
  baixados. Com `--skip-cloud`, esses arquivos NÃO DEVEM ser baixados e DEVEM ser listados como
  não verificados. Arquivos cujo download falhar DEVEM ser listados como não verificados, com o
  motivo.
- **FR-012**: O sistema NÃO DEVE seguir atalhos ou links de pasta.

**Comparação do termo**

- **FR-013**: Por padrão, a comparação DEVE ignorar diferenças de maiúsculas e minúsculas,
  acentos, espaços repetidos e quebras de linha.
- **FR-014**: Com `--exact`, a comparação DEVE ser literal.
- **FR-015**: Com `--regex`, o termo DEVE ser tratado como expressão regular.
- **FR-016**: `--exact` e `--regex` DEVEM ser mutuamente exclusivos.
- **FR-017**: O sistema DEVE considerar apenas o texto já presente nas páginas (sem OCR) e DEVE
  informar no resumo quantas páginas não tinham texto e por isso não foram verificadas.

**Geração do resultado**

- **FR-018**: Para cada PDF de origem com ocorrências, o sistema DEVE gerar um PDF novo contendo
  apenas as páginas encontradas, na ordem original.
- **FR-019**: O resultado DEVE ser gravado numa subpasta nova `spdf_<termo>_<data-hora>` dentro da
  pasta de saída, com todos os PDFs gerados diretamente nela, **sem subpastas**.
- **FR-020**: Com `--per-page`, o sistema DEVE gerar um PDF por página encontrada, com nome
  `<nome original>-<termo>-p<NNN>.pdf`.
- **FR-021**: O nome de cada PDF gerado DEVE ser `<nome original sem extensão>-<termo>.pdf`, sem
  o caminho da pasta de origem. Quando dois PDFs gerados tiverem o mesmo nome, a numeração DEVE
  seguir a ordem do caminho de origem e ser a mesma em execuções repetidas.
- **FR-022**: O sistema NUNCA DEVE sobrescrever arquivos ou pastas existentes; em caso de
  conflito, DEVE acrescentar um sufixo no padrão do Windows: ` (2)`, ` (3)`...
- **FR-023**: Se nada for encontrado, o sistema NÃO DEVE criar a pasta de resultado.
- **FR-024**: O sistema DEVE gerar, por padrão, um relatório CSV com uma linha por página
  encontrada e uma linha por arquivo não verificado (com o motivo). `--no-report` desativa o
  relatório. Os nomes gerados para o usuário são em **português**: o relatório se chama
  `relatorio.csv`, com colunas em português (ex.: `arquivo_origem`, `pagina`,
  `trecho_encontrado`, `arquivo_gerado`, `situacao`), e a pasta de resultado segue FR-019. As
  opções do console continuam em inglês.
- **FR-025**: Com `--dry-run`, o sistema DEVE listar as ocorrências sem criar nenhum arquivo ou
  pasta.

**Execução e retorno**

- **FR-026**: Uma falha em um arquivo NÃO DEVE interromper o lote.
- **FR-027**: O sistema DEVE exibir progresso durante a execução e um resumo final com: PDFs
  verificados, páginas verificadas, páginas sem texto, páginas encontradas, arquivos baixados do
  OneDrive (quantidade e tamanho), arquivos não verificados (com motivo) e o caminho do resultado.
- **FR-028**: O sistema DEVE oferecer `--quiet`/`-q` (só o resumo), `--verbose`/`-v` (detalhes
  por arquivo), `--log` (log completo em arquivo, fora da entrada) e `--workers`/`-w`
  (quantidade de PDFs processados em paralelo).
- **FR-029**: O código de saída DEVE ser: `0` encontrou e todos os arquivos foram verificados;
  `1` não encontrou e todos os arquivos foram verificados; `2` erro de uso; `3` pelo menos um
  arquivo não pôde ser verificado (com ou sem ocorrências).
- **FR-030**: O nome do comando instalado DEVE ser `spdf`.

### Key Entities *(include if feature involves data)*

- **Documento de origem**: um PDF encontrado na pasta de entrada. Tem caminho, caminho relativo
  à entrada, quantidade de páginas e um estado (verificado, falhou com motivo, só na nuvem).
- **Página**: uma página de um documento de origem. Tem número e o texto já presente nela, que
  pode estar ausente (página escaneada).
- **Ocorrência**: o fato de uma página conter o termo. Liga um documento de origem a um número
  de página e ao trecho encontrado.
- **Documento gerado**: um PDF novo na pasta de resultado, criado a partir de um documento de
  origem (ou de uma página, com `--per-page`), contendo as páginas das ocorrências.
- **Relatório da execução**: o resumo exibido no console e o relatório CSV: contagens,
  ocorrências, documentos gerados e arquivos não verificados.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% das execuções, incluindo as que falham ou são interrompidas, nenhum byte
  da pasta de entrada é alterado e nenhum item é criado dentro dela.
- **SC-002**: 100% das páginas com texto que contêm o termo (conforme a regra de comparação
  escolhida) são incluídas no resultado, e nenhuma página sem o termo é incluída.
- **SC-003**: 100% dos arquivos que não puderam ser verificados aparecem no resumo e no relatório,
  com o motivo.
- **SC-004**: Reunir as páginas de um funcionário em todo o arquivo exige um único comando e
  nenhuma interação durante o processamento, contra horas de trabalho manual hoje.
- **SC-005**: Um arquivo de cerca de 10 mil PDFs com texto (cerca de 1 milhão de páginas) é
  processado por completo em até 30 minutos num computador de escritório comum.
- **SC-006**: Para 100% das páginas extraídas, o usuário identifica a origem (pasta, arquivo e
  página) pelo relatório, sem abrir os PDFs originais.
- **SC-007**: Execuções com erro de uso terminam em até 2 segundos, com uma mensagem que diz o que
  corrigir, sem criar nada.

## Assumptions

- O uso é individual, numa máquina Windows 10/11, com as pastas em disco local ou sincronizadas
  pelo OneDrive.
- A maioria dos documentos tem camada de texto. Páginas escaneadas ficam para a funcionalidade
  de OCR (002); aqui elas são apenas contadas.
- Busca aproximada (tolerante a erros de digitação/OCR), modo só-pesquisa (`find`), índice e
  empacotamento para instalação estão **fora do escopo** (ver `docs/ROADMAP.md`).
- O usuário aceita que, por padrão, arquivos só na nuvem sejam baixados e permaneçam no disco.
- O termo usado no nome da pasta de resultado é convertido para caracteres válidos em nomes de
  arquivo e encurtado se for longo demais.
- A data-hora no nome da pasta de resultado tem precisão de minutos (`AAAA-MM-DD_HHMM`).
- Há espaço em disco suficiente na saída; se não houver, a falha é informada.
- A meta de tempo (SC-005) é uma estimativa inicial e deve ser confirmada com medição no
  planejamento técnico.
