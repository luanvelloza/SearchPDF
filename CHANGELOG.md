# Changelog

Todas as mudanças relevantes do `spdf` são registradas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e o projeto usa [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Unreleased]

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

[Unreleased]: https://github.com/luanvelloza/SearchPDF/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/luanvelloza/SearchPDF/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/luanvelloza/SearchPDF/releases/tag/v0.1.0
