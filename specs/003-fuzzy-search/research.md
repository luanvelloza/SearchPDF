# Research: Busca aproximada (`--fuzzy`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-03

Sondagens executadas em 2026-12-03 num ambiente virtual descartável (Windows 11, Python 3.14.2), com um protótipo do algoritmo. As páginas de desempenho são **sintéticas**: ~3.300 caracteres com o vocabulário de um recibo. Os nomes com erro imitam os erros de OCR vistos na 002.

---

## R1. Biblioteca de similaridade

**Decisão:** `rapidfuzz` ≥ 3.14 como **dependência obrigatória** do núcleo. Ela é importada **só quando a busca aproximada está ligada**, para não pesar nas outras buscas (SC-004).

| Item | Resultado |
|---|---|
| Versão testada | 3.14.7 |
| Licença | **MIT** |
| Dependências obrigatórias | Nenhuma (`numpy` só no extra `all`, que não usamos) |
| Espaço em disco | 6,1 MB |
| Wheel para Python 3.14 no Windows | Sim (instalação sem compilar) |
| Funções usadas | `fuzz.partial_ratio_alignment`, `fuzz.ratio`, `distance.Levenshtein.opcodes`, `distance.OSA.distance` |

**Justificativa:**
- Implementada em C++, rápida o bastante para 1 milhão de páginas (R5).
- Licença compatível com MIT, sem dependências transitivas.
- Já estava prevista na ARQUITETURA §10.

**Por que obrigatória e não extra opcional:** a busca aproximada é parte da busca, não um motor externo como o OCR. Um extra `[fuzzy]` obrigaria o usuário a instalar algo para usar uma opção do próprio `extract`. Os 6 MB não pesam no "núcleo enxuto" (Princípio IV fala de programas externos, e esta é uma biblioteca instalada pelo pip).

**Alternativas:**
- `difflib`, da biblioteca padrão: sem alinhamento parcial eficiente e ~50× mais lento.
- `python-Levenshtein`: licença GPL, proibida pela constituição.
- `jellyfish`: só distâncias, sem busca de trecho dentro da página.

## R2. Algoritmo

**Decisão:** comparar uma forma **compacta** do termo e da página, depois validar palavra por palavra.

1. **Busca exata primeiro:** o `NormalizedMatcher` da 001 roda como hoje. Se acha, a página é **exata** e a busca aproximada nem roda (FR-006).
2. **Formas compactas:**
   - normalizar como na 001 (sem acentos e sem diferença de maiúsculas, R3 da 001);
   - separar em palavras e **remover os conectivos** `de`, `da`, `do`, `das`, `dos` e `e` (FR-003b);
   - juntar as palavras restantes **sem espaço**.

   Assim, "Ma ria Jose" e "MariaJose" ficam iguais a "mariajose" (FR-005).
3. **Candidato:** `partial_ratio_alignment(termo, página, score_cutoff=limiar)` acha o trecho mais parecido da página compacta.
4. **Ajuste às palavras:** o trecho é estendido até as bordas das palavras da página que ele toca, e a similaridade final é `ratio(termo, trecho estendido)`. Isso impede que "jose" seja aceito dentro de "josefa".
5. **Validação por palavra (FR-003a, FR-004):**
   - o alinhamento (`Levenshtein.opcodes`) diz qual pedaço do trecho corresponde a cada palavra do termo;
   - cada par é comparado com `OSA.distance`, em que a inversão de letras vizinhas conta 1;
   - tolerância: **0** para palavra com dígito, **1** até 5 letras, **2** acima.
6. **Iscas:** se o melhor candidato reprova na regra por palavra, ele é apagado da página (trocado por espaços) e a busca recomeça. São até 5 tentativas por página (R4).
7. **Termo curto:** com menos de 3 letras no total (fora conectivos), não há busca aproximada (FR-007).

**Validação com os casos da spec**, buscando "maria jose da silva" e o limiar 85:

| Texto na página | Esperado | Protótipo |
|---|---|---|
| MARlA JOSE DA SlLVA | aproximado | ✅ 86% |
| MARIA JOSE DA SOUZA | fora | ✅ fora (Silva/Souza reprova por palavra) |
| Maria José Silva / Maria José de Silva | aproximado | ✅ 100% |
| MariaJose da Silva / Ma ria Jose da Silva | aproximado | ✅ 100% |
| Mraia Jose da Silva | aproximado | ✅ 93% |
| "maria jose 4471" em MARlA JOSE 4471 | aproximado | ✅ 92% |
| "maria jose 4471" em MARIA JOSE 4472 | fora | ✅ fora (dígito exige igualdade) |
| "luiz carlos" em Luis Carlos | aproximado | ✅ 90% |
| "jose" em Josefa Lima | fora | ✅ fora |
| "jo" | sem busca aproximada | ✅ |

**Similaridade (o número do relatório):** é a do passo 4, de 0 a 100, sobre as formas compactas. Por isso uma diferença só de espaço ou de conectivo dá **100%**, mas continua **aproximada**, porque não é o texto como buscado (decisão da spec).

**Alternativas:**
- Comparar palavra a palavra com janelas de tamanho fixo: não tolera palavras juntadas ou separadas pelo OCR.
- `token_set_ratio`: ignora a ordem e aceitaria "Silva Maria".
- Só a similaridade do termo inteiro: deixaria passar "Souza" (spec, clarificação 2).

## R3. Onde o texto normalizado é calculado

**Decisão:** o `FuzzyMatcher` recebe a página já normalizada pela busca exata, um objeto com o texto e o mapa de índices, para não normalizar duas vezes.

**Justificativa:** no protótipo, a normalização custa 0,54 ms dos 0,77 ms por página. Reaproveitá-la quase anula o custo extra da busca aproximada.

## R4. Iscas na mesma página

**Problema:** `partial_ratio_alignment` devolve só o **melhor** trecho. Numa página com "MARIA JOSEFA DA SILVA" (dependente) e "MARlA JOSE DA SlLVA" (o funcionário), o melhor trecho é o da Josefa (93%), que reprova na regra por palavra. Sem tratamento, o funcionário se perderia.

**Decisão:** apagar o candidato reprovado e procurar de novo, até **5** tentativas por página.

**Medido:** sem nova tentativa, a página é perdida; com uma, o funcionário é encontrado com 86%.

**Justificativa:** o limite de 5 mantém o custo previsível. Uma página com mais de 5 iscas acima do limiar é improvável e, no pior caso, a página só deixa de aparecer como aproximada; nunca aparece errada.

## R5. Desempenho

| Medição (1 processo) | Resultado |
|---|---|
| Normalização de uma página (já feita hoje) | 0,54 ms |
| Busca aproximada completa por página (sem reaproveitar a normalização) | 0,77 ms |
| Estimativa: 1 milhão de páginas, 14 processos, só a parte aproximada | ~1 minuto |

- **SC-005** (1 milhão de páginas em ≤ 30 min com `--fuzzy`): folga grande. A leitura dos PDFs continua sendo o custo principal (~3 min por 1 milhão de páginas, benchmark da 001).
- **SC-004** (sem `--fuzzy`, ≤ 5% mais lento): o `rapidfuzz` não é importado, e o caminho exato não muda. O benchmark existente verifica.

## R6. Saída: pasta `aproximados\` e nomes

**Decisão:** o `Exporter` separa as páginas de cada `FileResult` por tipo:
- as **exatas** são exportadas na pasta da execução, como hoje;
- as **aproximadas**, em `<pasta da execução>\aproximados\`, criada na primeira gravação aproximada, com a mesma checagem do `InputGuard`.

**Nomes:** a regra de nomes e o ` (2)` usam a função `candidates()` já existente. Como ela verifica colisão **dentro da pasta de destino**, a numeração de repetidos fica naturalmente independente em cada pasta (FR-009).

**Outros pontos:**
- **`ExportResult.output_path`** guarda o caminho completo. O relatório escreve o caminho **relativo à pasta da execução** (`aproximados\ponto-maria-jose.pdf`).
- **`--per-page`:** a mesma divisão, com um PDF por página em cada pasta.
- **Ordem:** a exportação continua em ordem de origem; para cada arquivo, as exatas são gravadas antes das aproximadas.

## R7. Relatório e resumo

**Relatório:** duas colunas no fim, `tipo` e `similaridade`, como o `via_ocr` da 002. Elas existem sempre:
- sem `--fuzzy`, todas as linhas `ok` têm `exato` e `100%`;
- nas linhas de não verificado, ficam vazias.

**Resumo** (linhas novas, todas também com `--quiet`):
- Com a busca aproximada ligada, a linha de encontrados passa a dizer `páginas exatas`. Sem ela, o texto da 0.4.0 não muda (FR-001).
- `⚠ N páginas aproximadas em M PDFs, revisar em aproximados\` quando houver aproximadas.
- `ℹ Busca aproximada ligada pela configuração (fuzzy.enabled). Para desligar nesta busca: --no-fuzzy`, quando for o caso.
- `ℹ Busca aproximada desligada nesta busca: não combina com --exact` (ou `--regex`), quando ela veio da configuração (FR-017).
- `ℹ Busca aproximada não se aplica a termos com menos de 3 letras`, quando o termo tem letras mas menos de 3 (FR-007). Termo só com números: sem linha, porque números são sempre exatos e um aviso a cada busca por CPF com `fuzzy.enabled` seria ruído.

**`--dry-run`:** as páginas aproximadas aparecem como `p. 5 (aprox. 89%)`.

## R8. Opções e configuração

**Decisão:**
- **Chaves:** declarar `fuzzy.enabled` (`bool`, padrão `false`, opção `--fuzzy`) e `fuzzy.threshold` (`int_range` de 0 a 100, padrão 85, opção `--fuzzy-threshold`) em `KEYS`, seguindo o `CONTRIBUTING.md`.
- **Regras de combinação:** ficam no `effective_extract_settings`, ao lado das regras do OCR:

| `--fuzzy` | `--no-fuzzy` | `fuzzy.enabled` | `--exact`/`--regex` | Busca aproximada | Observação |
|---|---|---|---|---|---|
| sim | sim | qualquer | qualquer | — | Erro de uso (2) |
| sim | não | qualquer | sim | — | Erro de uso (2): não combinam |
| sim | não | qualquer | não | ligada (`cli`) | |
| não | sim | qualquer | qualquer | desligada | `--fuzzy-threshold` → erro de uso |
| não | não | `true` | não | ligada (`config`) | Linha no resumo |
| não | não | `true` | sim | desligada | Linha no resumo explicando (FR-017) |
| não | não | `false` | qualquer | desligada | `--fuzzy-threshold` → erro de uso |

**Mensagens no estilo das do OCR:**
- `--fuzzy-threshold só pode ser usado junto com --fuzzy.`;
- `--fuzzy-threshold não pode ser usado com --no-fuzzy.`;
- `--fuzzy e --no-fuzzy não podem ser usados juntos.`;
- `--fuzzy e --exact não podem ser usados juntos.` (idem para `--regex`);
- `--fuzzy-threshold fora da faixa permitida (0 a 100).`

**Para isso**, o `ExtractRequest` ganha `fuzzy`, `no_fuzzy`, `fuzzy_threshold`, `exact` e `regex`.

## R9. Contratos entre os módulos

**Decisão:**
- **`Match`:** ganha `kind` (`MatchKind.EXACT` ou `MatchKind.APPROXIMATE`, padrão exato) e `similarity` (`int`, padrão 100). Os campos têm padrão, então o código existente continua valendo.
- **Worker:** recebe o limiar (ou `None`) e, por página, faz exato na camada → exato no OCR → aproximado na camada → aproximado no OCR. Entre as duas aproximadas, fica a de maior similaridade, e o `via_ocr` indica de qual texto veio.
- **Camadas:** os contratos do import-linter não mudam. O `matching` continua um filtro independente, e o `FuzzyMatcher` fica em `matching/fuzzy.py`.

## R10. Teste de aprovação com páginas reais (SC-006)

**Decisão:** novo `scripts/fuzzy_approval.py`, no mesmo formato do `ocr_approval.py`:
- usa a mesma pasta de PDFs e o mesmo `gabarito.csv` (`arquivo;pagina;nome`);
- para cada linha do gabarito, roda o OCR (motor padrão, orientação automática) e mede se o nome foi encontrado **exato**, **aproximado** (com o limiar padrão e também com 80 e 90) ou **não encontrado**;
- conta também os **falsos positivos**: páginas do lote em que um nome do gabarito aparece como aproximado sem estar no gabarito daquela página;
- **imprime só números**, sem nomes nem texto (LGPD).

**Justificativa:** reaproveita o lote de páginas reais da 002. Também mostra, com dados, se o limiar padrão (85) é adequado.

## R11. Estratégia de testes

- **Unidade (`tests/unit/matching/test_fuzzy.py`):** os casos da tabela do R2, parametrizados, mais:
  - a isca (R4);
  - limiar na borda (exatamente 85);
  - termo curto e termo só de conectivos;
  - palavra com dígito e letras (`A1234`);
  - acentos e maiúsculas;
  - snippet com o texto original;
  - a similaridade de 100% para diferenças só de espaço ou conectivo.
- **Unidade (worker e exportação):**
  - exato vence aproximado na mesma página (camada e OCR);
  - separação das pastas, numeração independente e `--per-page`.
- **Unidade (relatório e console):** colunas novas, linhas do resumo e marcação do `--dry-run`.
- **Unidade (`config_admin`):** a tabela do R8, parametrizada.
- **Integração (`tests/integration/test_extract_fuzzy.py`):** PDFs com texto (rápidos) e um com OCR. Cobre a pasta `aproximados\`, o relatório, os códigos de saída, `fuzzy.enabled` com `--no-fuzzy` e o `--dry-run`. A integridade da entrada é verificada em todos.
- **Arquitetura:** `rapidfuzz` entra em `CORE_DEPENDENCIES` do `test_core_dependencies.py`.
- **Benchmark:** o `test_throughput.py` ganha uma medição com `--fuzzy` (SC-005) e mantém a referência sem ele (SC-004).
