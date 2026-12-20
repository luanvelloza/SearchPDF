<!--
Sync Impact Report
- Version change: 1.0.0 → 2.0.0 → 2.1.0 → 2.2.0 (2026-11-24) → 2.2.1 (2026-11-25)
  → 2.3.0 (2026-12-08) → 2.4.0 (2026-12-14) → 2.5.0 (2026-12-20)
- 2.5.0 (MINOR): o Princípio II ganha a proteção do que fica guardado: dados pessoais
  criptografados com a conta do Windows, texto lido guardado só por escolha da pessoa, e pasta
  própria, apagada ao desinstalar, para o app da Microsoft Store. A justificativa deixa de citar só
  funcionários, porque o programa passa a ser público. Nenhum princípio muda de sentido.
  Follow-up: ADR 0020 (pacote e dados na Store), ADR 0021 (proteção e escolha), specs/014-microsoft-store,
  docs/CLI.md, docs/INSTALACAO.md, docs/ARQUITETURA.md.
- 2.4.0 (MINOR): "Restrições de Arquitetura e Tecnologia" amplia a interface: além do console,
  uma janela opcional (`spdf gui`, aplicativo SearchPDF), segundo cliente do `search`, com as
  mesmas funções, a mesma configuração e o mesmo cache; opções do console em inglês, textos da
  janela em português. A lista de subcomandos é atualizada (`find`, `config` e `ocr` já existem).
  O Princípio II ganha a regra dos dados da janela (perfil local, fora da configuração, apagáveis
  pela própria janela). Nenhum princípio muda de sentido.
  Follow-up: ADR 0019 (janela com pywebview), docs/ARQUITETURA.md (`gui` como segundo cliente),
  specs/013-gui (plan.md: Constitution Check e Complexity Tracking).
- 2.3.0 (MINOR): "Restrições de Arquitetura e Tecnologia" troca a instalação via `pip` pelo
  registro de versões com hashes (`uv.lock`), pela atualização deliberada e pela conferência de
  uma dependência nova (nome, autor, origem, licença). A regra de licença ganha o alcance: vale
  para o que é distribuído com o spdf; ferramentas que não vão no pacote podem ter copyleft
  fraco, e copyleft forte continua proibido também nelas. Nenhum princípio muda.
  Follow-up: CONTRIBUTING.md (seção "Dependências"), ADR 0017 (dependências travadas), 005.
- 2.2.1 (PATCH): esclarece a regra de licença. Copyleft fraco por arquivo (MPL-2.0) é aceito
  apenas em dependências indiretas e não modificadas (ex.: certifi e tqdm, trazidos pelo extra
  rapidocr). Copyleft forte continua proibido. Follow-up: Constitution Check da 002.
- 2.2.0 (MINOR): "Fluxo de Desenvolvimento" ganha as regras de commits (Conventional Commits em
  inglês) e de versionamento do programa (SemVer, tag e CHANGELOG). Follow-up: CONTRIBUTING.md,
  CHANGELOG.md, research R15 da 001.
- Bump rationale: 2.0.0 é MAJOR, porque o Princípio V foi redefinido de forma incompatível:
  arquivos só na nuvem deixam de ser proibidos de baixar e passam a ser baixados por padrão.
  2.1.0 é MINOR, porque inclui a regra de licença (MIT e dependências compatíveis) em
  "Restrições de Arquitetura e Tecnologia".
- Modified principles:
  I. Entrada Somente Leitura: esclarecido que o download feito pelo OneDrive não conta
     como alteração (conteúdo idêntico)
  V. Windows em Primeiro Lugar: arquivos só na nuvem são baixados por padrão, com aviso;
     `--skip-cloud` para pular
- Added sections: nenhuma
- Removed sections: nenhuma
- Templates: nenhum template alterado
- Follow-up: spec 001 (FR-011), docs/CLI.md, docs/ROADMAP.md (004 incorporada à 001), ADR 0008
- Nota: os títulos de seção do template (Core Principles, Governance) foram mantidos em inglês
  para compatibilidade com o Spec Kit; o conteúdo está em português.
-->

# spdf Constitution

## Core Principles

### I. Entrada Somente Leitura (INEGOCIÁVEL)

A pasta de entrada e tudo o que está dentro dela são **somente leitura**.

- Nenhum PDF de origem PODE ser alterado, renomeado, movido ou apagado.
- Nenhum arquivo ou pasta PODE ser criado dentro da pasta de entrada, nem mesmo temporário.
- A pasta de saída NÃO PODE estar dentro da pasta de entrada. Se estiver, a execução DEVE ser
  recusada antes de qualquer processamento, com uma mensagem que explique o motivo.
- Todo PDF gerado DEVE ser um documento novo; os originais são abertos apenas para leitura.
- O download de um arquivo só na nuvem, feito pelo próprio OneDrive quando o arquivo é lido,
  NÃO é considerado alteração: o conteúdo permanece idêntico. Muda apenas o estado de
  disponibilidade local do arquivo (ver Princípio V).

**Justificativa:** os PDFs são documentos de RH que podem servir de prova em processos
trabalhistas. Qualquer alteração, mesmo acidental, compromete a confiança no arquivo.

### II. Processamento 100% Local

Todo o processamento DEVE acontecer na máquina do usuário.

- Nenhum conteúdo de PDF, termo buscado ou resultado PODE ser enviado a serviço externo
  (incluindo OCR em nuvem).
- Caches e arquivos auxiliares DEVEM ficar no perfil do usuário (ex.: `%LOCALAPPDATA%\spdf`),
  nunca dentro da pasta de entrada, e DEVEM poder ser apagados por um comando do próprio programa.
- Os dados da janela (histórico de pastas e termos, preferências só da janela, registros técnicos)
  seguem a mesma regra: DEVEM ficar no perfil local (ex.: `%LOCALAPPDATA%\spdf\janela`), fora da
  configuração e de pastas sincronizadas, e DEVEM poder ser apagados pela própria janela.
- Dados pessoais guardados (texto lido das páginas, caminhos dos PDFs ligados a ele, histórico de
  pastas e termos) DEVEM ficar criptografados com a proteção da conta do Windows. Se não for possível
  proteger, NÃO PODEM ser gravados. Registros técnicos ficam legíveis, com limite e apagáveis, e NÃO
  PODEM conter o texto das páginas.
- Guardar o texto lido das páginas DEVE ser uma escolha da pessoa. Sem resposta, ele não é guardado.
- O app da Microsoft Store DEVE guardar os dados numa pasta só dele, apagada ao desinstalar.

**Justificativa:** os documentos contêm dados pessoais, muitas vezes de terceiros (LGPD).

### III. Nada se Perde em Silêncio

Todo resultado e toda falha DEVEM ser visíveis ao usuário.

- A falha em um arquivo (corrompido, protegido por senha, ilegível) NÃO PODE interromper o lote:
  o arquivo é pulado e DEVE aparecer no resumo e no relatório.
- Arquivos não verificados por qualquer motivo (ex.: falha no download do OneDrive, ou pulados
  com `--skip-cloud`) DEVEM ser listados.
- Resultados aproximados DEVEM ser identificados como tal e separados dos exatos.
- O código de saída do programa DEVE distinguir "encontrou", "não encontrou", "erro de uso" e
  "encontrou com falhas".

**Justificativa:** o usuário toma decisões (ex.: "este funcionário não aparece em março") com base
no resultado. Uma omissão silenciosa é pior do que um erro visível.

### IV. Núcleo Enxuto, OCR Opcional

O uso principal (PDFs com camada de texto) DEVE funcionar sem nenhum programa externo instalado.

- OCR é um complemento **desligado por padrão** e ativado explicitamente pelo usuário.
- Motores de OCR DEVEM ser plugáveis; a ausência de um motor DEVE gerar uma mensagem clara
  apenas quando o OCR for solicitado.

**Justificativa:** a maior parte dos documentos é gerada por sistema e não precisa de OCR; o
programa não deve exigir instalações pesadas para o caso comum.

### V. Windows em Primeiro Lugar

O Windows é a plataforma principal e seus problemas conhecidos DEVEM ser tratados desde o início:

- caminhos com mais de 260 caracteres;
- caminhos digitados com barra final entre aspas (`"D:\RH\"`);
- comparação de caminhos sem diferenciar maiúsculas e minúsculas;
- arquivos do OneDrive que estão só na nuvem DEVEM ser baixados e verificados por padrão. Antes
  de começar, o programa DEVE informar quantos arquivos e quantos bytes serão baixados. A opção
  `--skip-cloud` DEVE permitir pulá-los, e nesse caso eles são listados como não verificados.
  Falha no download (ex.: sem internet) torna o arquivo "não verificado" (Princípio III).

**Justificativa:** o ambiente real de uso é Windows com pastas locais e sincronizadas pelo OneDrive.
Uma busca que ignora arquivos por estarem na nuvem daria um resultado incompleto por padrão; o
custo de download e espaço em disco é aceito, desde que fique visível.

### VI. Arquitetura e Integridade Verificadas por Teste

Regras importantes DEVEM ser verificadas automaticamente (fitness functions), não só documentadas:

- Um teste DEVE garantir que o hash de todos os arquivos de entrada é idêntico antes e depois de
  cada execução, e que nada foi criado dentro da entrada.
- As regras de dependência entre os módulos do pipeline (ver `docs/ARQUITETURA.md`) DEVEM ser
  verificadas por teste automatizado. Filtros do pipeline NÃO PODEM importar uns aos outros.
- Uma funcionalidade só é considerada pronta com esses testes passando.

**Justificativa:** o Princípio I é inegociável demais para depender só de revisão manual.

### VII. Simplicidade Incremental

- O desenvolvimento DEVE avançar em funcionalidades pequenas e utilizáveis isoladamente,
  seguindo `docs/ROADMAP.md`.
- Otimizações e infraestrutura (ex.: índice de busca) só DEVEM ser adicionadas quando uma medição
  real justificar.
- Padrões de abstração (ex.: ports & adapters) só DEVEM ser usados onde existe variação real
  (ex.: motores de OCR).

**Justificativa:** o projeto é pequeno; cerimônia em excesso custa mais do que entrega.

## Restrições de Arquitetura e Tecnologia

- **Linguagem:** Python. Dependências com versões exatas e hashes no registro (`uv.lock`),
  instaladas no `.venv` a partir dele; atualização deliberada, validada pelos testes e pela
  verificação de vulnerabilidades; dependência nova só depois de conferidos nome, autor, origem
  e licença. Ver `docs/adr/0017`.
- **Estilo arquitetural:** pipeline (pipes and filters) em um único programa, conforme
  `docs/ARQUITETURA.md` e `docs/adr/0001`. Mudanças de estilo exigem um novo ADR.
- **Interface:** aplicação de console com subcomandos (`spdf extract`, `find`, `config`, `ocr`)
  e, como componente opcional (Princípio IV), uma janela (`spdf gui`, aplicativo SearchPDF) para
  quem não usa o terminal. A janela é um segundo cliente do `search`, ao lado do console: usa as
  mesmas funções, a mesma configuração e o mesmo cache, sem regras de busca próprias, e com as
  mesmas escolhas DEVE dar o mesmo resultado. Todas as opções do console são em inglês; os textos
  da janela são em português.
- **Decisões arquiteturais** DEVEM ser registradas como ADR em `docs/adr/`.
- **Licença:** o projeto é open source sob **MIT**. Toda dependência, obrigatória ou opcional,
  DEVE ter licença compatível com MIT (ex.: MIT, BSD, Apache-2.0). Dependências copyleft
  (GPL, AGPL) NÃO PODEM ser adotadas. Copyleft **fraco por arquivo** (ex.: MPL-2.0) é aceito
  apenas em dependências **indiretas e não modificadas**. A regra vale para o que é distribuído
  com o spdf: as dependências do programa e dos extras e tudo o que for copiado para dentro do
  pacote (ex.: o executável-base do empacotador). Ferramentas usadas só no desenvolvimento, nos
  testes, na verificação ou na geração do pacote, e que não vão nele, podem ter copyleft fraco
  (LGPL, MPL). Copyleft forte (GPL, AGPL) continua proibido também nelas. Ver `docs/adr/0009`.

## Fluxo de Desenvolvimento

- Cada funcionalidade segue o ciclo do Spec Kit: `/speckit-specify` → `/speckit-clarify`
  (quando houver ambiguidade) → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`.
- O resumo de cada funcionalidade futura fica em `docs/ROADMAP.md` e serve de entrada para o
  `/speckit-specify` quando chegar a vez dela.
- Todo `/speckit-plan` DEVE conferir a conformidade com esta constituição (Constitution Check).
- A documentação de referência (`docs/CLI.md`, `docs/ARQUITETURA.md`) DEVE ser atualizada na mesma
  funcionalidade que altera o comportamento descrito nela.
- **Commits** DEVEM seguir o padrão Conventional Commits, **inteiramente em inglês**:
  `type(scope): description`. Mudanças que quebram compatibilidade levam `!` ou um rodapé
  `BREAKING CHANGE:`. Detalhes em `CONTRIBUTING.md`.
- **Versão do programa** DEVE seguir SemVer (`MAJOR.MINOR.PATCH`), definida num único lugar no
  código. Cada versão publicada recebe uma tag `vX.Y.Z` e uma entrada em `CHANGELOG.md`.
  Antes da `1.0.0`, cada funcionalidade do roadmap incrementa o MINOR. A partir da `1.0.0`,
  quebra de compatibilidade (MAJOR) é qualquer mudança incompatível no que o usuário usa:
  subcomandos, opções, códigos de saída, layout da pasta de resultado e colunas do relatório.

## Governance

- Esta constituição prevalece sobre qualquer outra prática ou documento do projeto.
- Alterações são feitas via `/speckit-constitution`, com versionamento semântico:
  - **MAJOR:** remoção ou redefinição incompatível de um princípio;
  - **MINOR:** novo princípio ou seção, ou ampliação relevante de uma orientação;
  - **PATCH:** esclarecimentos e ajustes de redação.
- Qualquer complexidade que contrarie o Princípio VII DEVE ser justificada no plano da
  funcionalidade (seção de rastreamento de complexidade).
- A conformidade é verificada no `/speckit-plan` e no `/speckit-analyze`.

**Version**: 2.5.0 | **Ratified**: 2026-11-24 | **Last Amended**: 2026-12-20
