# Implementation Plan: Busca aproximada (`--fuzzy`)

**Branch**: `feat/003-fuzzy-search` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-fuzzy-search/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Adicionar `--fuzzy` ao `spdf extract`: páginas em que o termo aparece com erros típicos de OCR (letras trocadas, invertidas, espaços quebrados, conectivo ausente) são encontradas como **aproximadas** e gravadas em `aproximados\`, dentro da pasta da execução, separadas das exatas.

- **Algoritmo:** busca exata primeiro (a da 001). Se ela falha, compara as formas **compactas** do termo e da página (normalizadas, sem conectivos e sem espaços) com a RapidFuzz, estende o trecho até as bordas das palavras e valida **palavra por palavra**:
  - 0 diferença em palavras com dígito;
  - 1 diferença até 5 letras;
  - 2 diferenças acima de 5 letras.

  Quando o melhor candidato reprova, ele é descartado e a busca recomeça, até 5 tentativas por página.
- **Protótipo:** acerta os 12 casos da spec e custa ~0,8 ms por página ([research R2 e R5](research.md)).
- **Saída:** relatório com as colunas `tipo` e `similaridade` no fim; resumo com aproximadas e recomendação de revisão; `--dry-run` marca as aproximadas.
- **Configuração:** chaves `fuzzy.enabled` e `fuzzy.threshold` (009), `--no-fuzzy` e as mesmas regras de combinação do OCR.
- **Versão:** `0.5.0`.

## Technical Context

**Language/Version**: Python 3.14 (`requires-python >= 3.12`), sem mudança

**Primary Dependencies**: **nova dependência obrigatória `rapidfuzz>=3.14`** (MIT, sem dependências, 6,1 MB, wheel para 3.14 no Windows), importada só com a busca aproximada ligada ([R1](research.md#r1-biblioteca-de-similaridade)). O resto não muda: pypdfium2, Typer e Rich

**Storage**: nenhum armazenamento novo. A subpasta `aproximados\` fica na pasta da execução

**Testing**: pytest. Casos de unidade parametrizados com os exemplos da spec; integração com PDFs de texto (rápidos) e um com OCR; benchmark com e sem `--fuzzy` ([R11](research.md#r11-estratégia-de-testes))

**Target Platform**: Windows 10/11

**Project Type**: CLI

**Performance Goals**:
- SC-004: sem `--fuzzy`, ≤ 5% mais lento que a 0.4.0;
- SC-005: 1 milhão de páginas em ≤ 30 min com `--fuzzy`. A estimativa é de ~1 min de busca aproximada com 14 processos, mais a leitura de hoje.

**Constraints**:
- a pasta principal só tem exatas (Princípio III, ADR 0007);
- números sempre exatos;
- nada dentro da entrada (I);
- resultado idêntico à 0.4.0 sem `--fuzzy`.

**Scale/Scope**: 3 opções novas, 2 chaves de configuração, 2 colunas no relatório, 1 subpasta de saída, 1 script de aprovação

Não há itens `NEEDS CLARIFICATION`: o `/speckit-clarify` resolveu os 3 pontos em aberto.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.2.1**.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | A busca aproximada só lê o texto já extraído. A subpasta `aproximados\` é criada dentro da pasta da execução, com o `InputGuard` antes de cada gravação. A fixture de integridade fica em todos os testes novos | ✅ | ✅ |
| **II. 100% local** | Comparação local, sem serviço externo. O teste de aprovação só imprime métricas | ✅ | ✅ |
| **III. Nada em silêncio** | Esta etapa é a aplicação direta do item "resultados aproximados DEVEM ser identificados como tal e separados dos exatos": subpasta própria, `tipo` e `similaridade` no relatório, linha de revisão no resumo. Também ficam visíveis a busca ligada pela configuração, a desligada por `--exact`/`--regex` e o termo curto | ✅ | ✅ |
| **IV. Núcleo enxuto** | A `rapidfuzz` é uma biblioteca do pip (não um programa externo), pequena e sem dependências, importada só com `--fuzzy`. O uso principal continua sem nada externo | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Subpasta com os mesmos cuidados de caminho longo (`to_extended`) e de nomes repetidos | ✅ | ✅ |
| **VI. Verificado por teste** | O import-linter não muda (o `matching` continua um filtro independente). O `test_core_dependencies` ganha a `rapidfuzz`. Integridade da entrada nos testes de integração | ✅ | ✅ |
| **VII. Simplicidade incremental** | Um comparador novo dentro do filtro existente e uma divisão por tipo no `Exporter`. Sem índice nem cache novo: a medição (~1 min por 1 milhão de páginas) não justifica | ✅ | ✅ |
| **Licença MIT** | `rapidfuzz` é MIT, sem dependências transitivas | ✅ | ✅ |
| **Estilo arquitetural / ADR** | O estilo não muda. A nova dependência obrigatória e o algoritmo (validação por palavra, conectivos, tentativas) vão para o **ADR 0013**, que complementa o ADR 0007 | ✅ | ✅ |
| **CLI em inglês / commits / SemVer / docs** | `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold`; chaves em inglês; `0.5.0`, CHANGELOG, `docs/CLI.md` (inclusive o exemplo de relatório, hoje com a ordem de colunas errada), README e ROADMAP | ✅ | ✅ |

**Resultado:** sem violações. Não há *Complexity Tracking*.

## Project Structure

### Documentation (this feature)

```text
specs/003-fuzzy-search/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli-fuzzy.md            # opções, validação, pasta, resumo, --dry-run, chaves
│   └── relatorio-csv-fuzzy.md  # colunas tipo e similaridade
├── checklists/requirements.md
└── tasks.md                    # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml                      # dependência rapidfuzz>=3.14
scripts/
├── make_sample.py                  # + páginas com nomes "mal lidos" e iscas
└── fuzzy_approval.py               # NOVO: teste de aprovação, só métricas (R10)

src/spdf/
├── __init__.py                     # 0.5.0
├── shared/contracts.py             # MatchKind; Match.kind/.similarity; ExportResult.approximate;
│                                   #   ExtractOptions.fuzzy*; RunReport.fuzzy*
├── matching/
│   ├── __init__.py                 # + build_fuzzy_matcher, fuzzy_applicable
│   ├── normalize.py                # + palavras com posições (reaproveitadas pelo fuzzy)
│   └── fuzzy.py                    # NOVO: FuzzyMatcher (compacto, alinhamento, por palavra, tentativas)
├── config/keys.py                  # + fuzzy.enabled, fuzzy.threshold
├── search/
│   ├── worker.py                   # exato (camada, OCR) → aproximado (camada, OCR)
│   ├── extract_pipeline.py         # repassa limiar; preenche RunReport.fuzzy*
│   └── config_admin.py             # ExtractRequest/ExtractSettings + tabela do R8
├── export/writer.py                # divide por tipo; subpasta aproximados\ sob demanda
├── report/
│   ├── csv_report.py               # colunas tipo e similaridade; arquivo_gerado relativo
│   └── console.py                  # linhas de exatas/aproximadas e informativas; --dry-run
└── cli/app.py                      # --fuzzy, --no-fuzzy, --fuzzy-threshold

tests/
├── unit/matching/test_fuzzy.py
├── unit/export/test_writer_fuzzy.py
├── unit/report/test_fuzzy_report.py
├── unit/search/test_config_admin.py   # + tabela do R8
├── integration/test_extract_fuzzy.py
├── architecture/test_core_dependencies.py  # + rapidfuzz
└── benchmark/test_throughput.py        # + medição com --fuzzy

docs/adr/0013-*.md, docs/ARQUITETURA.md, docs/CLI.md, README.md, CHANGELOG.md, docs/ROADMAP.md
```

**Structure Decision**:
- **Comparador:** a busca aproximada é um comparador do filtro `matching` (`matching/fuzzy.py`), que é o lugar já reservado a ela na ARQUITETURA §3. Ele só lê texto e devolve `Match`.
- **Ordem exato → aproximado:** fica no worker (`search`), que já decide entre camada e OCR. Assim o `matching` não precisa conhecer a existência de dois textos.
- **Divisão por tipo:** fica no `Exporter`, o único ponto que grava PDFs. O relatório e o console só leem `Match.kind` e `Match.similarity`.
- **Regras de opções e chaves:** seguem o padrão da 009 (`config_admin` e `KEYS`), como prevê o `CONTRIBUTING.md`.
