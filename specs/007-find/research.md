# Research: Modo pesquisa (`spdf find`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-04

Sondagens executadas em 2026-12-04 no `.venv` do projeto (Windows 11, Python 3.14.2, Rich 15.0.0).

---

## R1. Pipeline próprio, reaproveitando os filtros

**Decisão:** novo `search/find_pipeline.py` com `run_find(options)`. Ele reaproveita, sem mudar as regras:
- **Descoberta:** a mesma de hoje, com a mesma lógica do OneDrive.
- **Processamento:** o worker (`process_file`), com extração, OCR e comparação exata e aproximada.
- **Configuração do OCR:** o mesmo preparo do `extract` (`_ocr_settings`) e o mesmo teto do cache.
- **Acumulação:** o mesmo `RunAccumulator`, que produz um `RunReport`.

Só muda o **consumidor final**: no lugar de exportar PDFs e gravar o `relatorio.csv`, o `find` mostra a tabela e, se pedido, grava a lista. É a ARQUITETURA §6 ("um pipeline por subcomando").

**Como compartilhar:** as funções auxiliares do `extract_pipeline.py` que os dois usam (abrir o log, processar os arquivos em paralelo, preparar o OCR, aplicar o teto do cache, regras do fuzzy) vão para `search/pipeline_common.py`. Os dois pipelines importam de lá.

**Justificativa:** o SC-001 exige que o `find` encontre **exatamente** as mesmas páginas que o `extract`. A forma mais segura é usar o mesmo código, não uma cópia.

**Alternativas:**
- Implementar o `find` como `extract --dry-run` com outra saída: misturaria opções de saída de PDF que o `find` não tem (ADR 0006 rejeitou "modo por flag").
- Copiar o pipeline: as duas versões divergiriam com o tempo.

## R2. Opções do `find`: um contrato próprio

**Decisão:** novo `FindOptions` em `shared/contracts.py`.
- **Campos em comum com o `ExtractOptions`:** termo, entrada, modo, filtros, nuvem, workers, verbosidade, log, todos os campos de OCR e de fuzzy, e os avisos de configuração. Os nomes são **os mesmos**, para que as funções de `pipeline_common.py` aceitem os dois sem conversão.
- **Campos próprios:** `csv_path: Path | None` e `files_only: bool`.
- **Campos que ficam de fora:** saída, `per_page`, relatório e `dry_run`.

**Justificativa:** o `ExtractOptions` exige pasta de saída e data de início, que o `find` não tem. Forçar valores falsos esconderia erros.

**Alternativa:** uma classe base comum aos dois. Rejeitada porque o `ExtractOptions` tem campos obrigatórios no meio, e reordená-los quebraria quem constrói o objeto por posição. A duplicação de declaração é pequena e fica coberta por um teste que compara os campos em comum.

## R3. "Só arquivos" sem ler a página seguinte

**Problema:** o leitor de páginas (`iter_page_texts`) entrega os textos um a um, e o worker só sabe que uma página terminou quando chega a seguinte. Com o OCR ligado, a página seguinte já teria sido **renderizada e passada pelo OCR** antes de o worker perceber que a anterior tinha o termo. Isso contraria a US4, cenário 2 ("as páginas seguintes não são lidas nem passam pelo OCR").

**Decisão:** o filtro de extração ganha `iter_page_groups(pdf_file, ocr)`, que entrega **uma lista de textos por página**: a camada e, se houver, o texto do OCR. O `iter_page_texts` atual passa a ser um envoltório dele, então nada muda para quem já o usa.
- **Worker:** passa a iterar por página e ganha `first_only: bool`. Com ele, sai do laço logo após a primeira página encontrada, exata ou aproximada (FR-019). O gerador é fechado explicitamente (`contextlib.closing`), o que fecha o PDF na hora.

**Justificativa:** é uma mudança pequena, que deixa o "parar na primeira" exato e ainda simplifica o worker (o agrupamento por página hoje é feito na mão).

## R4. Tabela no console

**Decisão:** uma `rich.table.Table`, a mesma biblioteca que já desenha o resumo e o progresso.

| Coluna | Quando aparece | Conteúdo |
|---|---|---|
| Arquivo | sempre | caminho completo, com quebra dentro da célula (`overflow="fold"`), como link `file:///` |
| Página | sempre | número (no `--files-only`, a primeira página encontrada) |
| Tipo | só com a busca aproximada ligada | `exato` / `aproximado` |
| Similaridade | só com a busca aproximada ligada | `100%`, `89%` |
| OCR | só se alguma linha veio do OCR | `✓` |

- **Título:** `Termo: <termo> · <pasta de entrada>`.
- **Aproximadas:** em amarelo. A coluna Tipo garante a identificação mesmo sem cor (FR-012).
- **Ordem:** por caminho (sem diferenciar maiúsculas, a mesma ordem do relatório) e por página.

**Medições** (largura de 140 colunas, com links):

| Linhas | Tempo para desenhar |
|---|---|
| 200 | 0,06 s |
| 2.000 | 0,46 s |
| 10.000 | 2,48 s |

**Conclusão:** mostrar todas as linhas (FR-010) é viável. Acima de 200 linhas, o resumo sugere `--csv`.

**Saída redirecionada:** quando a saída não é um terminal, a Rich desliga sozinha as cores e os links. A tabela continua legível como texto (FR-012); um teste com saída capturada verifica.

## R5. Contagem ao vivo e interrupção

**Decisão:**
- **Contagem ao vivo (FR-006a):** a barra de progresso que já existe no `ConsoleUI` ganha uma coluna com o que foi encontrado até agora, como `37 páginas em 12 PDFs` (ou `12 PDFs`, no `--files-only`), atualizada a cada arquivo concluído.
- **Ctrl+C:** usa o mesmo tratamento do `extract`. Os arquivos ainda não processados viram "execução interrompida", e o `RunReport` sai com tudo o que já foi encontrado. Em seguida o `find` mostra a tabela e grava o CSV, se pedido, com esse conteúdo.

**Justificativa:** reaproveita o tratamento de interrupção da 001, já testado (`test_interrupt.py`).

## R6. CSV da lista

**Decisão:** `report/find_csv.py` com `write_find_csv(report, path, term, files_only)`.
- **Formato:** o mesmo do `relatorio.csv`, em UTF-8 com BOM, separador `;` e fim de linha `\r\n`, para o Excel em português.
- **Colunas fixas:** `termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao`.
- **Linhas:**
  - uma linha `ok` por página encontrada;
  - uma linha por arquivo não verificado, com a página vazia;
  - uma linha por página com falha de OCR.

  A ordem é a mesma do relatório.
- **`--files-only`:** a `pagina` fica vazia nas linhas `ok` (FR-020).

**Destino e nome (FR-015, FR-016):**
- **Validação antes de começar:** o CLI valida o caminho com a mesma regra do `--log`, `InputGuard.validate_log_file` (generalizada para um nome neutro, `validate_file_target`, com a mensagem do CSV). Também recusa `--csv` igual ao `--log`.
- **Gravação:** o pipeline cria a pasta se preciso e tenta os nomes de `candidates()` (`lista.csv`, `lista (2).csv`...), abrindo cada um com criação exclusiva (`"x"`). Assim nunca sobrescreve, mesmo com duas execuções ao mesmo tempo.
- **Onde fica o `candidates()`:** essa função de nomes "(2)" mora hoje em `export/naming.py`, e o `report` não pode importar o `export` (os filtros são independentes). Ela vai para `shared/paths.py`, e o `export/naming.py` passa a reexportá-la.

**Contrato:** o formato é estável para a etapa 010. Colunas novas só podem entrar no fim (FR-017).

## R6a. O que o CSV do `find` compartilha com o `relatorio.csv`

**Decisão (meio-termo, combinado com o usuário em 2026-12-04):** novo `report/csv_common.py`, dentro do mesmo filtro, com só duas peças:
- **`open_spdf_csv(path)`:** o **dialeto** de todo CSV do spdf, ou seja, UTF-8 com BOM, `;`, `\r\n` e criação exclusiva (`"x"`). É convenção do projeto ("abre certo no Excel em português"), não contrato de um arquivo.
- **`unverified_items(report)`:** a **regra** de quais itens não foram verificados e em que ordem. Ela devolve, ordenados por caminho e página, os arquivos com falha mais as páginas com falha de OCR, cada um com `(caminho relativo, página ou None, "não verificado: <motivo>")`. É o Princípio III: os dois arquivos precisam listar exatamente as mesmas falhas.

**Cada gravador continua montando as suas colunas:** o `write_csv` (relatório do `extract`) e o `write_find_csv` (lista do `find`) usam as duas peças, mas cada um decide a ordem e o conteúdo das colunas.

**Justificativa:**
- Os dois arquivos são **contratos diferentes**, que evoluem por motivos diferentes (o relatório para quem confere uma extração; a lista para o usuário e para a 010). Um auxiliar que montasse as linhas acoplaria os dois.
- Compartilhar só o dialeto e a regra das falhas evita que uma correção num arquivo seja esquecida no outro, sem acoplar os formatos.
- Os testes de cada arquivo conferem o cabeçalho e as linhas exatas, então uma mudança no auxiliar que quebre um contrato aparece na hora.

**Alternativas:**
- Um gravador genérico com as colunas por parâmetro: acopla os contratos.
- Nenhuma extração (~15 linhas repetidas): defensável até a terceira repetição, mas arrisca as listas de falhas divergirem, e a 010 deve trazer a terceira em breve.

## R7. Linha de comando sem duplicar o `extract`

**Decisão:**
- **Opções:** as declarações de opções comuns (origem, busca, OCR, fuzzy, execução) saem do corpo do `extract` e vão para `cli/options.py`, como aliases `Annotated`. O `extract` e o `find` usam os mesmos aliases.
- **Validações:** a montagem do `ExtractRequest` e as validações comuns (termo, entrada, `--exact` com `--regex`, `--quiet` com `--verbose`, avisos de configuração) vão para uma função compartilhada no `cli`.
- **Atalho:** `spdf f` já resolve para `find` pelo mapa de apelidos da 008. Só falta o subcomando existir.

**Justificativa:** sem isso, cada opção nova (como a 003 acrescentou três) teria de ser declarada duas vezes, e as mensagens poderiam divergir. Os testes da 001 a 003 garantem que o `extract` não muda.

## R8. Desempenho

- **Busca completa:** é o mesmo trabalho do `extract` sem gravar PDFs, então a meta de 1 milhão de páginas em ≤ 30 min (SC-002) já é atendida: ~2,6 min sem OCR no benchmark da 003.
- **`--files-only` (SC-003):** o ganho é proporcional a onde o termo aparece. Num PDF de 1.000 páginas com o termo na página 1, lê-se 1 página em vez de 1.000. O benchmark ganha esse cenário e verifica que é ≥ 3× mais rápido.

## R9. Estratégia de testes

- **Unidade:**
  - `iter_page_groups`, incluindo o caso com OCR em que a página seguinte não é lida;
  - `process_file(first_only=True)`, contando as chamadas ao motor falso;
  - CSV da lista: colunas, falhas, `--files-only`, escape de `;` e aspas;
  - tabela: colunas condicionais, destaque e ordem;
  - contagem ao vivo.
- **Integração (`test_find.py`):**
  - histórias 1 a 4 com `sample_tree` e `fuzzy_tree`;
  - `spdf f`;
  - nada gravado sem `--csv`;
  - CSV com " (2)";
  - CSV dentro da entrada recusado;
  - configuração (`fuzzy.enabled`, `ocr.enabled`);
  - códigos de saída;
  - Ctrl+C, simulado como no `test_interrupt.py`.
- **SC-001:** um teste compara, para a mesma massa e as mesmas opções, as páginas do `find` com as do `extract --dry-run`.
- **Arquitetura:** o import-linter não muda. O `find_pipeline` fica no `search`, e o `find_csv` e a tabela no `report`.
