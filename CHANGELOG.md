# Changelog

Todas as mudanças relevantes do `spdf` são registradas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e o projeto usa [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Unreleased]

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
