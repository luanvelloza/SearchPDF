# Research: OCR opcional com motores plugáveis e cache

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-11-25

Sondagens executadas em 2026-11-25 num ambiente virtual descartável (Windows 11, Python 3.14.2, 14 núcleos). As páginas de teste são **sintéticas**: recibos de ponto com nomes acentuados, renderizados a 300 dpi e degradados como um escaneamento (rotação de ±1,2°, desfoque e ruído). Documentos reais costumam ser piores; a qualidade real é medida no teste de aprovação (R13).

---

## R1. RapidOCR: instalação, licenças, desempenho

**Decisão:** motor **alternativo** `rapidocr`, usando `rapidocr` 3.10 e `onnxruntime` 1.32, oferecido como extra opcional `spdf[rapidocr]`. Era o padrão na decisão inicial, até o R3.

**Medições:**

| Item | Resultado |
|---|---|
| Espaço em disco adicional | **~287 MB** (onnxruntime, opencv-python-headless, numpy, shapely, pillow...) |
| Modelos | **Incluídos no pacote** (PP-OCRv6 det/rec small + classificador): funciona offline, sem download |
| Carga do modelo | 0,35 a 4,8 s (a 1ª vez é mais lenta) |
| Acerto (5 páginas sintéticas) | **5/5** nomes; **5/5 com acentos exatos** (`ARAÚJO`, `CONCEIÇÃO`, `MARÇO`) |
| Tempo | **~2,6 s/página** a 300 dpi, 1 processo |
| Memória | Processo com o motor carregado: ~320 MB |

**Licenças da árvore de dependências:** todas permissivas (MIT, BSD, Apache-2.0, PSF, MIT-CMU), **exceto `certifi` e `tqdm` (MPL-2.0)**, que entram como dependências indiretas.
- A MPL-2.0 é um copyleft **fraco, por arquivo**: só obriga a abrir modificações feitas nos próprios arquivos desses pacotes.
- Usá-los sem modificação, como dependências instaladas pelo pip, é compatível com distribuir o `spdf` sob MIT.
- A constituição proíbe "copyleft (GPL, AGPL)" e não cita a MPL. Ver a nota no Constitution Check do [plan.md](plan.md).

**Alternativas:** o pacote antigo `rapidocr-onnxruntime` 1.2.3 (descontinuado em favor do `rapidocr` 3.x).

## R2. OCR do Windows: viabilidade

**Decisão:** motor **padrão** `windows` (ver R3), usando os pacotes `winrt-Windows.Media.Ocr`, `winrt-Windows.Graphics.Imaging`, `winrt-Windows.Storage.Streams`, `winrt-Windows.Foundation` e `winrt-Windows.Globalization` (todos MIT), oferecido como extra opcional `spdf[windows-ocr]`.

**Medições:**

| Item | Resultado |
|---|---|
| Espaço em disco adicional | **~2 MB** (o motor é do próprio Windows) |
| Idiomas disponíveis nesta máquina | `pt-BR` |
| Acerto (mesmas 5 páginas) | **5/5**; **5/5 com acentos exatos** |
| Tempo | **~0,20 s/página** a 300 dpi, 1 processo |
| Memória adicional | ~8 MB |
| Processos paralelos | Funciona em 4 processos simultâneos (testado) |
| Limite de imagem | `OcrEngine.max_image_dimension` = 10.000 px (A4 a 300 dpi = 2.480 × 3.508 px, dentro) |

**Uso:**
- a página renderizada em RGBA vira um `SoftwareBitmap` (`create_copy_from_buffer`, `RGBA8`, alfa pré-multiplicado);
- `recognize_async` é executado com `asyncio.run`;
- a disponibilidade é verificada em `OcrEngine.available_recognizer_languages`, procurando uma tag `pt-*`.

**Sem o idioma:** a instrução ao usuário é "Configurações → Hora e idioma → Idioma e região → Português (Brasil) → Opções de idioma → instalar o reconhecimento óptico de caracteres". Ou, como administrador, `Add-WindowsCapability -Online -Name "Language.OCR~~~pt-BR~0.0.1.0"`.

## R3. Motor padrão: OCR do Windows

Nas páginas sintéticas, o OCR do Windows teve **o mesmo acerto** do RapidOCR (5/5, com acentos) e foi **~13× mais rápido**, com ~8 MB de memória contra ~290 MB, e ~2 MB de instalação contra ~287 MB.

**Decisão** (do usuário, após esta pesquisa; registrada na spec):
- **`windows` é o motor padrão; `rapidocr` é a alternativa** para escaneados difíceis.
- **Sem troca automática:** se o padrão não estiver pronto (ex.: falta o idioma português), a execução é recusada com instruções (instalar o idioma ou usar `--ocr-engine rapidocr`). Trocar em silêncio deixaria resultados diferentes entre máquinas sem que ninguém percebesse (Princípio III).
- **Revisão:** o teste de aprovação (R13) continua comparando os dois motores nas páginas reais. Se o RapidOCR for muito superior, o padrão pode ser revisto. Na 009, cada usuário poderá fixar o seu.

**Alternativas:** manter o RapidOCR como padrão (mais pesado e mais lento, sem ganho de acerto medido).

## R4. Mecanismo de plugins

**Decisão:**
- **Descoberta:** os motores são descobertos por **entry points** (grupo `spdf.ocr_engines`), lidos com `importlib.metadata.entry_points`, da biblioteca padrão.
- **Motores embutidos:** são declarados no próprio `pyproject.toml` do `spdf`. Os imports pesados (`rapidocr`, `winrt`) só acontecem dentro dos métodos do motor. Assim, sem o extra instalado, o motor **aparece** no `check-ocr` com o estado "não instalado: `pip install spdf[windows-ocr]`" (ou `spdf[rapidocr]`).
- **Motores de terceiros:** usam o mesmo grupo de entry points.
- **Contrato do plugin:** definido em `spdf/shared/ocr.py` (ver [contracts/ocr-plugin-api.md](contracts/ocr-plugin-api.md)), com `OCR_API_VERSION = 1`.
- **Robustez:** um motor com `api_version` diferente, ou cujo carregamento lança erro, aparece no `check-ocr` como recusado, com o motivo, e nunca derruba o programa.

**Alternativas:**
- registro manual numa lista fixa: não permite motores de terceiros;
- pacotes separados por motor: opção B, descartada na conversa por custo de manutenção.

## R5. Seleção das páginas para OCR

**Decisão:**
- **(a/b)** OCR quando `len(texto.strip()) < --ocr-min-chars` (padrão 50; 0 é aceito e significa "só páginas totalmente vazias").
- **`--ocr-force`:** soma a área de cada objeto-imagem da página (`page.get_objects(filter=(FPDF_PAGEOBJ_IMAGE,))` → `obj.get_bounds()`), recortada aos limites da página, e divide pela área da página, com teto de 100%. Se o resultado for ≥ 0,80, a página passa pelo OCR mesmo com texto.
- Sobreposições podem superestimar a cobertura, o que é aceitável para uma heurística opcional.
- Na sondagem, uma página escaneada com rodapé de texto deu **100% de cobertura**, com 64 caracteres de texto.

## R6. Renderização da página

**Decisão:**
- **Escala:** `page.render(scale=dpi/72)` com `--ocr-dpi` (padrão 300, faixa aceita 72 a 600).
- **Formato:** saída em RGBA (`force_bitmap_format` BGRA + `rev_byteorder=True`), entregue ao motor como `PageImage` (bytes, largura, altura, dpi). O núcleo não precisa de numpy nem de pillow.
- **Limite de dimensão:** o lado maior da imagem é limitado ao **menor** valor entre um teto global de 10.000 px (que vale para qualquer motor, inclusive os que não declaram limite, como o rapidocr) e o `max_dimension` do motor. A escala é reduzida proporcionalmente. Sem o teto global, uma página A0 a 300 dpi geraria ~560 MB de imagem.
- **Memória:** uma página A4 a 300 dpi em RGBA ocupa ~35 MB, por pouco tempo.

## R7. Cache

**Decisão:**
- **Arquivo:** SQLite em `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3`. A variável `SPDF_CACHE_DIR` substitui a pasta, para os testes e para uso avançado; ela é validada pelo `InputGuard`, nunca dentro da entrada.
- **Esquema:** ver [data-model.md](data-model.md#ocrcacheentry).
  - Chave primária: `(path, page, engine)`. O `path` é o caminho absoluto com `normcase`.
  - Colunas de validade: `size`, `mtime_ns` e `dpi`.
  - Colunas de controle: `text`, `bytes` e `last_used`.
- **Concorrência:** modo WAL e `busy_timeout` de 30 s. **Os workers leem e gravam diretamente**, com um commit por página reconhecida. Na sondagem, 4 processos × 200 commits rodaram em 0,74 s, sem erro de trava. O commit por página garante que um Ctrl+C não perca o que já foi lido (FR-018).
- **Reaproveitamento:** uma entrada é usada se `size`, `mtime_ns` e `dpi` coincidirem. Caso contrário, o OCR é refeito e a entrada é **substituída** (`INSERT OR REPLACE`, FR-015).
  - O `last_used` dos acertos é atualizado em lote, uma transação por arquivo.
  - `--no-cache` pula a leitura, mas grava.
- **Teto (FR-017a):** ao fim da execução, o processo principal verifica o espaço.
  - Se o **tamanho do arquivo** (banco + WAL) passar de 1 GiB, apaga as entradas de menor `last_used` e roda `wal_checkpoint(TRUNCATE)` e `VACUUM`, **repetindo até que o tamanho do arquivo depois do `VACUUM`** fique em ≤ 90% do teto. A folga evita limpezas a cada execução.
  - O critério é o tamanho real em disco, e não a soma do tamanho dos textos, porque a sobrecarga do SQLite (índice, páginas parcialmente cheias) pode passar de 10%. A sondagem confirmou que, sem `VACUUM`, o arquivo não encolhe.
  - A soma de `bytes` serve só para estimar quantas entradas apagar em cada rodada.
- **`clear-cache`:** apaga os arquivos do banco (`.sqlite3`, `-wal` e `-shm`) e informa o espaço liberado.
- **Não cifrado** (decisão do clarify).

**Alternativas:**
- arquivos por PDF: fragmentado e difícil de limitar;
- gravação só pelo processo principal: exigiria devolver todo o texto do OCR pelos pipes, sem ganho real, já que o SQLite aguenta a concorrência.

## R8. Paralelismo e memória com OCR

**Decisão:**
- **Limite de processos por motor:** cada motor declara um atributo opcional `max_workers` (contrato do plugin). Com `--ocr`, o número de processos é `min(--workers, motor.max_workers)`, ou só `--workers` se o motor não declarar limite.
  - **`windows`:** sem limite. A memória é desprezível; com 14 núcleos, ~14 × 5 ≈ 70 páginas/s.
  - **`rapidocr`:** `max_workers = 4`. São ~320 MB × 4 ≈ 1,3 GB, dentro de uma máquina de 8 GB (SC-004).
- **Carga do motor:** ocorre **uma vez por processo**, sob demanda (só se alguma página precisar de OCR).
- **Sem `--ocr`:** o comportamento e o número de processos são os da 0.2.0 (SC-003).

## R9. Mudanças nos contratos de dados

**Decisão:** ver [data-model.md](data-model.md).
- `ExtractOptions` ganha `ocr`, `ocr_engine`, `ocr_min_chars`, `ocr_dpi`, `ocr_force` e `use_cache`.
- `TextSource` ganha `OCR`.
- `Match` ganha `via_ocr`.
- `FileResult` e `RunReport` ganham contadores de OCR e a lista de `OcrPageFailure`.
- `FailureReason` ganha `OCR_ERROR`.
- Novo módulo `shared/ocr.py` com o contrato dos plugins.

## R10. Interface de linha de comando

**Decisão:** ver [contracts/cli-ocr.md](contracts/cli-ocr.md).
- **Novas opções no `extract`:** `--ocr`, `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi` e `--no-cache`.
- **Novos subcomandos:** `check-ocr` e `clear-cache`, sem atalho.
- **Camadas:** o `cli` continua importando só `search` e `shared`. O `search` expõe `ocr_status()`, `clear_ocr_cache()` e valida o motor antes de começar.

## R11. Empacotamento

**Decisão:** novos extras no `pyproject.toml`:

| Extra | Conteúdo |
|---|---|
| `rapidocr` | `rapidocr>=3.10`, `onnxruntime>=1.32` |
| `windows-ocr` | os 5 pacotes `winrt-*`, com marcador `sys_platform == 'win32'` |
| `ocr` | os dois |
| `dev` | inclui `ocr`, para os testes |

Os entry points dos dois motores são declarados em `[project.entry-points."spdf.ocr_engines"]`.

## R12. Estratégia de testes

**Decisão:**
- **Unidade:** registro de motores com um motor falso injetado, seleção de páginas, cobertura de imagem, cache (validade, substituição, teto e descarte, `clear`), renderização e verificação da versão da API.
- **Integração:**
  - o `spdf e --ocr` de ponta a ponta usa o **motor `windows`** na maioria dos testes (rápido) e **um teste com `rapidocr`**;
  - os PDFs escaneados sintéticos são gerados pelo `tests/pdf_factory.py` (texto → imagem → PDF);
  - a pasta do cache fica isolada por `SPDF_CACHE_DIR`;
  - a fixture de integridade continua valendo.
- **Pulos:** testes que dependem de um motor indisponível são **pulados com motivo** (ex.: máquina sem pt-BR).
- **Benchmark:** passa a medir páginas/s com OCR e a segunda passada com cache (SC-002).

## R13. Teste de aprovação (SC-001) sem expor dados

**Decisão:**
- **Script:** `scripts/ocr_approval.py <pasta> <gabarito.csv>`.
  - O gabarito é um CSV `arquivo;pagina;nome` preenchido pelo usuário, com as páginas em que cada funcionário aparece.
  - O script roda **todos os motores disponíveis** em cada página e imprime **apenas métricas**, motor por motor: páginas, nomes encontrados (%), com acentos exatos (%), segundos por página e falhas.
  - Ele **não imprime nem grava** nomes, textos ou imagens.
- **Fluxo:** o usuário roda no escritório e cola aqui só a tabela de métricas.
- **Critério:** ≥ 90% de nomes encontrados com o motor padrão (SC-001).

## R15. Orientação do conteúdo (ajuste após o teste de aprovação real)

**Contexto:** no escritório, o teste de aprovação deu windows **0/9** e rapidocr **5/9**. As folhas são digitalizadas em pé, mas o formulário está deitado: o conteúdo está girado 90° no sentido horário (o topo do formulário fica do lado direito da folha).

**Sondagem** (2026-11-26; 4 recibos sintéticos em paisagem, girados no sentido horário dentro de uma folha A4 em pé, com ruído e desfoque):

| Motor | Renderização sem giro | Girada 90° (lado errado) | Girada 270° (corrige o giro horário) |
|---|---|---|---|
| windows | **0/4 nomes, 0 palavras** (reproduz o 0% real) | 0/4; 29–42 "palavras" de lixo (`leuop aseq opqes` = "adicional base salário" invertido) | **4/4 nomes**, 45–46 palavras |
| rapidocr | 4/4 | 4/4 | 4/4 |

**Decisões:**
- **Girar no núcleo, não no motor.** O `render_page` aceita `rotation` (0/90/180/270, sentido horário do PDFium), então a correção vale para qualquer motor, inclusive plugins.
- **Mapeamento:** `--ocr-rotate` descreve **como o conteúdo aparece girado** na folha, e o núcleo gira a imagem no sentido contrário:

  | Opção | Giro da imagem |
  |---|---|
  | `cw` | 270° |
  | `ccw` | 90° |
  | `180` | 180° |
  | `none` | 0° |

- **Critério de "texto bom":** **palavras conhecidas do português**. Contar palavras não basta, porque o texto invertido gera muitas palavras de lixo. Usa-se um léxico embutido (~200 palavras comuns e de documentos de RH, sem acento).
  - A pontuação é o número de palavras do texto (normalizado) que estão no léxico.
  - A orientação é aceita com pontuação ≥ 3. Senão, ficam as de maior pontuação; no empate, a de mais letras.
- **Ordem adaptativa:** a ordem inicial é `cw → none → ccw → 180`, porque o caso do usuário vem primeiro. Cada processo conta quantas vezes cada orientação foi aceita e passa a tentar primeiro a mais aceita. Na prática, ~1 OCR por página num arquivo homogêneo (SC-009).
- **Cache:** a opção de giro pedida (`auto`, `cw`...) entra na validade da entrada. O banco ganha `PRAGMA user_version = 2`; um cache de versão anterior é recriado (o cache é descartável).
- **Script de aprovação:** usa a mesma rotina de orientação e ganha:
  - `--dpi`;
  - `--diagnostico`, que imprime, por linha do gabarito, só números: caracteres lidos, pontuação do léxico, orientação escolhida, semelhança máxima com o nome (%), primeiro nome e sobrenome encontrados (sim/não). Nunca imprime nomes ou texto.

**Alternativas:**
- detecção pela proporção da imagem (não funciona: a folha é retrato nos dois casos);
- pedir ao motor o ângulo (o OCR do Windows só estima inclinações pequenas);
- girar sempre nas 4 orientações (4× mais lento).

## R14. Versão

**Decisão:** `0.3.0` (funcionalidade nova compatível; constituição 2.2.0).
