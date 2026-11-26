# spdf — Roadmap

Cada funcionalidade é pequena, utilizável sozinha e passa pelo ciclo completo do Spec Kit (`/speckit-specify` → `/speckit-clarify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`).

O bloco **"Entrada para o `/speckit-specify`"** de cada item é o texto a usar quando chegar a vez dela.

| # | Funcionalidade | Estado | Spec |
|---|---|---|---|
| 001 | Extrair páginas por termo (MVP) | ✅ Implementada (v0.1.0; falta a validação manual do OneDrive, Q8) | [specs/001-extract-pages](../specs/001-extract-pages/spec.md) |
| 002 | OCR plugável + cache | ⏳ Planejada | — |
| 003 | Busca aproximada | ⏳ Planejada | — |
| 004 | Arquivos só na nuvem (OneDrive) | ✅ Incorporada à 001 | [specs/001-extract-pages](../specs/001-extract-pages/spec.md) |
| 005 | Instalação | ⏳ Planejada | — |
| 006 | Índice de busca | ❔ Só se a medição justificar | — |
| 007 | Modo pesquisa (`spdf find`) | ⏳ Planejada | — |
| 008 | Apelidos de subcomandos (`spdf e`; `f` e `i` reservados) | ✅ Implementada (v0.2.0) | [specs/008-command-aliases](../specs/008-command-aliases/spec.md) |

Melhorias sem número ainda:
- vários `--target` na mesma execução;
- incluir a página seguinte quando um funcionário ocupa duas páginas;
- `--merge`: um único PDF com todas as páginas encontradas e marcadores indicando a origem de cada uma.

---

## 001 — Extrair páginas por termo (MVP)

**Escopo:** subcomando `spdf extract` sem OCR. Busca recursiva, um PDF novo por PDF de origem, pasta de entrada somente leitura, `--dry-run`, `relatorio.csv`, filtros de caminho, `--exact`/`--regex`, `--per-page`. Resultado numa pasta única, com arquivos `<nome original>-<termo>.pdf` e ` (2)` para nomes repetidos. Arquivos só na nuvem do OneDrive são baixados por padrão, com aviso de volume (`--skip-cloud` pula). Páginas sem texto são contadas.

**Opções:** `--target`, `--input`, `--output`, `--no-recursive`, `--include`, `--exclude`, `--skip-cloud`, `--exact`, `--regex`, `--per-page`, `--no-report`, `--dry-run`, `--workers`, `--quiet`, `--verbose`, `--log`, `--version`, `--help`.

**Spec:** [specs/001-extract-pages/spec.md](../specs/001-extract-pages/spec.md)

---

## 002 — OCR plugável + cache

**Escopo:** `--ocr` roda OCR só nas páginas sem texto, com pouco texto ou que são basicamente uma imagem. Busca nos dois textos quando houver os dois. Motores plugáveis; o padrão é escolhido após um teste com ~20 páginas escaneadas reais. Cache em `%LOCALAPPDATA%\spdf` (SQLite), com chave caminho + tamanho + data de modificação, já pensado para evoluir para índice (006).

**Opções e subcomandos:** `--ocr`, `--ocr-engine`, `--ocr-lang`, `--ocr-dpi`, `--ocr-min-chars`, `--no-cache`, `spdf check-ocr`, `spdf clear-cache`. Colunas `via_ocr` no relatório.

**Candidatos a motor** (verificados em 2026-11-24: todos instalam no Python 3.14 e têm licença compatível com MIT):

| Motor | Pacotes | Licença | Ponto a testar |
|---|---|---|---|
| RapidOCR | `rapidocr` 3.10 + `onnxruntime` 1.32 (não o antigo `rapidocr-onnxruntime`) | Apache-2.0 / MIT | Os modelos padrão são voltados a chinês e inglês: verificar a qualidade com português (acentos, cedilha) |
| OCR do Windows | `winrt-Windows.Media.Ocr` | MIT | Exige o pacote de idioma pt-BR instalado no Windows |
| Tesseract | `pytesseract` 0.3.13 + instalador externo | Apache-2.0 | Exige instalação separada (fere o "sem programa externo", só aceitável como opcional) |

**Entrada para o `/speckit-specify`:**
> Adicionar OCR opcional ao `spdf extract`. Desligado por padrão; com `--ocr`, aplicar OCR apenas às páginas sem texto, com menos de N caracteres (`--ocr-min-chars`, padrão 50) ou que sejam majoritariamente imagem. Quando a página tiver camada de texto e OCR, a página entra se qualquer um dos dois contiver o termo. Motor de OCR selecionável (`--ocr-engine`: windows, rapidocr, tesseract), idioma e DPI configuráveis. O texto obtido por OCR é guardado em cache local no perfil do usuário, nunca na entrada, invalidado quando caminho, tamanho ou data de modificação mudam; `--no-cache` ignora o cache. Novos subcomandos `spdf check-ocr` (lista motores e se funcionam) e `spdf clear-cache`. Se o motor não estiver instalado, mensagem clara só quando `--ocr` for usado. O relatório passa a indicar se a página foi encontrada via OCR.

---

## 003 — Busca aproximada

**Escopo:** `--fuzzy` tolera erros de digitação e de OCR em palavras com letras; números sempre exatos; tolera espaços quebrados pelo OCR. Resultados aproximados vão para `aproximados\` e aparecem no relatório com o trecho e a porcentagem.

**Opções:** `--fuzzy`, `--fuzzy-threshold` (padrão 85). Colunas `tipo` e `similaridade` no relatório.

**Entrada para o `/speckit-specify`:**
> Adicionar busca aproximada ao `spdf extract` com `--fuzzy` (desligado por padrão) e `--fuzzy-threshold N` (0–100, padrão 85). A tolerância vale apenas para palavras com letras; sequências numéricas (CPF, matrícula) exigem correspondência exata. Diferenças de espaçamento causadas por OCR ("Ma ria", "MariaJose") devem ser toleradas. Páginas encontradas só de forma aproximada vão para a subpasta `aproximados\` do resultado, com a mesma regra de nomes da pasta principal (`<nome original>-<termo>.pdf`); um mesmo PDF pode gerar um arquivo de exatas e outro de aproximadas. O relatório indica tipo (exato/aproximado), trecho encontrado e porcentagem de similaridade. O resumo destaca a quantidade de aproximados e recomenda revisão.

---

## 004 — Arquivos só na nuvem (OneDrive) ✅ incorporada à 001

Em 2026-11-24 ficou decidido que o padrão é **baixar** os arquivos só na nuvem (ver [ADR 0008](adr/0008-onedrive-baixar-por-padrao.md) e a constituição 2.0.0). Como o comportamento padrão precisa existir desde o MVP, todo o escopo desta etapa (download, aviso de volume, `--skip-cloud`, falhas de download) passou para a spec da 001. O número 004 fica reservado para não renumerar as demais etapas.

---

## 005 — Instalação

**Escopo:** instalar o `spdf` como comando no Windows, via `pip`, de forma que `spdf` funcione em qualquer terminal. Documentar a instalação, a atualização e a remoção. Avaliar se vale gerar um `.exe` para máquinas sem Python. Preparar a publicação open source: `LICENSE` (MIT) e `README.md` ✅ já existem; falta a lista de licenças das dependências.

**Entrada para o `/speckit-specify`:**
> Permitir que o `spdf` seja instalado e atualizado com um único comando via pip em uma máquina Windows com Python, ficando disponível como `spdf` em qualquer terminal. Incluir guia de instalação, atualização e remoção, e o tratamento do caso em que a pasta de scripts do Python não está no PATH. Avaliar a distribuição como executável único para máquinas sem Python.

---

## 006 — Índice de busca *(condicional)*

**Gatilho:** só entra se a medição da 001/002 mostrar que buscas repetidas são lentas demais para o uso real. Ver [ADR 0005](adr/0005-sem-indice-no-mvp.md).

**Escopo:** subcomando `spdf index` que guarda o texto de todas as páginas num índice local (evolução do cache de OCR da 002), com atualização incremental. O `extract` e o `find` consultam o índice para filtrar candidatos e confirmam com a mesma regra de comparação, para que o resultado seja idêntico com ou sem índice. Antes de cada busca, uma verificação rápida indexa arquivos novos. O índice contém dados pessoais: fica no perfil do usuário e pode ser apagado por comando.

---

## 007 — Modo pesquisa (`spdf find`)

**Escopo:** novo subcomando que percorre os PDFs e **lista** os arquivos e páginas que contêm o termo, sem gerar PDFs. Reaproveita `discovery`, `extraction` e `matching` sem alterações; só muda o consumidor final (ver [ARQUITETURA §6](ARQUITETURA.md#6-um-pipeline-por-subcomando)).

**Entrada para o `/speckit-specify`:**
> Adicionar o subcomando `spdf find`, que aceita as mesmas opções de origem, busca, OCR e busca aproximada do `extract`, mas não gera PDFs nem exige pasta de saída. Exibe no console uma tabela com os PDFs que contêm o termo, as páginas e a quantidade de ocorrências, e opcionalmente grava o resultado em CSV. Uma opção permite listar apenas os arquivos (parando no primeiro resultado de cada PDF, para ser mais rápido). Mesmos códigos de saída do `extract`.
