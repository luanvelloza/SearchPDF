# Research: Comando `spdf ocr` (motores, cache e preenchimento do cache)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-07

Não havia itens `NEEDS CLARIFICATION` no contexto técnico. As decisões abaixo resolvem o "como"
dos requisitos e foram tomadas lendo o código atual (`extraction/ocr/cache.py`,
`extraction/ocr/context.py`, `extraction/pdf_text.py`, `search/pipeline_common.py`,
`search/worker.py`, `search/ocr_admin.py`, `cli/app.py`).

## R1. Um pipeline próprio para o `fill`

**Decisão:** `search/fill_pipeline.py` com `run_fill(options) -> FillReport`, em quatro etapas:

```
descoberta -> levantamento (paralelo, sem OCR) -> conferência do teto -> amostra (paralelo)
           -> [--dry-run: para aqui] -> preenchimento (paralelo) -> teto do cache -> resumo
```

Reaproveita do `pipeline_common`: `open_log`, `files_to_process` (descoberta, OneDrive,
`--skip-cloud`), `ocr_settings` (motor pronto, trava da pasta do cache, `initialize`),
`run_tasks` (um PDF por tarefa, janela limitada) e `enforce_cache_limit`.

**Por quê:** é mais uma composição de filtros no `search` (ARQUITETURA §6), como o `find` e o
`extract --from-csv`. Nenhum filtro novo; nenhuma decisão arquitetural nova.

**Alternativas:** usar o `find` com um termo impossível (o truque de hoje): faria o OCR, mas sem
estimativa, sem amostra e com um resumo que fala de "páginas encontradas"; rejeitado.

## R2. Levantamento sem motor e sem OCR

**Decisão:** uma função de worker `survey_file(pdf_file, settings) -> SurveyResult` abre o PDF
(somente leitura), lê a camada de texto de cada página e decide se ela precisa de OCR com **a
mesma regra** do `OcrContext.needs_ocr` (menos de `min_chars` caracteres; com `force`, ≥ 80%
imagem). Essa regra sai do método e vira a função `needs_ocr(page, layer_text, settings)` em
`extraction/ocr/context.py`, usada pelos dois (o `OcrContext` continua igual por fora).

Para saber o que já está guardado, uma consulta por PDF: `OcrCache.stored_pages(pdf_file,
engine, dpi, rotate) -> set[int]` (mesma validade do `get`: caminho, tamanho, data, motor, DPI,
orientação), **sem** atualizar o `last_used`.

Com `--no-cache`, as páginas guardadas entram como "a refazer" (contadas à parte).

**Por quê:** o levantamento não carrega o motor (o RapidOCR leva segundos para carregar os
modelos em cada processo) e custa o mesmo que um `find` sem OCR mais uma consulta por PDF. É o
que garante o SC-002: um segundo `fill` é só o levantamento.

**Alternativas:** decidir durante o próprio OCR (como o `extract`): impediria a estimativa de
volume e de tempo antes de começar (FR-015, FR-013b); rejeitado.

## R3. O preenchimento usa o mesmo leitor do `extract`

**Decisão:** uma função de worker `fill_file(task, settings) -> FillFileResult` recebe o PDF e as
páginas a ler (do levantamento) e usa `iter_listed_pages(pdf_file, pages, forced={n: context})`
(da 010) com um `OcrContext` do motor escolhido. O `OcrContext.page_texts(..., always=True)` faz
o OCR, guarda o texto e conta falhas exatamente como no `extract`.

- O `OcrContext` consulta o cache antes do OCR: se outra execução guardou a página no meio do
  caminho, ela conta como "já guardada" (nada é feito duas vezes).
- Com `--no-cache` (`use_cache=False`), o OCR é refeito e o `put` substitui o texto.
- Falha no OCR de uma página: nada é guardado (a próxima execução tenta de novo).

**Por quê:** FR-012 pede o texto "exatamente como o `extract` e o `find` guardariam": usar o
mesmo `OcrContext` (orientação, DPI, chave do cache) garante isso sem código paralelo.

## R4. Estimativa do volume

**Decisão:** volume estimado = páginas a ler × bytes médios por página × fator do arquivo.

- **Bytes médios por página:** a média do motor escolhido no cache (`AVG(bytes) WHERE engine=?`)
  quando houver pelo menos 50 páginas dele; senão, um padrão por página medido na implementação
  com a massa de teste e os dois motores (`DEFAULT_PAGE_BYTES`, ordem de 2 KB).
- **Fator do arquivo:** espaço do arquivo ÷ soma dos textos (índice e páginas do SQLite), do
  próprio cache quando ele tiver pelo menos 50 páginas; senão, um padrão medido
  (`DEFAULT_FILE_FACTOR`, ordem de 1,5).

**Por quê:** a amostra (R6) vem depois da conferência do teto (FR-013b), então a estimativa de
volume não pode depender dela. A média do próprio cache é a melhor referência disponível.

## R5. Conferência do teto: 90% do teto

**Decisão:**
- **Recusa** (código 2) se o volume estimado do `fill` passar de **90% do teto**. O descarte
  automático (`enforce_limit`) leva o cache a 90% do teto (`TARGET_RATIO`); um `fill` maior que
  isso apagaria as próprias páginas mais antigas no fim. A mensagem mostra a estimativa e o teto e
  explica que o cache se mantém em até 90% dele.
- **Aviso** (segue) se o uso atual + o volume estimado passar de 90% do teto: "cerca de X de
  texto antigo (usado há mais tempo) vai sair", X = uso + estimativa − 90% do teto.
- O descarte continua só no fim da execução (como hoje). Durante um `fill` longo, o arquivo pode
  passar do teto temporariamente (no máximo uso atual + estimativa, que é ≤ 1,9 × teto); no fim,
  sai o que foi usado há mais tempo, e o texto deste `fill` é o mais recente.
- No fim, se o descarte tirou páginas **deste** `fill` (a estimativa ficou abaixo do real), o
  resumo avisa quantas.

**Por quê:** a spec diz "passar do teto"; 90% é o teto que o cache de fato mantém depois do
descarte. A spec foi ajustada para dizer isso (FR-015, US1 cenário 8).

**Alternativas:** descartar durante o `fill` (a cada N PDFs): mais complexo e sem ganho, já que o
texto novo é sempre o mais recente; rejeitado.

## R6. Amostra de tempo

**Decisão:**
- **Tamanho:** `min(páginas a ler, 2 × processos, 16)` páginas, as primeiras da lista do
  levantamento, espalhadas por PDFs diferentes quando possível (uma tarefa por PDF).
- **Execução:** as mesmas tarefas `fill_file` do preenchimento, pelo mesmo `run_tasks`. Cada
  worker mede o tempo do OCR de cada página (`time.perf_counter`, sem contar a abertura do PDF
  nem o carregamento do motor) e devolve em `FillFileResult.ocr_seconds`.
- **Estimativa:** tempo médio por página × páginas restantes ÷ processos em uso. Mostrada como
  "cerca de N min" / "cerca de N h M min" ("menos de 1 min" abaixo disso), com a velocidade
  medida ("amostra de 10 páginas: 2,7 s por página").
- **Guardada:** o texto da amostra fica no cache (é o mesmo `fill_file`) e essas páginas contam
  como feitas; o preenchimento recebe só as restantes. No `--dry-run`, a execução para depois da
  amostra.
- **Limite de 1 minuto (SC-005a):** com no máximo 16 páginas e 2 por processo, mesmo o RapidOCR
  com orientação automática (até 4 leituras na primeira página) fica abaixo de 1 minuto.

**Por quê:** medir só o OCR evita que o início dos processos e o carregamento dos modelos inflem
a estimativa; dividir pelos processos é otimista (o OCR do Windows não escala de forma linear),
por isso o "cerca de" e a barra de progresso com a velocidade real depois.

**Alternativas:** tempo de parede da amostra inteira (inclui o início do pool e o carregamento de
modelos; superestima muito em amostras pequenas); velocidade fixa por motor (erra de máquina para
máquina, rejeitada na clarificação).

## R7. Progresso e mensagens

**Decisão:**
- **Levantamento:** a barra de hoje, por PDF ("Verificando PDFs").
- **Antes de começar:** as linhas da estimativa (páginas, volume, teto, texto antigo que sai,
  tempo).
- **Preenchimento:** uma barra **por página** ("Passando o OCR", `MofN` páginas, tempo restante
  do Rich), avançando a cada PDF terminado pelo número de páginas lidas. Com `-v`, uma linha por
  PDF; com `-q`, nada além dos erros e do resumo mínimo, como no `extract`.
- **Resumo:** contract [cli-ocr.md](contracts/cli-ocr.md).

**Por quê:** a barra por página dá o tempo restante certo mesmo com PDFs de tamanhos muito
diferentes; avançar por PDF evita uma fila entre processos só para o progresso.

## R8. Ctrl+C

**Decisão:** o mesmo tratamento do `process_all`: os workers ignoram o Ctrl+C, o processo
principal para de distribuir tarefas e espera as que estão em andamento (cada PDF termina). Cada
`put` grava na hora (autocommit), então nada do que passou pelo OCR se perde. Os PDFs não
processados entram como interrompidos; código 3. Interrompido no levantamento ou na amostra, o
resumo mostra o que houve até ali.

## R9. `spdf ocr`: uso por motor

**Decisão:** `OcrCache.stats()` passa a trazer, além do total, uma `EngineUsage` por motor com
texto guardado: `SELECT engine, COUNT(*), SUM(bytes) GROUP BY engine`. O espaço de cada motor é a
soma dos textos dele × (espaço do arquivo ÷ soma de todos os textos), mostrado com "≈". Os motores
aparecem mesmo que não estejam instalados (FR-004). O resto da saída e o código de saída são os
do `check-ocr`.

## R10. `ocr clear --ocr-engine`

**Decisão:**
- **Nomes aceitos:** os motores instalados (`installed_engine_names`, prontos ou não) e os que
  têm texto no cache. Outro nome: código 2 com a lista, nada apagado.
- **Apagar:** `DELETE FROM ocr_text WHERE engine=?`, depois a compactação que o descarte já usa
  (`wal_checkpoint(TRUNCATE)` + `VACUUM`). Espaço liberado = antes − depois. O motor não precisa
  estar instalado nem pronto (FR-009).
- **Nada do motor:** "Nenhum texto guardado do motor X" (código 0). Se o arquivo ainda tiver
  espaço livre por compactar (`PRAGMA freelist_count` > 0), compacta assim mesmo.
- **Cache em uso** (outro `spdf` rodando): espera até 30 s (`busy_timeout` de hoje). Se a
  compactação ainda não conseguir, as páginas já foram apagadas: a mensagem diz isso e que o
  espaço volta ao rodar o comando de novo depois (código 1).

## R11. `ocr clear` sem opção

**Decisão:** o comportamento do `clear-cache`: apaga os arquivos do cache e informa o espaço
liberado. **Novo:** no Windows, um arquivo aberto por outro processo não pode ser apagado (o
`clear-cache` de hoje terminaria com erro). Nesse caso, o `ocr clear` apaga todas as linhas e
compacta (como o R10, para todos os motores); se nem isso for possível, mensagem e código 1. Assim
o Edge Case "`ocr clear` durante um `fill`" funciona: o `fill` segue e volta a guardar.

## R12. CLI

**Decisão:**
- **Grupo novo** `cli/ocr_cmd.py` (`ocr_app`, no padrão do `config_cmd.py`): o callback
  `invoke_without_command=True` mostra a situação (`spdf ocr`); subcomandos `clear` e `fill`. Sem
  atalho de uma letra (como o `config`).
- **Saem** os comandos `check-ocr` e `clear-cache` do `app.py`, sem apelidos; o `--help`
  principal lista `extract`, `find`, `config` e `ocr`. As mensagens que citavam os nomes antigos
  (`options.py`, `config_admin.py`, docstrings) passam a citar os novos.
- **Validações comuns** (`_usage_error`, pasta de entrada, `--log`, `--workers`, `-q`/`-v`) saem
  do `app.py` para `cli/common.py`, usadas pelo `extract`, pelo `find` e pelo `fill`.
- **Opções recusadas no `fill`** (FR-011): o comando usa uma classe Click própria que, quando a
  opção desconhecida é uma de termo, busca ou saída (`-t`, `-o`, `--fuzzy`, `--exact`, `--regex`,
  `--per-page`, `--csv`, `--from-csv`, `--no-ocr`, `--ocr`...), troca o "No such option" pela
  explicação: "o `fill` só passa o OCR e guarda o texto; ele não procura termos nem gera
  arquivos" (código 2). Para o `--ocr`, a mensagem diz que o OCR já é sempre ligado no `fill`.

## R13. Configuração e opções

**Decisão:** o `fill` monta um `ExtractRequest(ocr=True, engine=..., dpi=..., ...)` e usa o
`effective_extract_settings` de hoje (linha de comando > `config.toml` > padrão; motor da
configuração com as mesmas dicas). `ocr.enabled` não importa (o OCR é sempre ligado).
`FillOptions` (em `shared`) tem os mesmos nomes de campo do `ExtractOptions` para o que é comum
(origem, OCR, execução, `dry_run`), para usar o `pipeline_common` sem adaptação; um teste confere,
como já é feito com o `FindOptions`.

## R14. Documentação, ADR e versão

**Decisão:**
- **ADR 0014** "Comando `spdf ocr` agrupa os utilitários do OCR": o grupo, a saída dos nomes
  antigos sem apelidos, o `fill` com levantamento e amostra. As ADRs 0006, 0010, 0011 e 0012
  ganham uma linha "Atualização (0.8.0)" apontando para a 0014, sem reescrever a decisão da época.
- `docs/CLI.md` (seção `spdf ocr` no lugar de `check-ocr`/`clear-cache`, tabela de comandos,
  referências), `README.md`, `docs/ARQUITETURA.md` (§6: linha do `fill`; §3: funções novas do
  cache), `docs/ROADMAP.md`, `CHANGELOG.md`.
- **Versão:** `0.8.0`.

## R15. Estratégia de testes

- **Unidade (`extraction`):** `needs_ocr` como função (mesmos casos do método); `stored_pages`
  (validade, sem tocar `last_used`); uso por motor; apagar um motor (os outros intactos, arquivo
  menor); `ocr clear` com o arquivo aberto (cai na limpeza por linhas).
- **Unidade (`search`):** `survey_file` (páginas com e sem texto, `--ocr-force`, guardadas,
  `--no-cache`); `fill_file` com o motor falso contando chamadas (só as páginas pedidas; falha não
  guardada; cache consultado antes); amostra (tamanho, páginas contadas como feitas, não refeitas);
  estimativa de volume e conferência do teto (recusa, aviso, sem aviso); estimativa de tempo e
  formatação; `run_fill` com o motor falso (resumo, códigos, `--dry-run`, Ctrl+C, segunda
  execução sem OCR).
- **Unidade (`cli`/`shared`):** `FillOptions` com os mesmos campos do `ExtractOptions`; opções
  recusadas com a explicação; `--help` principal com os quatro comandos.
- **Integração** (`python -m spdf`): `spdf ocr`, `ocr clear`, `ocr clear --ocr-engine` (com cache
  preparado à mão), `check-ocr`/`clear-cache` inexistentes; `ocr fill` com o motor do Windows
  (`needs_windows_ocr`): preenche, `find --ocr` depois não faz OCR (SC-001), segunda execução sem
  OCR (SC-002), `--dry-run`, integridade da entrada (SC-005).
- **Benchmark:** segunda execução do `fill` (só levantamento) ≤ 2 × `find` sem OCR na mesma massa
  (SC-002).
