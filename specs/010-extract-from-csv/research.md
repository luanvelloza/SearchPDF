# Research: Extrair a partir da lista do `find` (`spdf extract --from-csv`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-05

Sondagens executadas em 2026-12-05 no `.venv` do projeto (Windows 11, Python 3.14.2), sobre o
código da 0.6.0 (`main` em `bbb0643`).

---

## R1. Um pipeline próprio, com outro produtor

**Decisão:** novo `search/list_pipeline.py` com `run_extract_list(options, plan)`. A composição é:

```
lista (discovery) → extraction (só as páginas pedidas) → matching → export + report
```

- **Reaproveitado sem mudança de regra:** `pipeline_common` (log, preparo do OCR, teto do cache,
  processamento paralelo, Ctrl+C), `Exporter` (pasta da execução, nomes, ` (2)`, `aproximados\`,
  `--per-page`), `RunAccumulator`, `write_csv` e o resumo do `ConsoleUI`.
- **Novo:** o produtor (ler a lista, em vez de varrer pastas) e uma tarefa de worker que lê só as
  páginas pedidas de um PDF.
- O `extract` continua sendo **um subcomando**; a CLI escolhe o pipeline pela presença de
  `--from-csv` (ARQUITETURA §6: um modo novo não altera os filtros, só monta outra composição).

**Justificativa:** o SC-001 pede que a lista sem edição dê **as mesmas páginas** do `extract`
comum. Usar o mesmo worker de comparação (`_match_page`), o mesmo `Exporter` e o mesmo relatório
garante isso por construção.

**Alternativas:**
- Um subcomando novo (`spdf extract-list`): o roadmap e a spec já fixaram `extract --from-csv`;
  as opções de saída são as mesmas do `extract`.
- Passar a lista como "filtro" da descoberta comum (varrer e descartar o que não está na lista):
  contraria a US1 ("sem varrer pastas") e o SC-002.

## R2. Onde a lista é lida: produtor no `discovery`, regras no `search`

**Decisão:** dividir em duas camadas.

| Camada | Arquivo | O que faz |
|---|---|---|
| Produtor (`discovery`) | `discovery/listing.py` | Lê o arquivo: codificação, separador, cabeçalho, linhas numeradas com os valores **brutos**; `stat` de cada PDF (existe? tamanho? só na nuvem?) |
| Regras (`search`) | `search/list_plan.py` | Valida cada linha, resolve o **modo da lista**, compara os termos, junta repetidas, agrupa por PDF e monta o `ListPlan` |

**Justificativa:**
- Comparar termos "como na busca tolerante" (FR-011) exige `matching.normalize`. Os filtros não
  podem importar uns aos outros (import-linter, §4 da ARQUITETURA); só o `search` conhece todos.
- As regras ficam no `search`, como as da configuração (`config_admin.py`), para que uma futura
  janela use as mesmas funções ([memória do projeto: GUI futura]).
- A detecção de arquivos só na nuvem já está no `discovery` (`cloud.py`).

**Alternativa:** um filtro novo (`spdf.listing`). Rejeitada: seria um sétimo pacote para um
produtor que é a mesma responsabilidade do `discovery` ("de onde vêm os PDFs").

## R3. Codificação e separador da lista

**Sondagem:**
- Bytes em Windows-1252 com `ç`/`ã` **falham** ao decodificar como UTF-8 (`invalid continuation
  byte`).
- Bytes UTF-8 decodificam **sem erro** como Windows-1252 (viram `MarÃ§o`).

**Decisão:**
1. Ler os bytes; tentar `utf-8-sig` (aceita com e sem BOM).
2. Se falhar, usar `cp1252` (o que o Excel em português grava em "CSV (separado por vírgulas)").
3. Nunca o contrário (UTF-8 sempre primeiro), pela segunda sondagem.
4. **Separador:** o da primeira linha não vazia (o cabeçalho): `;` se houver `;`, senão `,`. Os
   nomes de coluna não contêm nenhum dos dois, então não há ambiguidade.
5. Leitura com o módulo `csv` da biblioteca padrão, com o separador detectado (campos entre aspas
   com `;` ou quebra de linha funcionam como no `relatorio.csv`).

**Alternativas:** `csv.Sniffer` (adivinha errado com poucas linhas e com `;` dentro de caminhos);
`chardet` (dependência nova para dois casos conhecidos, Princípio IV).

## R4. Cabeçalho e colunas

**Decisão:**
- Colunas reconhecidas **pelo nome**, sem diferenciar maiúsculas, acentos e espaços nas pontas
  (`Página`, ` pagina ` → `pagina`). Ordem livre; colunas desconhecidas ignoradas.
- Obrigatórias: `termo`, `arquivo`, `pagina`. Faltando alguma: erro de uso (código 2) com os
  nomes que faltam e os encontrados.
- Opcionais: `tipo`, `similaridade`, `via_ocr`, `situacao`, `modo`.
- Linhas numeradas como no Excel: o cabeçalho é a linha 1 (o usuário acha "linha 7" na planilha).
- Linha totalmente vazia (ou só separadores, que o Excel grava como `;;;;;;`) é ignorada.

## R5. Valores aceitos em cada linha

| Coluna | Aceito | Em branco | Inválido |
|---|---|---|---|
| `termo` | qualquer texto | linha inválida ("termo vazio") | — |
| `arquivo` | caminho absoluto, ou relativo à pasta da lista | linha inválida | arquivo inexistente ou pasta: linha inválida |
| `pagina` | inteiro ≥ 1 (aceita `47` e `47,0`/`47.0`, que o Excel pode gravar) | "o PDF inteiro" (`--files-only`) | texto, zero, negativo, fração: linha inválida |
| `tipo` | `exato`, `aproximado` | exato (FR-012a) | linha inválida |
| `similaridade` | `89%`, `89`, `0,89` não (ambíguo) → só inteiros 0–100 com ou sem `%` | o limiar em vigor | ignorada (usa o limiar), aviso no log |
| `via_ocr` | nome do motor (`windows`, `rapidocr`) ou `não`/`nao` | regra normal de OCR | linha inválida, inclusive `sim` (a lista guarda o motor desde a 0.7.0; sem tolerância, pois ninguém usa ainda: Session 2026-12-07) |
| `situacao` | `ok` → usada; qualquer outro valor → ignorada (não verificado do `find`) | `ok` | — |
| `modo` | `tolerante`, `exato`, `regex` | o modo das demais linhas | linha inválida |

- Comparação dos valores sem diferenciar maiúsculas, acentos e espaços nas pontas.
- `similaridade` não invalida a linha: é só um piso para a reconferência (R8); um valor estranho
  não deve fazer o usuário perder a página.
- `tipo=aproximado` com modo `exato` ou `regex`: linha inválida ("a busca aproximada só combina
  com o modo tolerante"), como no `extract`.

## R6. Modo e termo da lista

**Decisão (ordem):**
1. **Modo:** valores não vazios da coluna `modo` nas linhas `ok` válidas.
   - Mais de um valor distinto → código 2 ("a lista tem mais de um modo").
   - Um valor e `--exact`/`--regex` digitado diferente dele → código 2 ("a lista foi gerada no
     modo X; --regex contradiz").
   - Nenhum valor → o digitado (`--exact`/`--regex`), senão tolerante.
   - O resumo mostra o modo e a origem na linha da lista:
     `ℹ Lista: … · modo regex (coluna modo)` / `(opção --regex)` / `(padrão)`.
2. **Termo:** todos os termos das linhas `ok` válidas devem ser iguais **no modo da lista**:
   tolerante → comparados normalizados (`normalize`); exato e regex → comparados como texto.
   Diferentes → código 2, com cada termo e a quantidade de linhas (decisão de 2026-12-05).
3. O termo usado (nome da pasta e dos PDFs, título do resumo) é o da **primeira** linha válida.
4. Com o modo `regex`, a expressão é validada antes de começar (`validate_target`, código 2).

**Por que as linhas não verificadas e inválidas ficam fora da comparação:** são ignoradas de
qualquer forma; recusar a lista por causa delas puniria o usuário por uma linha que não seria
usada.

## R7. Ler só as páginas pedidas

**Decisão:** nova função `iter_listed_pages(pdf_file, pages, ocr, ocr_pages)` em
`extraction/pdf_text.py`:
- abre o PDF uma vez, somente leitura (como hoje);
- informa o **total de páginas** antes da primeira página (para a mensagem "o PDF tem 10
  páginas");
- entrega, em ordem, um grupo de `PageText` só para cada página pedida que existe;
- `forced`: para cada página em que o OCR é feito **sempre** (`via_ocr` com o nome de um motor), o
  `OcrContext` desse motor, sem a regra do mínimo de caracteres; nas demais, vale a regra do
  `OcrContext` da execução se o OCR estiver ligado. Cada página usa o motor da sua linha; uma
  lista com motores diferentes é aceita (Session 2026-12-07).

O `OcrContext.page_texts` ganha o parâmetro `always: bool = False` (pula o `needs_ocr`). O cache
continua o mesmo: a chave (arquivo, tamanho, data, motor, DPI, rotação) não muda, então uma página
lida pelo `find` com as mesmas opções sai do cache.

**Justificativa:** é o que torna o SC-002 independente do tamanho das pastas e dos PDFs: um PDF
de 500 páginas com 2 páginas listadas abre 2 páginas.

**Alternativa:** reutilizar `iter_page_groups` e descartar as páginas não pedidas. Rejeitada:
com OCR ligado, passaria o OCR em páginas que ninguém pediu.

## R8. Reconferência por página

**Decisão:** nova tarefa `process_listed(listed_file, mode, target, ocr, ocr_auto,
fuzzy_threshold)` no `search/worker.py`. Para cada página pedida:

| Situação da linha | Comparação |
|---|---|
| sempre | exata no modo da lista, na camada de texto e, se houver, no texto do OCR (`_match_page`, a mesma do `extract`) |
| `tipo=aproximado` | também a aproximada, com limiar = **menor** entre o limiar em vigor e a `similaridade` da linha (FR-014) |
| `tipo=exato` ou em branco | aproximada só se ligada por opção ou configuração, com o limiar em vigor |
| `via_ocr=<motor>` | OCR sempre nessa página (R7), com o motor da linha, mesmo sem `--ocr`; `--ocr-engine` digitado vence e vale para todas as páginas de OCR (Session 2026-12-07) |
| `via_ocr` em branco ou `não` | OCR pela regra normal, só se ligado |

- O resultado (tipo, trecho, similaridade, via OCR) vem da reconferência (FR-015), então uma
  aproximada que agora é exata vai para a pasta principal.
- `--no-fuzzy` e `--no-ocr` digitados **vencem** a lista: as aproximadas e as páginas de OCR são
  reconferidas sem eles e, se não conferirem, o motivo diz que a opção desligou a busca
  aproximada ou o OCR. É a regra geral do projeto: a opção digitada vence.
- A regra do termo curto e do termo só com números (003) continua valendo: nesses termos não há
  busca aproximada, e a linha de resumo explica, como hoje.
- O worker guarda os `FuzzyMatcher` por (termo, limiar) num cache maior (`maxsize=16`); limiares
  diferentes por linha são poucos.

**Motivos de "não confere"** (`UnconfirmedReason`):

| Motivo | Quando | Texto |
|---|---|---|
| `NOT_FOUND` | a página tem texto e o termo não está nela | "o termo não está mais na página" |
| `NO_TEXT` | página sem texto e sem OCR | "página sem texto (escaneada?): use --ocr ou o nome do motor em via_ocr" |
| `ENGINE_CHANGED` | `via_ocr=<motor>` e `--ocr-engine` com outro motor, e o termo não está no texto | "lida com <motor da lista> na lista; reconferida com <motor usado>" (Session 2026-12-07) |
| `OCR_OFF` | `via_ocr=<motor>` e `--no-ocr` | "lida por OCR na lista; o OCR foi desligado com --no-ocr" |
| `FUZZY_OFF` | `tipo=aproximado` e `--no-fuzzy` | "aproximada na lista; a busca aproximada foi desligada com --no-fuzzy" |
| `NOT_IN_FILE` | linha de PDF inteiro (R9) e nenhuma página do PDF tem o termo | "o termo não está mais no PDF" |
| `OCR_FAILED` | o OCR da página falhou | segue como hoje: página com falha no OCR (não verificada) |

## R9. Linha de "só arquivos" (`pagina` vazia)

**Decisão:** o PDF inteiro passa pelo mesmo `process_file` do `extract` (todas as páginas, regra
normal de OCR), com a busca aproximada ligada se a opção/configuração ligar **ou** se a linha for
`aproximado` (com o limiar da R8), e o OCR ligado se a opção/configuração ligar **ou** se a linha
tiver o nome de um motor em `via_ocr` (com esse motor; regra normal do mínimo de caracteres, não OCR em todas as páginas). Se o
mesmo PDF também tiver linhas com página, a linha de "só arquivos" cobre tudo; as linhas com
página contam como repetidas.

**Sem o termo no PDF inteiro:** se o PDF foi lido sem falha e nenhuma página tem o termo, a linha
vira um `ListIssue` `UNCONFIRMED` com a página vazia e o motivo `NOT_IN_FILE` (código 3), como uma
página que não confere (FR-008, FR-016). Assim, um PDF trocado depois do `find --files-only` não
some em silêncio.

**Justificativa:** a lista do `--files-only` diz "este PDF tem o termo"; extrair "as páginas desse
PDF que têm o termo" é a leitura natural e usa o código que já existe.

## R10. A trava da entrada com várias pastas

**Decisão:** o `InputGuard` passa a aceitar várias pastas protegidas: `InputGuard(*pastas)`.
- Com `--from-csv`, as pastas protegidas são as pastas **de cada PDF listado** (sem repetição;
  uma pasta dentro de outra já protegida é descartada).
- `validate_output_dir`, `validate_file_target` e `check_write_target` recusam um destino dentro de
  **qualquer** uma. A mensagem nomeia a pasta: "A pasta de saída (…) está dentro da pasta de um
  PDF da lista (…)".
- Os usos atuais (`InputGuard(input_dir)`) não mudam.
- A lista em si não é protegida (é só lida), e o resultado nunca a sobrescreve (criação
  exclusiva, como todo arquivo gravado). Exceção achada na implementação: o `--log` acrescenta
  ao arquivo existente, então `--log` igual à própria lista é recusado (código 2).
- A pasta da lista não é protegida: a saída pode ficar ao lado da lista. Uma lista sem nenhuma
  linha válida não lê PDF nenhum e não protege pasta nenhuma (`InputGuard(from_list=True)`, sem
  pastas).

**Justificativa:** o Princípio I fala da "pasta de entrada"; sem `-i`, a entrada de uma execução
com lista é o conjunto das pastas dos PDFs listados (Assumptions da spec).

**Alternativa:** proteger o ancestral comum dos PDFs. Rejeitada: com PDFs em `D:\RH\2024` e
`D:\RH\2025`, o ancestral `D:\RH` recusaria `D:\RH\Processos`; com PDFs em duas unidades, não há
ancestral.

## R11. Caminhos dos PDFs listados no relatório e no resumo

**Sondagem:** `Path("C:/x") / PurePath("D:/RH/a.pdf")` dá `D:\RH\a.pdf` (o caminho absoluto
vence a junção).

**Decisão:** para um PDF da lista, `PdfFile.path` é o caminho completo e `relative_path` é o
**mesmo caminho completo**. Assim:
- a ordenação, a numeração ` (2)` e o nome do PDF gerado (que usa só o nome do arquivo) funcionam
  sem mudança;
- o resumo mostra o caminho completo, que é o que o usuário vê na lista;
- o `relatorio.csv` grava `arquivo_origem` com o caminho completo. Na hora de implementar, o
  `write_csv` usa `relative_path` diretamente quando ele for absoluto, em vez de depender da
  junção (que precisa ser confirmada para caminhos de rede `\\servidor\pasta`).

## R12. Coluna `modo` na lista do `find`

**Decisão:** `FIND_COLUMNS` ganha `modo` no fim. Valor em todas as linhas, inclusive nas não
verificadas, a partir do `MatchMode` da busca: `NORMALIZED` → `tolerante`, `EXACT` → `exato`,
`REGEX` → `regex`. O nome para a lista fica em `shared` (`MatchMode.list_name` e a busca inversa),
porque o `report` (que grava) e o `search` (que lê) não se importam.

**Compatibilidade:** listas da 0.6.0 (sem `modo`) continuam aceitas (R6). O contrato da 007
(`specs/007-find/contracts/lista-csv.md`) ganha a coluna 8 e a nota "desde 0.7.0". Os testes do
`find` que conferem o cabeçalho passam a esperar 8 colunas.

## R13. Relatório, resumo e código de saída

**Decisão:**
- **`RunReport`** ganha: `list_path`, `list_rows` (linhas de dados), `list_mode` e
  `list_mode_source`, `pages_requested` e `list_issues` (inválidas, repetidas, ignoradas, não
  conferem). As páginas reconferidas saem de `pages_verified` (o worker conta só as páginas
  lidas).
- **`exit_code()`**: 3 também quando houver linha inválida ou página que não confere. Repetidas e
  não verificadas do `find` são informativas (não mudam o código).
- **`relatorio.csv`**: mesmas 8 colunas. Novas linhas, depois das não verificadas:
  - página que não confere: `arquivo_origem`, `pagina`, `situacao` = `não confere com a lista:
    <motivo>`;
  - linha inválida: `arquivo_origem` (como digitado), `pagina` (como digitada), `situacao` =
    `linha <n> da lista inválida: <motivo>`.
- **Resumo**: um bloco "Lista" antes das linhas de sempre (ver
  [contracts/cli-extract-from-csv.md](contracts/cli-extract-from-csv.md)), no máximo 10 itens por
  categoria, como as falhas de hoje.

## R14. Estratégia de testes

- **Unidade (`discovery`)**: UTF-8 com e sem BOM, Windows-1252, `;` e `,`, aspas com `;` no
  caminho, colunas em outra ordem e extras, `Página` com acento, linhas vazias e `;;;;`,
  cabeçalho sem colunas obrigatórias, arquivo vazio.
- **Unidade (`search/list_plan`)**: cada regra da R5 e da R6 (modos, termos, conflito com a opção,
  repetidas, só arquivos, ignoradas, caminho relativo, valores inválidos).
- **Unidade (`worker`)**: com o motor de OCR falso, contar páginas lidas e chamadas de OCR (só as
  pedidas; OCR forçado só nas linhas com motor em `via_ocr`, com esse motor); limiar por linha; página fora do PDF; motivos de
  "não confere".
- **Unidade (`guard`)**: várias pastas; a mensagem nomeia a pasta.
- **Integração**: ida e volta `find --csv` → `extract --from-csv` igual ao `extract` comum
  (SC-001, com `sample_tree` e `fuzzy_tree`); PDF trocado depois do `find` (SC-003); lista
  regravada em Windows-1252 e com `,` (SC-004); linhas inválidas (SC-005); integridade das pastas
  listadas e da lista (SC-006); termos e modos diferentes, `-t`/`-i` junto, saída dentro de uma
  pasta listada (código 2); `--dry-run` e `--per-page`; lista da 0.6.0 sem `modo`.
- **Benchmark**: 1.000 páginas listadas em PDFs grandes em ≤ 1 min (SC-002).
- **Arquitetura**: `lint-imports` sem contrato novo (o `discovery` não importa o `matching`).
