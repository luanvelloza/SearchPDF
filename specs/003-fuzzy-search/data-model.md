# Data Model: Busca aproximada (`--fuzzy`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Research**: [research.md](research.md)

Os campos novos ficam em `spdf/shared/contracts.py`; o comparador novo, em `spdf/matching/fuzzy.py`; as regras de opções, em `spdf/search/config_admin.py`. Todo campo novo tem um padrão que reproduz a 0.4.0 (FR-001).

---

## MatchKind (`shared/contracts.py`)

Enum com `EXACT = "exato"` e `APPROXIMATE = "aproximado"`. O valor é o texto da coluna `tipo` do relatório.

## Match (campos novos)

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `kind` | `MatchKind` | `EXACT` | `APPROXIMATE` só quando a página não foi encontrada como exata em nenhum dos seus textos (camada e OCR) (FR-006) |
| `similarity` | `int` | `100` | 0–100. Exatos: 100. Aproximados: a similaridade das formas compactas ([R2](research.md#r2-algoritmo)), ≥ limiar; 100 quando a diferença é só de espaço ou de conectivo |

O `snippet` (já existente) é o trecho **original** da página que corresponde ao candidato aprovado. O `via_ocr` (já existente) indica de qual texto veio.

## ExportResult (campo novo)

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `approximate` | `bool` | `False` | `True` quando o PDF foi gravado em `aproximados\` |

## ExtractOptions (campos novos)

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `fuzzy` | `bool` | `False` | A busca aproximada está ligada nesta execução |
| `fuzzy_threshold` | `int` | `85` | 0–100 ([R8](research.md#r8-opções-e-configuração)); só tem efeito com `fuzzy` |
| `fuzzy_source` | `str \| None` | `None` | `"cli"` ou `"config"` quando `fuzzy` (linha do resumo, FR-019) |
| `fuzzy_skipped` | `str \| None` | `None` | Por que a busca aproximada **ligada pela configuração** foi desligada pela opção digitada: `"exact"` ou `"regex"` (FR-017). Decidido pelo `config_admin` |

## RunReport (campos novos)

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `fuzzy` | `bool` | `False` | A busca aproximada rodou nesta execução (muda o texto da linha de encontrados) |
| `fuzzy_from_config` | `bool` | `False` | Veio de `fuzzy.enabled` |
| `fuzzy_skipped` | `str \| None` | `None` | Motivo da linha informativa: `"exact"` ou `"regex"` (repassados do `ExtractOptions`), ou `"short_term"`, decidido pelo pipeline quando o termo tem letras mas menos de 3 (FR-007), qualquer que seja a origem da busca aproximada (`--fuzzy` ou `fuzzy.enabled`). Termo só com números: `None`, sem linha |

As contagens de aproximadas (páginas e PDFs) são **derivadas** de `matches`. Não há campo duplicado.

---

## NormalizedText (`matching/normalize.py`)

Texto de uma página normalizado uma vez e reaproveitado pela busca exata e pela aproximada ([R3](research.md#r3-onde-o-texto-normalizado-é-calculado)).

| Campo | Tipo | Regra |
|---|---|---|
| `text` | `str` | Texto original da página |
| `norm` | `str` | Forma normalizada (001) |
| `index` | `list[int]` | Posição no `text` de cada caractere de `norm` |

---

## FuzzyMatcher (`matching/fuzzy.py`)

| Elemento | Regra |
|---|---|
| `CONNECTORS` | `{"de", "da", "do", "das", "dos", "e"}` (FR-003b) |
| `MIN_LETTERS` | `3`: abaixo disso, `fuzzy_applicable(termo)` é falso (FR-007). `fuzzy_skip_reason(termo)` devolve `"short_term"` se o termo tem alguma letra, ou `None` se é só números e pontuação |
| `MAX_ATTEMPTS` | `5` candidatos por página ([R4](research.md#r4-iscas-na-mesma-página)) |
| Tolerância por palavra | 0 se a palavra tem dígito (FR-004); 1 até 5 letras; 2 acima (FR-003a); inversão de vizinhas = 1 |
| `match(page_text, normalized) -> Match \| None` | Devolve um `Match` com `kind=APPROXIMATE`, `similarity` e `snippet` original, ou `None` |

Funções públicas do filtro `matching` (`matching/__init__.py`):
- `build_fuzzy_matcher(target, threshold)`;
- `fuzzy_applicable(target) -> bool`;
- `fuzzy_skip_reason(target) -> str | None`.

---

## Regras de opções (`search/config_admin.py`)

| Entidade | Campos novos | Uso |
|---|---|---|
| `ExtractRequest` | `fuzzy: bool`, `no_fuzzy: bool`, `fuzzy_threshold: int \| None`, `exact: bool`, `regex: bool` | O que foi digitado nesta execução |
| `ExtractSettings` | `fuzzy: bool`, `fuzzy_source: str \| None`, `fuzzy_threshold: int`, `fuzzy_skipped: str \| None` | Valores em vigor, tabela do [R8](research.md#r8-opções-e-configuração) |

## Chaves de configuração novas (`config/keys.py`)

| `name` | `kind` | `default` | Faixa | `cli_option` |
|---|---|---|---|---|
| `fuzzy.enabled` | `bool` | `false` | sim/não | `--fuzzy` / `--no-fuzzy` |
| `fuzzy.threshold` | `int_range` | `85` | 0 a 100 | `--fuzzy-threshold` |

Descrições na listagem do `spdf config`:
- `fuzzy.enabled`: "Ligar a busca aproximada em toda busca (desligue numa busca com --no-fuzzy)".
- `fuzzy.threshold`: "Similaridade mínima da busca aproximada (0 a 100)".
