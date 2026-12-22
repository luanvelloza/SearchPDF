# spdf — Referência de comandos

> **Status:** referência planejada. Nada está implementado ainda.
> A coluna **Etapa** indica em qual funcionalidade do [ROADMAP](ROADMAP.md) cada item chega.

`spdf` procura um termo dentro de PDFs, de forma recursiva, e gera um PDF novo para cada PDF de origem, contendo só as páginas onde o termo aparece.

**Regra número um:** a pasta de entrada é **somente leitura**. Nenhum PDF é alterado e nenhum arquivo ou pasta é criado dentro dela. Ver [ADR 0002](adr/0002-entrada-somente-leitura.md).

**Convenções:**
- Todas as opções do console são em **inglês**.
- Tudo o que o programa gera para você ler (pasta de resultado, relatório, colunas) é em **português**.

---

## Visão geral

```
spdf [--version | --help]
spdf <subcomando> [opções]
```

| Subcomando | Atalho | O que faz | Etapa |
|---|---|---|---|
| `extract` | `e` | Procura o termo e gera PDFs só com as páginas encontradas | 001 (atalho desde 0.2.0) |
| `config` | — | Mostra e altera as preferências guardadas (motor de OCR, OCR sempre ligado...) | 009 (0.4.0) |
| `ocr` | — | Motores de OCR e texto guardado: situação (`spdf ocr`), limpeza (`spdf ocr clear`) e preenchimento antecipado (`spdf ocr fill`) | 011 (0.8.0; antes `check-ocr` e `clear-cache`, desde 0.3.0) |
| `gui` | — | Abre a janela do SearchPDF, para quem prefere não usar o terminal | 013 (0.11.0) |
| `index` | `i` *(reservado)* | Cria/atualiza um índice de busca *(só se a medição justificar)* | 006 |
| `find` | `f` | Só pesquisa: lista PDFs e páginas com o termo, sem gerar PDFs | 007 (0.6.0) |

**Atalhos:** `spdf e` é exatamente o mesmo que `spdf extract`, e `spdf f` o mesmo que `spdf find`, com as mesmas opções e o mesmo resultado. Os atalhos são fixos: não existe correspondência por prefixo (`spdf ex` dá erro). A letra `i` está reservada para o comando futuro `index`. Ver [ADR 0010](adr/0010-apelidos-de-subcomandos.md).

| Opção raiz | Descrição | Etapa |
|---|---|---|
| `-V, --version` | Mostra a versão instalada (`spdf 1.0.0`); no executável e no app da Store, com a forma: `spdf 1.0.0 (executável)`, `spdf 1.0.0 (Microsoft Store)` | 001 (edição: 005; Store: 014) |
| `-h, --help` | Mostra a ajuda geral. `spdf <subcomando> --help` mostra a ajuda do subcomando | 001 |

---

## `spdf extract`

```
spdf extract --target TERMO [--input PASTA] [--output PASTA] [OPÇÕES]
spdf extract --from-csv LISTA [--output PASTA] [OPÇÕES]     # desde 0.7.0
```

| Opção | Obrigatória | Padrão | Descrição | Etapa |
|---|---|---|---|---|
| `-t, --target TEXT` | **sim** | — | O texto a procurar: nome, CPF, matrícula, qualquer coisa. Use aspas se tiver espaços. Um termo por execução | 001 |
| `-i, --input DIR` | não | pasta atual | Pasta onde a busca começa. A busca entra em todas as subpastas | 001 |
| `-o, --output DIR` | não | pasta atual | Onde os resultados são salvos. O programa cria ali uma subpasta `spdf_<termo>_<data-hora>\` | 001 |

**A saída nunca pode ficar dentro da entrada.** Se ficar, o programa **recusa antes de começar**:

```
✖ A pasta de saída (D:\RH) está dentro da pasta de entrada (D:\RH).
  A pasta de entrada é somente leitura. Use --output para escolher outro destino.
```

### Dinâmica básica

```powershell
# Terminal aberto em C:\Processos: busca em D:\RH, salva em C:\Processos
spdf extract --target "Maria Jose" --input "D:\RH"

# Escolhendo o destino
spdf extract --target "Maria Jose" --input "D:\RH" --output "C:\Processos\Caso123"

# Forma curta (atalho "e" + opções curtas)
spdf e -t "Maria Jose" -i "D:\RH" -o "C:\Processos\Caso123"

# Só a pasta indicada, sem subpastas
spdf extract -t "Maria Jose" -i "D:\RH\2025\03-Marco" --no-recursive

# Ver onde encontraria, sem gerar nada
spdf extract -t "Maria Jose" -i "D:\RH" --dry-run

# Incluindo páginas escaneadas (etapa 002)
spdf extract -t "Maria Jose" -i "D:\RH" --ocr

# Tolerando erros de OCR (desde 0.5.0): aproximados vão para aproximados\
spdf extract -t "Maria Jose" -i "D:\RH" --ocr --fuzzy
```

**Onde o resultado é salvo:**

| Terminal aberto em | Comando | Busca em | Resultado em |
|---|---|---|---|
| `C:\Processos` | `spdf extract -t "Maria" -i "D:\RH"` | `D:\RH` | `C:\Processos\spdf_Maria_2026-11-24_0930\` |
| qualquer lugar | `spdf extract -t "Maria" -i "D:\RH" -o "C:\Caso123"` | `D:\RH` | `C:\Caso123\spdf_Maria_2026-11-24_0930\` |
| `D:\RH` | `spdf extract -t "Maria"` | `D:\RH` | ✖ **recusado**: saída dentro da entrada |
| `D:\RH` | `spdf extract -t "Maria" -o "C:\Caso123"` | `D:\RH` | `C:\Caso123\spdf_Maria_2026-11-24_0930\` |
| `C:\Caso123` | `spdf extract -t "Maria" -i "D:\RH" -o "D:\RH\saida"` | `D:\RH` | ✖ **recusado**: saída dentro da entrada |

### Origem: onde procurar

| Opção | Padrão | Descrição | Etapa |
|---|---|---|---|
| `-n, --no-recursive` | desligado | Busca só nos PDFs da pasta de entrada, sem entrar nas subpastas | 001 |
| `--include PATTERN` | todos | Só considera caminhos que casem com o padrão. Pode repetir. Ex.: `--include "*2025*"` | 001 |
| `--exclude PATTERN` | nenhum | Ignora caminhos que casem com o padrão. Pode repetir. Ex.: `--exclude "*backup*"` | 001 |
| `--skip-cloud` | desligado | **Não** baixa arquivos do OneDrive que estão só na nuvem; eles são pulados e listados como não verificados | 001 |

- Por padrão, arquivos "só na nuvem" (ícone ☁️ do OneDrive) **são baixados e verificados**. Antes de começar, o programa avisa quantos arquivos e quanto espaço serão baixados. Ver [ADR 0008](adr/0008-onedrive-baixar-por-padrao.md).
- Os arquivos baixados continuam no disco depois da execução (comportamento do OneDrive). Para liberar espaço, use "Liberar espaço" no Explorador de Arquivos.
- Se o download de um arquivo falhar (ex.: sem internet), ele é listado como não verificado.
- Atalhos e links de pasta não são seguidos.

### Busca: como comparar

| Opção | Padrão | Descrição | Etapa |
|---|---|---|---|
| *(nenhuma)* | — | Busca **tolerante**: ignora maiúsculas e minúsculas, acentos, espaços repetidos e quebras de linha. `"maria jose"` encontra `"MARIA  JOSÉ"` | 001 |
| `--exact` | desligado | Busca literal: respeita maiúsculas, acentos e espaços | 001 |
| `--regex` | desligado | Trata o termo como expressão regular. Ex.: `-t "\d{3}\.\d{3}\.\d{3}-\d{2}" --regex`. Não combina com `--exact` | 001 |
| `--fuzzy` | desligado | Liga a busca **aproximada**: aceita erros de OCR (`"MARlA JOSE"`, `"Mraia Jose"`, `"Ma ria"`) e conectivo ausente (`"Maria José Silva"`). Não combina com `--exact` nem `--regex` | 003 (0.5.0) |
| `--no-fuzzy` | desligado | Desliga a busca aproximada nesta busca, mesmo com `fuzzy.enabled` na configuração | 003 (0.5.0) |
| `--fuzzy-threshold N` | `85` | Similaridade mínima (0–100) para aceitar um resultado aproximado. Exige a busca aproximada ligada | 003 (0.5.0) |

**Regras da busca aproximada (`--fuzzy`, desde 0.5.0):**
- **Exato primeiro:** uma página que tem o termo exatamente nunca vira aproximada.
- **Cada palavra conta:** além da similaridade do nome inteiro, cada palavra pode ter no máximo **1 letra diferente** (até 5 letras) ou **2** (palavras maiores). Assim, "Maria José da **Souza**" não aparece numa busca por "maria jose da silva".
- **Números são sempre exatos:** toda palavra com dígito (CPF, matrícula, `A1234`) precisa ser igual. Termos só com números dão o mesmo resultado sem `--fuzzy`.
- **Espaços e conectivos:** espaços quebrados pelo OCR (`"Ma ria"`, `"MariaJose"`) e conectivos ausentes ou trocados (`de`, `da`, `do`, `das`, `dos`, `e`) são tolerados. Essas páginas aparecem como aproximadas com **100%**, porque a única diferença é essa.
- **Termos curtos** (menos de 3 letras, ex.: `"jo"`) não recebem tolerância; o resumo avisa.
- Resultados aproximados vão para a **subpasta `aproximados\`** da pasta da execução e aparecem no relatório com `tipo=aproximado`, o trecho lido e a porcentagem, para revisão. Ver [ADR 0007](adr/0007-busca-aproximada-separada.md) e [ADR 0013](adr/0013-algoritmo-da-busca-aproximada.md).
- ⚠️ Nomes parecidos de pessoas diferentes (`José` / `Josué`, `Mario` / `Maria`) podem aparecer. **Sempre revise os aproximados.**

### OCR: páginas escaneadas (desde 0.3.0)

O OCR é um **plugin opcional**: `windows` (padrão, ~2 MB, usa o OCR do próprio Windows) e `rapidocr` (alternativa para escaneados difíceis, ~287 MB). O executável traz só o `windows`; na instalação pelo Python, os motores são escolhidos no comando de instalação. Veja "Motores de OCR" no [guia de instalação](INSTALACAO.md#4-motores-de-ocr).

| Opção | Padrão | Descrição |
|---|---|---|
| `--ocr` | **desligado** | Lê também as páginas escaneadas: OCR **só nas páginas que precisam** (critério abaixo) |
| `--no-ocr` | desligado | Desliga o OCR nesta busca, mesmo com `ocr.enabled` na configuração (desde 0.4.0). Não pode ser usado com `--ocr` |
| `--ocr-engine NOME` | `windows` | Motor de OCR: `windows` ou `rapidocr` (ou um de terceiros). Ver `spdf ocr` |
| `--ocr-force` | desligado | OCR também em páginas que são ≥ 80% imagem, mesmo com texto (texto ruim do scanner) |
| `--ocr-min-chars N` | `50` | Abaixo desse número de caracteres, a página passa pelo OCR |
| `--ocr-dpi N` | `300` | Resolução usada no OCR (72 a 600) |
| `--ocr-rotate MODO` | `auto` | Como o conteúdo está girado na página: `auto`, `cw` (horário), `ccw` (anti-horário), `180` ou `none` |
| `--no-cache` | desligado | Refaz o OCR sem reaproveitar o texto guardado (e atualiza o que está guardado) |

Todas as opções `--ocr-*` e `--no-cache` exigem o **OCR ligado** nesta busca, por `--ocr` ou por `ocr.enabled` na configuração; sem ele (ou com `--no-ocr`), saem com código 2.

**Padrões guardados (desde 0.4.0):** o motor, a resolução, a orientação, o mínimo de caracteres e até "OCR sempre ligado" podem ser gravados com [`spdf config`](#spdf-config-desde-040). A opção digitada sempre vence o que está gravado. Quando o OCR foi ligado pela configuração, o resumo mostra `ℹ OCR ligado pela configuração (ocr.enabled). Para desligar nesta busca: --no-ocr`, também com `-q`.

**Quando uma página passa pelo OCR:**
1. a página **não tem texto**; ou
2. tem **menos de `--ocr-min-chars` caracteres**; ou
3. com `--ocr-force`: as imagens ocupam **≥ 80% da página**.

**Orientação (`--ocr-rotate`):** muitas folhas são digitalizadas em pé com o formulário deitado. Com `auto` (padrão), o `spdf` tenta primeiro o giro **horário**, depois a página como está, o anti-horário e de cabeça para baixo, e fica com a primeira leitura que tem palavras reconhecíveis em português. Ele aprende a orientação que mais acerta, então num lote igual quase sempre basta uma leitura por página. Se você já sabe o sentido, `--ocr-rotate cw` (por exemplo) lê uma vez só, sem tentativas. O texto guardado (cache) fica separado por modo de orientação.

A página entra se o termo estiver no texto original **ou** no do OCR. Quando ela foi encontrada só pelo OCR, o relatório traz em `via_ocr` o nome do motor que a leu (`windows` ou `rapidocr`, desde 0.7.0; antes, `sim`).

**Motor indisponível:** o `spdf` recusa antes de começar e explica o que falta (instalar o plugin ou o idioma Português no Windows). Ele **nunca troca de motor sozinho**. Um motor não instalado aponta o guia: `não está instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).` No executável e no app da Store, pedir um motor que não vem neles (`--ocr-engine rapidocr`, ou `ocr.engine = rapidocr` com `--ocr`) recusa com código `2`: `✖ Motor de OCR desconhecido: rapidocr. Disponíveis: windows. Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no guia de instalação (INSTALACAO.md).`

**Texto guardado (cache):**
- **O que é:** o texto lido pelo OCR, guardado em `ocr-texto.sqlite3` (desde 1.0.0), no perfil local, fora da entrada e não sincronizado: `%LOCALAPPDATA%\spdf` no executável e na instalação pelo Python, que dividem o mesmo arquivo; a pasta própria do pacote no app da Store, apagada ao desinstalar ([ADR 0016](adr/0016-lugar-dos-dados-e-msix.md), [ADR 0020](adr/0020-pacote-e-dados-na-store.md), [ADR 0021](adr/0021-protecao-dos-dados-guardados.md)).
- **Só se você permitir (desde 1.0.0):** a chave `ocr.keep_text` decide: `ask` (padrão, pergunta na primeira busca com OCR), `yes` ou `no`. Com `no`, a busca lê as páginas escaneadas e não guarda nada; o texto já guardado continua sendo usado até você apagá-lo. Ver [A pergunta](#a-pergunta-guardar-o-texto-lido-desde-100).
- **Reaproveitamento:** a segunda busca não refaz o OCR. Um PDF alterado tem o OCR refeito, e o texto novo substitui o antigo.
- **Teto:** 1 GB, com descarte automático do que foi usado há mais tempo. Pode ser mudado com `spdf config set ocr.cache_max 500MB` (de 100 MB a 100 GB).
- **Criptografado (desde 1.0.0):** só a sua conta do Windows, neste computador, consegue ler o texto e saber de quais PDFs ele veio. Copiado para outra conta ou outro computador, não abre, e as páginas são lidas de novo, sem mensagem de erro. Veja o uso (no total e por motor) com `spdf ocr` e apague com `spdf ocr clear` (tudo ou só um motor).
- **Texto das versões até a 0.11.0:** o `ocr-cache.sqlite3` antigo, sem criptografia, é apagado na primeira execução da 1.0.0 (ver [Dados antigos](#dados-antigos-desde-100)).
- **Ctrl+C (desde 0.10.0):** Com OCR, o Ctrl+C para depois da página em andamento; rodar de novo lê só as páginas que faltaram (também com `--from-csv`).
- **Preencher antes:** `spdf ocr fill -i PASTA` passa o OCR de uma vez e só guarda o texto, para as buscas com `--ocr` ficarem rápidas depois. Ver [`spdf ocr fill`](#spdf-ocr-fill-preencher-o-cache-antes-desde-080).

Sem `--ocr`, o resumo informa quantas páginas não tinham texto e sugere `--ocr`.

#### A pergunta: guardar o texto lido (desde 1.0.0)

Com o OCR ligado e `ocr.keep_text = ask`, o `extract`, o `extract --from-csv`, o `find` e o `ocr fill` (também com `--dry-run`) perguntam, depois de validar as opções e antes de ler qualquer PDF. A pergunta vai para a saída de erro, também com `-q`:

```
O texto lido das páginas escaneadas pode ficar guardado neste computador,
criptografado, para as próximas buscas serem mais rápidas.
O SearchPDF não envia seus documentos a ninguém.
Guardar? [s/n]:
```

- Aceita `s`/`sim` e `n`/`não`/`nao`, sem diferenciar maiúsculas; outra resposta ou Enter pergunta de novo.
- A resposta é gravada em `ocr.keep_text`, com a dica `Para mudar depois: spdf config set ocr.keep_text yes|no`.
- Ctrl+C sai com o código `3` (`✖ Interrompido: nada foi lido nem gravado.`), sem gravar a escolha nem criar a pasta de saída.

**Sem terminal** (um script, a saída redirecionada): não espera, não guarda o texto e não grava a escolha. O resultado e o código de saída são os de uma busca que guarda. Um aviso vai para a saída de erro (não com `-q`):

```
ℹ O texto lido não será guardado: ainda não foi escolhido se ele pode ficar neste computador.
  Para escolher: spdf config set ocr.keep_text yes (ou no)
```

#### Dados antigos (desde 1.0.0)

Na primeira execução da 1.0.0 (fora `--version` e `--help`), se havia texto guardado por uma versão anterior, ele é apagado e o aviso aparece uma vez, na saída de erro, também com `-q`:

```
ℹ O texto guardado pela versão anterior (N páginas) não era criptografado e foi apagado.
  As páginas escaneadas serão lidas de novo quando forem necessárias.
```

Se o arquivo estiver em uso, nada aparece, e a limpeza se repete na próxima vez. O histórico antigo da janela (`historico.json`) é convertido para a forma criptografada, sem aviso, porque nada se perde. O `spdf gui` não mostra o aviso: quem mostra é a janela.

### Saída: o que é gerado

| Opção | Padrão | Descrição | Etapa |
|---|---|---|---|
| `--per-page` | desligado | Gera **um PDF por página** encontrada (`<nome>-<termo>-p047.pdf`), em vez de um por PDF de origem | 001 |
| `--no-report` | desligado | Não gera o `relatorio.csv` | 001 |
| `--dry-run` | desligado | Só **lista** onde encontrou; não gera nenhum arquivo | 001 |

**Como os arquivos são nomeados:**
- Tudo fica numa **pasta só**, sem subpastas: `spdf_<termo>_<data-hora>\`.
- Cada PDF gerado se chama **`<nome original>-<termo>.pdf`**. Ex.: `folha_lote2.pdf` buscado por `"maria jose"` vira `folha_lote2-maria-jose.pdf`.
- **Nomes repetidos** (o mesmo `folha.pdf` em março e em abril) ganham ` (2)`, ` (3)`, como no Windows: `folha-maria-jose.pdf` e `folha-maria-jose (2).pdf`. A numeração segue a ordem das pastas de origem e é sempre a mesma.
- De onde veio cada arquivo está no **`relatorio.csv`**.
- Com `--regex`, o nome usa `regex` no lugar do termo (`folha_lote2-regex.pdf`).

### Execução

| Opção | Padrão | Descrição | Etapa |
|---|---|---|---|
| `-w, --workers N` | nº de núcleos | Quantos PDFs processar em paralelo. O padrão pode ser mudado com `spdf config set run.workers N` (desde 0.11.0) | 001 |
| `-q, --quiet` | desligado | Mostra só o resumo final | 001 |
| `-v, --verbose` | desligado | Mostra detalhes de cada arquivo processado | 001 |
| `--log FILE` | nenhum | Salva o log completo num arquivo (não pode estar dentro da entrada) | 001 |

### A partir de uma lista do `find` (`--from-csv`, desde 0.7.0)

Para revisar antes de extrair: o `find --csv` grava a lista, você apaga no Excel as linhas que não interessam (ou acrescenta outras) e o `extract --from-csv` gera os PDFs **só com as páginas que ficaram**, sem varrer pastas. Ver [spec 010](../specs/010-extract-from-csv/spec.md).

```powershell
# 1. Buscar e gravar a lista
spdf find -t "maria jose" -i D:\RH --ocr --fuzzy --csv C:\Processos\lista.csv
# 2. Revisar no Excel: apagar as linhas que não são da pessoa e salvar
# 3. Extrair só o que ficou
spdf extract --from-csv C:\Processos\lista.csv -o C:\Processos\Caso123
```

| Opção | O que faz |
|---|---|
| `--from-csv ARQUIVO` | Lê a lista e extrai as páginas listadas. O termo, os PDFs e o modo da busca vêm da lista |

**Opções:**
- **Não combinam** com `--from-csv` (código 2): `-t`, `-i`, `-n`, `--include` e `--exclude`.
- **Valem como no `extract`:** `-o`, `--per-page`, `--no-report`, `--dry-run`, `--skip-cloud`, OCR, busca aproximada e execução, com a mesma configuração (`spdf config`).
- **Sem `-o`:** o resultado vai para a pasta atual, como no `extract`.

**Reconferência:** antes de extrair, cada página listada é lida de novo e o termo é procurado nela, no modo da lista.
- **Leitura:** só as páginas listadas são lidas; o resto do PDF não passa pelo OCR.
- **OCR:** a coluna `via_ocr` diz qual motor leu a página no `find` (`windows`, `rapidocr`) ou `não`. Cada página lida por OCR passa de novo pelo **mesmo motor**, mesmo sem `--ocr` e mesmo que o padrão seja outro: motores diferentes leem a mesma imagem de jeitos diferentes. Se o motor não estiver pronto, o programa recusa antes de começar.
- **`--ocr-engine`:** com `--from-csv`, vale sem `--ocr` e troca o motor de todas as páginas lidas por OCR. Se uma página não conferir com o outro motor, o motivo diz isso (`lida com rapidocr na lista; reconferida com windows`), para não parecer que o PDF mudou.
- **Busca aproximada:** as linhas com `tipo=aproximado` aceitam a busca aproximada mesmo sem `--fuzzy`, com o limiar em vigor ou a `similaridade` da linha, o que for menor. Com `--fuzzy` (ou `fuzzy.enabled`), também as linhas `exato`.
- **Opções que desligam:** `--no-ocr` e `--no-fuzzy` valem sobre a lista. As páginas que dependiam deles não conferem, e o motivo cita a opção.
- **Página que não confere mais** (o PDF mudou depois do `find`): não é extraída, aparece no resumo com o motivo e a linha da lista, e o código é 3.

**Modo da busca:** vem da coluna `modo` da lista (`tolerante`, `exato` ou `regex`).
- **Lista sem a coluna** (gerada antes da 0.7.0): busca tolerante, ou `--exact`/`--regex` se digitados.
- **Recusadas (código 2):** uma lista com mais de um modo, ou uma opção que contradiz a coluna.

**Uma lista editada à mão:**
- **Formato:** a lista regravada pelo Excel (Windows-1252, `;` ou `,`) é lida. As colunas são achadas pelo nome, em qualquer ordem; só `termo`, `arquivo` e `pagina` são obrigatórias.
- **Linha acrescentada:** basta `termo`, `arquivo` (caminho completo, ou relativo à pasta da lista) e `pagina`. Sem `tipo`, conta como exata; sem `via_ocr`, segue a regra normal do OCR (para pedir o OCR, escreva o nome do motor); sem `modo`, usa o modo das outras linhas.
- **Linha inválida** (arquivo inexistente, página `abc` ou além do fim do PDF, `tipo` desconhecido...): é pulada e aparece no resumo e no `relatorio.csv` com o número da linha (o cabeçalho é a linha 1, como no Excel). O código é 3.
- **Linha repetida:** a página entra uma vez; o resumo informa.
- **Termo diferente:** uma lista com mais de um termo é recusada (código 2). Separe em listas diferentes.
- **`pagina` vazia** (lista do `find --files-only`): o PDF inteiro é buscado, como no `extract`.
- **`situacao` diferente de `ok`** (arquivo que o `find` não conseguiu verificar): a linha é ignorada e o resumo sugere rodar o `find` de novo.

**Proteção:** a lista e as pastas de **todos os PDFs listados** são somente leitura. A saída e o `--log` não podem ficar dentro de nenhuma delas, e o `--log` não pode ser a própria lista:

```
✖ A pasta de saída (D:\RH\2025\Folha\saida) está dentro da pasta de um PDF da lista (D:\RH\2025\Folha).
  As pastas dos PDFs de origem são somente leitura. Use --output para escolher outro destino.
```

**Resumo:**

```
ℹ Lista: C:\Processos\lista.csv · 14 linhas · modo tolerante (coluna modo)
✔ 9 PDFs verificados · 12 páginas reconferidas (3 via OCR)
✔ 10 páginas exatas em 7 PDFs (2 via OCR)
⚠ 1 páginas aproximadas em 1 PDFs, revisar em aproximados\
⚠ 1 páginas não conferem mais com a lista (não extraídas):
    D:\RH\2025\04-Abril\ponto.pdf p. 2 — o termo não está mais na página (linha 6)
⚠ 1 linhas inválidas puladas:
    linha 9: D:\RH\2025\vt.pdf — página 999 não existe (o PDF tem 10 páginas)
ℹ 2 linhas repetidas consideradas uma vez (linhas 11, 12)
ℹ 1 linhas não verificadas pelo find ignoradas. Para conferir esses PDFs, rode o find de novo.
→ Resultado em: C:\Processos\Caso123\spdf_maria-jose_2026-12-05_0930
```

**No `relatorio.csv`**, além das linhas de sempre, a coluna `situacao` traz:
- `não confere com a lista: <motivo>`: uma página que não confere mais;
- `linha N da lista inválida: <motivo>`: uma linha pulada.

---

## Regras fixas (não configuráveis)

**Proteção da entrada:**
- A pasta de entrada é **somente leitura**: nenhum PDF é alterado e nenhum arquivo ou pasta é criado dentro dela.
- Os PDFs são abertos **somente para leitura**. Todo PDF gerado é um documento novo.
- Se a saída estiver dentro da entrada, o programa **recusa antes de começar**. A comparação considera caminhos relativos, `..`, maiúsculas e minúsculas (`d:\rh` = `D:\RH`).
- Como verificação final, o programa aborta se o destino de algum arquivo coincidir com um PDF de origem.

**Proteção da saída:**
- Cada execução cria sua própria subpasta `spdf_<termo>_<data-hora>\`.
- Se nada for encontrado, nenhuma pasta é criada.
- Nunca sobrescreve um arquivo ou pasta existente: adiciona ` (2)`, ` (3)`, ... como o Windows.

**Windows:**
- Caminhos digitados com barra no final (`"D:\RH\"`), que o Windows entrega como `D:\RH"`, são corrigidos automaticamente.
- Caminhos com mais de 260 caracteres são suportados.

---

## Códigos de saída

| Código | Significado |
|---|---|
| `0` | Encontrou pelo menos uma página e todos os arquivos foram verificados |
| `1` | Não encontrou nada e todos os arquivos foram verificados |
| `2` | Erro de uso: opção inválida, pasta inexistente, saída dentro da entrada, regex inválida. Com `--from-csv`: lista inexistente ou sem as colunas obrigatórias, mais de um termo ou modo, opção que contradiz a lista, motor de OCR da lista (`via_ocr`) indisponível |
| `3` | Pelo menos um arquivo **não pôde ser verificado** (corrompido, com senha, falha no download do OneDrive, pulado com `--skip-cloud`, execução interrompida) ou o resultado de um arquivo **não pôde ser gravado**, com ou sem resultados. Com `--from-csv`, também uma página que **não confere mais** com a lista ou uma linha **inválida**. Confira o resumo |

O código `3` existe para que "não encontrei" nunca seja confundido com "não consegui olhar tudo".

---

## Exemplo de resultado

Terminal aberto em `C:\Processos`, já com OCR e busca aproximada (etapas 002 e 003):

```powershell
spdf extract --target "Maria Jose" --input "D:\RH" --ocr --fuzzy
```

```
C:\Processos\spdf_Maria-Jose_2026-11-24_0930\
├── relatorio.csv
├── folha_lote2-Maria-Jose.pdf           ← páginas 47 e 82 (exatas)
├── folha_lote2-Maria-Jose (2).pdf       ← outro folha_lote2.pdf, de abril
├── ponto_marco-Maria-Jose.pdf           ← página 12 (exata, via OCR)
└── aproximados\
    ├── ponto_abril-Maria-Jose.pdf       ← página 30 (89%), revisar!
    └── vt_maio-Maria-Jose.pdf           ← página 4 ("Maria José Silva", 100%)
```

Se um mesmo PDF de origem tiver páginas exatas e aproximadas, as exatas vão para a pasta principal e as aproximadas para `aproximados\`.

`relatorio.csv` (uma linha por página encontrada ou arquivo não verificado):

| arquivo_origem | pagina | trecho_encontrado | arquivo_gerado | situacao | via_ocr | tipo | similaridade |
|---|---|---|---|---|---|---|---|
| `D:\RH\2025\03-Marco\Folha de Pagamento\folha_lote2.pdf` | 47 | MARIA JOSÉ | `folha_lote2-Maria-Jose.pdf` | ok | não | exato | 100% |
| `D:\RH\2025\03-Marco\Folha de Pagamento\folha_lote2.pdf` | 82 | MARIA JOSÉ | `folha_lote2-Maria-Jose.pdf` | ok | não | exato | 100% |
| `D:\RH\2025\04-Abril\Folha de Pagamento\folha_lote2.pdf` | 51 | MARIA JOSÉ | `folha_lote2-Maria-Jose (2).pdf` | ok | não | exato | 100% |
| `D:\RH\2025\03-Marco\Recibo de Ponto\ponto_marco.pdf` | 12 | Maria Jose | `ponto_marco-Maria-Jose.pdf` | ok | windows | exato | 100% |
| `D:\RH\2025\04-Abril\Recibo de Ponto\ponto_abril.pdf` | 30 | Mraia Jose | `aproximados\ponto_abril-Maria-Jose.pdf` | ok | windows | aproximado | 89% |
| `D:\RH\2025\05-Maio\Vale Transporte\vt_maio.pdf` | 4 | Maria José Silva | `aproximados\vt_maio-Maria-Jose.pdf` | ok | não | aproximado | 100% |
| `D:\RH\2024\12-Dezembro\Folha\folha_dez.pdf` | | | | não verificado: protegido por senha | | | |

As colunas chegaram em etapas e sempre **no fim**, para não quebrar planilhas antigas: as 5 primeiras na 001, `via_ocr` na 002 e `tipo` e `similaridade` na 003. Desde a 0.7.0, `via_ocr` traz o nome do motor que leu a página, ou `não`. Sem `--fuzzy`, toda linha encontrada tem `exato` e `100%`.

Resumo no console:

Aviso antes de começar:

```
☁ 37 PDFs estão só na nuvem do OneDrive e serão baixados (2,3 GB). Use --skip-cloud para pular.
```

Resumo ao final:

```
✔ 10.482 PDFs verificados · 1.048.200 páginas (3.120 via OCR)
✔ 37 PDFs baixados do OneDrive (2,3 GB)
✔ 4 páginas exatas em 3 PDFs (1 via OCR)
⚠ 2 páginas aproximadas em 2 PDFs, revisar em aproximados\
⚠ 1 PDFs não verificados:
    2024\12-Dezembro\Folha\folha_dez.pdf — protegido por senha
→ Resultado em: C:\Processos\spdf_Maria-Jose_2026-11-24_0930
```

---

## `spdf find` (desde 0.6.0)

Como a pesquisa avançada do Acrobat (Ctrl+Shift+F): percorre os PDFs e **lista onde o termo aparece**, uma linha por página, **sem gerar PDFs** e sem pasta de saída. Ver [spec 007](../specs/007-find/spec.md).

```powershell
spdf find -t "maria jose" -i D:\RH                               # tabela no console
spdf f -t "maria jose" -i D:\RH --ocr --fuzzy                    # + escaneadas e aproximadas
spdf find -t "maria jose" -i D:\RH --csv C:\Processos\lista.csv  # + lista em CSV
spdf find -t "maria jose" -i D:\RH --files-only                  # só os PDFs, mais rápido
```

```
Termo: maria jose da silva · D:\RH
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━┓
┃ Arquivo                                              ┃ Página ┃ Tipo       ┃ Similaridade ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━┩
│ D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf     │      1 │ exato      │         100% │
│ D:\RH\2025\04-Abril\Recibo de Ponto\ponto_abril.pdf  │     30 │ aproximado │          89% │
└──────────────────────────────────────────────────────┴────────┴────────────┴──────────────┘
✔ 1.050 PDFs verificados · 18.430 páginas
✔ 1 páginas exatas em 1 PDFs
⚠ 1 páginas aproximadas em 1 PDFs, revisar
```

**Opções:** as mesmas do `extract` para origem (`-i`, `--include`, `--exclude`, `-n`, `--skip-cloud`), busca (`--exact`, `--regex`), OCR, busca aproximada e execução (`-w`, `-q`, `-v`, `--log`), com as mesmas regras e a mesma configuração (`spdf config`). Não existem `-o`, `--per-page`, `--no-report` nem `--dry-run`. E mais:

| Opção | O que faz |
|---|---|
| `--csv ARQUIVO` | Grava a lista neste arquivo, ou nesta pasta com o nome `lista-<termo>.csv` (ex.: `--csv D:\Listas` cria `D:\Listas\lista-maria-jose.csv`). Fica fora da pasta de entrada e **nunca sobrescreve**: se o nome existir, cria `lista (2).csv` e o resumo mostra o nome usado. Se a gravação falhar depois da busca, a tabela aparece mesmo assim e o resumo diz o motivo (código 3) |
| `--files-only` | Uma linha por PDF, com a 1ª página encontrada. Para de ler cada PDF ali (sem ler nem passar pelo OCR as páginas seguintes): bem mais rápido |

**No console:**
- **Durante a busca:** uma contagem ao vivo na barra de progresso, como `37 páginas em 12 PDFs até agora`.
- **No final:** a tabela, ordenada por caminho e página.
  - **Colunas:** "Tipo" e "Similaridade" só aparecem com a busca aproximada ligada, e "OCR" (`✓`) só se alguma página veio do OCR.
  - **Destaque:** as aproximadas ficam em amarelo.
  - **Link:** o caminho é clicável nos terminais que suportam, como o Windows Terminal.
- **Muitas linhas:** acima de 200, o resumo sugere `--csv`.
- **Ctrl+C:** a tabela e a lista trazem tudo o que já foi encontrado. Com OCR, o Ctrl+C para depois da página em andamento; rodar de novo lê só as páginas que faltaram (desde 0.10.0).
- **Saída redirecionada** (`> lista.txt`): sai sem cores.

**A lista (`--csv`):**
- **Colunas fixas:** `termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo`. A coluna `via_ocr` traz o nome do motor que leu a página (`windows`, `rapidocr`) ou `não`. A coluna `modo` (`tolerante`, `exato` ou `regex`, desde 0.7.0) diz como a busca foi feita; o `extract --from-csv` reconfere as páginas nesse modo.
- **Formato:** UTF-8 com `;`, para o Excel em português.
- **Linhas:** uma por página encontrada, mais uma por arquivo não verificado (com o motivo).
- **Com `--files-only`:** a coluna `pagina` fica vazia.
- **Contrato estável:** é o formato lido pelo `spdf extract --from-csv` (desde 0.7.0), para extrair só as páginas que ficarem na lista depois de revisada. Ver o [contrato](../specs/007-find/contracts/lista-csv.md) e [A partir de uma lista do `find`](#a-partir-de-uma-lista-do-find---from-csv-desde-070).

**Códigos de saída:** os mesmos do `extract`.

## Subcomandos futuros

### `spdf index` (etapa 006, só se a medição justificar)

Cria e atualiza um índice local do texto dos PDFs para buscas instantâneas. Ver [ADR 0005](adr/0005-sem-indice-no-mvp.md).

## `spdf gui` (desde 0.11.0)

```
spdf gui
```

Abre a janela do **SearchPDF** e devolve o terminal na hora; fechar o terminal não fecha a janela. Sem opções e sem atalho de uma letra. A janela faz o mesmo que a linha de comando (procurar e extrair, revisar a lista antes de extrair, preparar páginas escaneadas, preferências), com a mesma configuração, o mesmo texto guardado do OCR e os mesmos resultados. Ver [spec 013](../specs/013-gui/spec.md) e [ADR 0019](adr/0019-janela-pywebview.md).

| Situação | Mensagem | Código |
|---|---|---|
| A janela abriu | Nenhuma | `0` |
| Instalação pelo Python sem o extra `gui` | `✖ A janela do SearchPDF não está instalada.`, com o comando para instalar | `2` |
| Programa da janela não encontrado | `✖ Não encontrei o programa da janela (spdf-gui).` | `2` |

- **Sem o terminal:** o programa da janela é o `spdf-gui` (no executável, `spdf-gui.exe`, na pasta de instalação). Tecla Windows + R, `spdf-gui`, Enter.
- **Falta o WebView2 Runtime** (raro: ele vem no Windows 11 e nas atualizações do Windows 10): a própria janela avisa e diz onde baixar. Nada é baixado sozinho.

## `spdf config` (desde 0.4.0)

Guarda preferências para não precisar digitá-las em toda busca. Ver [spec 009](../specs/009-config/spec.md) e [ADR 0012](adr/0012-configuracao-permanente.md).

```
PS> spdf config set ocr.enabled sim
✔ ocr.enabled = sim
Gravado em C:\Users\<você>\AppData\Roaming\spdf\config.toml

PS> spdf config
Chave           Valor     Origem     Descrição
ocr.enabled     sim       alterado   Ligar o OCR em toda busca (desligue numa busca com --no-ocr)
ocr.engine      windows   padrão     Motor de OCR usado quando o OCR está ligado
ocr.dpi         300       padrão     Resolução usada no OCR (72 a 600)
ocr.rotate      cw        alterado   Orientação do conteúdo: auto, cw, ccw, 180 ou none
ocr.min_chars   50        padrão     Abaixo desse nº de caracteres, a página passa pelo OCR
ocr.cache_max   1,0 GB    padrão     Teto do texto guardado pelo OCR (100 MB a 100 GB)
ocr.keep_text   ask       padrão     Guardar o texto lido pelo OCR: ask (perguntar), yes ou no

Arquivo: C:\Users\<você>\AppData\Roaming\spdf\config.toml
A linha de comando sempre vence a configuração. Voltar ao padrão: spdf config reset <chave>
```

| Forma | O que faz |
|---|---|
| `spdf config` | Lista as chaves com valor, origem (`padrão` ou `alterado`) e descrição; mostra o arquivo e as cópias de segurança, se houver |
| `spdf config get <chave>` | Mostra só o valor em vigor (útil em scripts) |
| `spdf config set <chave> <valor>` | Valida e grava. Gravar o valor padrão equivale a voltar ao padrão |
| `spdf config reset <chave>` | Volta a chave ao padrão |
| `spdf config reset --all` | Volta tudo ao padrão: apaga o arquivo e as cópias de segurança |

| Chave | Valores | Padrão | Opção que vence numa busca |
|---|---|---|---|
| `ocr.enabled` | `sim` / `não` | `não` | `--ocr` / `--no-ocr` |
| `ocr.engine` | motor instalado (`windows`, `rapidocr`...) | `windows` | `--ocr-engine` |
| `ocr.dpi` | 72 a 600 | `300` | `--ocr-dpi` |
| `ocr.rotate` | `auto`, `cw`, `ccw`, `180`, `none` | `auto` | `--ocr-rotate` |
| `ocr.min_chars` | 0 ou mais | `50` | `--ocr-min-chars` |
| `ocr.cache_max` | `500MB`, `1.5GB`... (100 MB a 100 GB; 1 GB = 1.024 MB) | `1GB` | — |
| `ocr.keep_text` (desde 1.0.0) | `ask` (perguntar), `yes`, `no` | `ask` | — |
| `fuzzy.enabled` | `sim` / `não` | `não` | `--fuzzy` / `--no-fuzzy` |
| `fuzzy.threshold` | 0 a 100 | `85` | `--fuzzy-threshold` |
| `run.workers` (desde 0.11.0) | `auto` (um por núcleo) ou um número, 1 ou mais | `auto` | `-w` |

**Regras:**
- **Prioridade:** opção digitada → `config.toml` → padrão do programa. As chaves gravadas não ligam o OCR sozinhas (exceto `ocr.enabled`) e nunca dão erro numa busca sem OCR.
- **Local:** `%APPDATA%\spdf\config.toml` no executável e na instalação pelo Python, que dividem o mesmo arquivo; no app da Store, a pasta própria do pacote. Só preferências, sem dados pessoais, termos ou caminhos ([ADR 0016](adr/0016-lugar-dos-dados-e-msix.md)).
- **`spdf config set ocr.keep_text no`** com texto guardado acrescenta `Há N páginas guardadas. Para apagar: spdf ocr clear`: mudar a escolha não apaga o que já está guardado.
- **Editar à mão:** é permitido. Comentários escritos à mão se perdem no próximo `set` ou `reset`, porque o `spdf` reescreve o arquivo inteiro.
- **Arquivo com problema nunca trava a busca:** arquivo ilegível, chave desconhecida ou valor inválido geram um aviso `⚠ Configuração...` no `extract`, no `spdf ocr` e no `config`, também com `-q` e no `--log`, e o programa usa os padrões. Um motor gravado que não está instalado recusa a busca com OCR e explica como mudar.
- **Arquivo ilegível:** o `set` e o `reset <chave>` recusam (código 1) para não perder o que você escreveu. O `reset --all` guarda o arquivo como `config.toml.bak` (ou `.2.bak`...), e o `reset --all` seguinte apaga as cópias.
- **Códigos de saída:** `0` ok; `1` arquivo ilegível ou falha ao gravar; `2` chave desconhecida, valor inválido ou argumentos errados.
- **Sem atalho de uma letra.**

## `spdf ocr` (desde 0.8.0)

Agrupa os utilitários do OCR, no padrão do `spdf config`. Substitui `spdf check-ocr` e `spdf clear-cache` (0.3.0 a 0.7.0), que saíram sem apelidos. Sem atalho de uma letra. Ver [ADR 0014](adr/0014-comando-ocr.md).

```
spdf ocr                                  # motores e uso do texto guardado
spdf ocr clear [--ocr-engine MOTOR]       # apaga o texto guardado, todo ou de um motor
spdf ocr fill [-i PASTA] [OPÇÕES]         # passa o OCR antes e só guarda o texto
```

### `spdf ocr`: situação

```
PS> spdf ocr
Motores de OCR:
  ✔ windows    pronto   (padrão)
  ✔ rapidocr   pronto
Texto guardado: 48,2 MB de 1,0 GB · 24.310 páginas
  windows    20.100 páginas  ≈ 39,6 MB
  rapidocr    4.210 páginas  ≈ 8,6 MB
  C:\Users\<você>\AppData\Local\spdf\ocr-texto.sqlite3
  Criptografado: só a sua conta do Windows consegue ler. Apague com: spdf ocr clear
```

- O "padrão" é o motor em vigor: com `ocr.engine` gravado, ele aparece como `(padrão, da configuração)`. O teto mostrado é o de `ocr.cache_max`.
- Uma linha por motor com texto guardado, em ordem de nome, inclusive motores que não estão mais instalados. O espaço de cada motor é aproximado (`≈`): a parte dele no texto guardado aplicada ao tamanho do arquivo.
- **Nenhum motor instalado** (instalação pelo Python sem extra de OCR): `nenhum motor instalado. Veja "Motores de OCR" no guia de instalação (INSTALACAO.md).`
- **No executável** (desde 0.9.0) **e no app da Store** (1.0.0), o `rapidocr` não aparece na lista, e uma linha única vem depois dos motores: `ℹ Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no guia de instalação (INSTALACAO.md).` Ela aparece só no `spdf ocr`, nunca no `extract`, no `find`, no `ocr fill`, no `ocr clear` nem no `config`.
- **Com `ocr.keep_text = no`** (1.0.0), uma linha a mais mostra `  Guardar: não`.
- **Código de saída:** `0` se o motor em vigor estiver pronto; `1` caso contrário.

### `spdf ocr clear`: apagar o texto guardado

```
PS> spdf ocr clear
✔ Texto guardado apagado: 48,2 MB liberados.

PS> spdf ocr clear --ocr-engine rapidocr
✔ Texto do motor rapidocr apagado: 4.210 páginas, 8,1 MB liberados.
  O texto dos outros motores continua guardado.
```

- Sem opção, apaga tudo (o certo para privacidade). Com `--ocr-engine`, só o texto daquele motor, e o arquivo é compactado.
- O motor não precisa estar instalado nem pronto. São aceitos os motores instalados e os que têm texto guardado; outro nome é recusado com a lista (código `2`).
- Útil depois de atualizar um motor: o texto guardado continua valendo enquanto o arquivo, o motor, o DPI e a orientação não mudarem; a versão do motor não conta.
- **Cache em uso por outra execução do `spdf`:** o Windows não apaga um arquivo aberto. O texto é apagado por dentro do arquivo; se o arquivo não puder ser compactado em 30 s, o comando avisa que as páginas saíram, mas o espaço só volta ao rodar de novo depois (código `1`).
- **Códigos de saída:** `0` apagado ou nada para apagar; `1` não compactado (em uso) ou erro ao apagar; `2` motor desconhecido.

### `spdf ocr fill`: preencher o cache antes (desde 0.8.0)

Passa o OCR nas páginas que o `extract --ocr` e o `find --ocr` leriam e só guarda o texto. Não procura termos e não gera arquivos. Depois, as buscas com `--ocr` e o mesmo motor reaproveitam tudo.

```
PS> spdf ocr fill -i D:\RH
ℹ 4.210 páginas para o OCR (windows) em 312 PDFs · 18.950 já guardadas · 41.300 com texto
ℹ Volume estimado: cerca de 9,4 MB · cabe no teto (1,0 GB)
ℹ Tempo estimado: cerca de 3 h 10 min (amostra de 16 páginas: 2,7 s por página)

✔ 4.210 páginas passaram pelo OCR (windows) e foram guardadas
  18.950 já estavam guardadas · 41.300 não precisavam de OCR
  1.204 PDFs verificados em 3:02:11
Texto guardado: 57,6 MB de 1,0 GB
ℹ O texto guardado vale enquanto o arquivo (caminho, tamanho e data), o motor, o DPI e a
  orientação não mudarem. Para refazer depois de atualizar um motor:
  spdf ocr clear --ocr-engine windows
```

**Como funciona:**
1. **Levantamento** (barra "Verificando PDFs"): lê a camada de texto de cada PDF, sem OCR, e separa as páginas que precisam de OCR (a mesma regra do `extract --ocr`) das que já estão guardadas.
2. **Estimativa:** páginas a ler, volume estimado e teto. Se o texto novo não couber em **90% do teto**, recusa antes de qualquer OCR (código `2`) e sugere o teto: o cache se mantém em até 90% do teto depois do descarte. Se couber no teto mas não no espaço livre, avisa quanto texto antigo (o usado há mais tempo) vai sair, e segue.
3. **Amostra de tempo:** passa o OCR em até 16 páginas (2 por processo), espalhadas por PDFs diferentes, e mostra o tempo estimado ("cerca de 25 min"). O texto da amostra fica guardado e conta como feito.
4. **Preenchimento:** barra por página, com o tempo restante. O texto de cada página é guardado na hora: Ctrl+C mantém o que já foi lido, e rodar de novo continua de onde parou. O Ctrl+C para depois da página em andamento; rodar de novo lê só as páginas que faltaram (desde 0.10.0).

**Opções:**

| Opção | Observação |
|---|---|
| `-i, --input`, `-n, --no-recursive`, `--include`, `--exclude`, `--skip-cloud` | Origem, como no `extract` |
| `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate`, `--no-cache` | Como no `extract`, sem precisar de `--ocr` (o OCR é sempre ligado). Um motor por execução. Com `--no-cache`, as páginas guardadas são lidas de novo e substituídas |
| `-w`, `-q`, `-v`, `--log` | Execução, como no `extract`; `--log` fora da pasta de entrada |
| `--dry-run` | Só o levantamento, a estimativa e a amostra (o texto da amostra fica guardado); não passa o OCR no resto |

A configuração (`ocr.engine`, `ocr.dpi`, `ocr.rotate`, `ocr.min_chars`, `ocr.cache_max`) vale como no `extract`; a opção digitada vence. `ocr.enabled` não importa.

**Opções recusadas (código `2`):** as de termo, busca e saída (`-t`, `-o`, `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold`, `--exact`, `--regex`, `--per-page`, `--no-report`, `--csv`, `--files-only`, `--from-csv`, `--no-ocr`) explicam que o `fill` não procura termos nem gera arquivos. `--ocr` explica que o OCR já é sempre ligado.

**Sem poder guardar (desde 1.0.0):** com `ocr.keep_text = no`, ou `ask` sem terminal, o `fill` sai com código `2` antes de ler, também com `--dry-run`, porque preparar uma pasta serve para guardar o texto:

```
✖ Preparar uma pasta serve para guardar o texto lido, e a opção atual é não guardar.
  Para guardar: spdf config set ocr.keep_text yes
```

Com `ask` e terminal, ele faz [a pergunta](#a-pergunta-guardar-o-texto-lido-desde-100) antes.

**Nada em silêncio:** PDFs que não puderam ser verificados e páginas que falharam no OCR aparecem no resumo (as que falharam não são guardadas e são tentadas de novo na próxima vez). Se o descarte do fim tirar páginas deste preenchimento (a estimativa ficou abaixo do real), o resumo avisa.

**Códigos de saída:**

| Código | Quando |
|---|---|
| `0` | Todos os PDFs verificados, sem falha de OCR (inclusive sem nenhuma página para ler) |
| `1` | Nenhum PDF encontrado |
| `2` | Erro de uso: opção recusada, pasta inexistente, motor não pronto, cache inacessível, volume acima de 90% do teto, texto que não pode ser guardado |
| `3` | Algum PDF não verificado, alguma página falhou no OCR ou a execução foi interrompida |
