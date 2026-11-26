# Research: Apelidos de subcomandos (`spdf e`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-11-25

Sondagem executada em 2026-11-25 na `.venv` do projeto (Typer 0.29.2, Click 8.5.1).

## R1. Como implementar apelidos no Typer

**Decisão:** uma subclasse de `typer.core.TyperGroup` (`AliasGroup`), usada como `cls` do app raiz:
- `get_command(ctx, nome)` traduz o apelido para o nome completo antes de procurar o comando;
- `resolve_command(ctx, args)` devolve o **nome completo** do comando encontrado, para que a ajuda e as mensagens de uso mostrem `spdf extract`, e não `spdf e` (FR-004).

**Medição:** a sondagem confirmou:

| Chamada | Resultado |
|---|---|
| `spdf e -t x` | executa o `extract` |
| `spdf e --help` | mostra `Usage: spdf extract [OPTIONS]` |
| `spdf ex -t z` | erro "No such command", código 2 |

**Alternativas:**
- **Parâmetro nativo de apelidos:** o Typer 0.29 não tem (`Typer.command` não aceita `aliases`).
- **Registrar a mesma função duas vezes, com `hidden=True` no apelido:** funciona, mas duplica a declaração das opções e mostraria `spdf e` nas mensagens de uso.
- **Prefixo automático (estilo `click-aliases`):** rejeitado na spec (FR-007), porque um subcomando novo poderia tornar ambíguo um apelido já em uso.

## R2. Onde ficam o mapa de apelidos e as reservas

**Decisão:** um único dicionário `ALIASES = {"e": "extract", "f": "find", "i": "index"}` em `src/spdf/cli/aliases.py`.
- Um apelido cujo comando ainda não existe (`f`, `i`) é traduzido para um nome que não está registrado e cai no erro padrão "No such command", com código 2 (FR-005). Quando `find` e `index` forem implementados, os apelidos passam a funcionar sem nenhuma mudança no mapa.
- Um teste garante que nenhum comando registrado usa uma letra reservada como nome e que todo apelido aponta para o comando planejado.

**Alternativas:** guardar o apelido no decorator de cada comando (espalharia a reserva das letras futuras, que não têm comando ainda).

## R3. Como mostrar o apelido na ajuda geral

**Decisão:** acrescentar "Atalho: spdf e." ao texto de ajuda do `extract`. A sondagem mostrou que esse texto aparece na lista de comandos de `spdf --help` (FR-003) e no topo de `spdf e --help`.

**Alternativas:** mudar o nome exibido para `extract (e)` (exigiria interferir na formatação Rich do Typer, frágil entre versões).

## R4. Versão

**Decisão:** `0.2.0`. É funcionalidade nova e compatível (constituição 2.2.0: antes da `1.0.0`, cada funcionalidade do roadmap incrementa o MINOR).
