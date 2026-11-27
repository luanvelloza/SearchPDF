# Research: Extrair páginas por termo (`spdf extract`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-11-24

Pesquisa da Fase 0. Cada item segue o formato **Decisão / Justificativa / Alternativas**. Onde houve medição, os números vêm de uma sondagem executada em 2026-11-24 nesta máquina (Windows 11, 14 núcleos, Python 3.14.2), num ambiente virtual descartável, com PDFs sintéticos gerados por reportlab.

---

## R1. Versão do Python e compatibilidade das dependências

**Decisão:** desenvolver em **Python 3.14** (já instalado). Declarar `requires-python = ">=3.12"`.

**Justificativa:** todas as dependências instalaram como *wheels* binários no 3.14, sem compilação:

| Pacote | Versão testada | Licença |
|---|---|---|
| pypdfium2 | 5.15.2 (PDFium 159.0.8149.0) | Apache-2.0 / BSD-3-Clause |
| typer | 0.29.2 | MIT |
| rich | 15.0.0 | MIT |
| pytest | 9.2.0 | MIT |
| import-linter / grimp | 2.17 / 3.20 | BSD-2-Clause |
| reportlab *(só testes)* | 5.1.1 | BSD |

O mínimo 3.12 vem de `os.DirEntry.is_junction()` (R7). Todas as licenças são compatíveis com MIT (constituição 2.1.0).

**Alternativas:** fixar 3.13 (desnecessário; o 3.14 funcionou); declarar ≥3.11 (perderia `is_junction()`).

---

## R2. Biblioteca de PDF: API e desempenho do pypdfium2

**Decisão:** usar o pypdfium2 ([ADR 0009](../../docs/adr/0009-licenca-mit-e-pypdfium2.md)) com estas operações:

| Necessidade | API |
|---|---|
| Abrir | `pdfium.PdfDocument(file_handle)` |
| Texto de uma página | `page.get_textpage().get_text_bounded()` |
| Documento novo | `pdfium.PdfDocument.new()` |
| Copiar páginas | `dst.import_pages(src, [índices base 0])` |
| Gravar | `dst.save(file_handle)` |
| Liberar recursos | `close()` explícito em `textpage`, `page` e documento |

**Medição (1 processo):**
- 1.000 páginas com ~1.870 caracteres cada, extraídas e comparadas em **0,66 s**, ou seja, **~1.500 páginas/s**.
- Projeção para 1 milhão de páginas: ~11 min num processo e ~1 a 3 min com 10 a 14 processos, se o gargalo for CPU.
- Na prática, o gargalo deve ser a **leitura do disco** e, na primeira execução, o **download do OneDrive**.
- A meta SC-005 (≤ 30 min) tem folga ampla para PDFs locais.

**Justificativa:** uma biblioteca para extrair texto, copiar páginas e renderizar (OCR na 002), com licença permissiva e desempenho medido.

**Alternativas:** ver ADR 0009 (PyMuPDF rejeitado pela licença AGPL; pypdf mais lento e sem renderização).

---

## R3. Abertura de arquivos: Unicode e caminhos longos

**Decisão:** abrir **todo** PDF por um *handle* Python (`open(caminho, "rb")`) e passá-lo ao pypdfium2. Na fronteira de E/S, converter caminhos absolutos para a forma estendida do Windows (`\\?\C:\...`), via uma função única em `shared`.

**Justificativa:** com o handle Python, acentos e caminhos longos passam pela pilha de arquivos do Python, e não pelo tratamento de caminhos do PDFium. A sondagem leu sem erro um PDF com caminho de **340 caracteres** usando o prefixo `\\?\`.

**Alternativas:** passar a string do caminho ao PDFium (comportamento com Unicode e caminhos longos no Windows não verificado); exigir que o usuário ative `LongPathsEnabled` no registro (frágil, depende da máquina).

---

## R4. Classificação de falhas por arquivo

**Decisão:** converter exceções em `FileFailure` com um motivo legível:

| Origem | Condição | Motivo exibido |
|---|---|---|
| `PdfiumError` | mensagem contém "password" | protegido por senha |
| `PdfiumError` | demais casos ("Data format error" etc.) | arquivo corrompido ou inválido |
| `OSError` em arquivo marcado como só na nuvem | — | falha ao baixar do OneDrive (+ código do erro) |
| `OSError` | demais casos | falha de leitura (+ mensagem do sistema) |
| Qualquer outra exceção | — | erro inesperado (+ tipo), sem interromper o lote |

**Medição:** o PDF com senha gerou `PdfiumError: Failed to load document (PDFium: Incorrect password error).` e o PDF truncado gerou `PdfiumError: ... (PDFium: Data format error).`, então os motivos são distinguíveis.

**Alternativas:** um motivo genérico "falhou" (viola o espírito do Princípio III).

---

## R5. Arquivos só na nuvem (OneDrive)

**Decisão:**
- **Detectar** pelos atributos do arquivo, lidos na listagem do diretório (`DirEntry.stat().st_file_attributes`), o que **não** dispara download. Um arquivo é considerado só na nuvem se tiver `FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS` (`0x00400000`), `FILE_ATTRIBUTE_RECALL_ON_OPEN` (`0x00040000`) ou `FILE_ATTRIBUTE_OFFLINE` (`0x00001000`).
- **Aviso prévio:** antes de processar, somar quantidade e `st_size` (tamanho lógico, disponível mesmo para arquivos só na nuvem) desses arquivos e exibir o aviso.
- **Baixar:** basta ler o arquivo; o filtro de nuvem do Windows faz o download de forma transparente. Falhas chegam como `OSError` (R4).
- `--skip-cloud`: esses arquivos não são abertos e viram `FileFailure("só na nuvem, pulado com --skip-cloud")`.

**Justificativa:** usa apenas a API padrão do Python, sem dependências, e é coerente com o ADR 0008.

**Risco / validação pendente:** a sondagem só confirmou que `st_file_attributes` está disponível (arquivo local: `0x20`). O comportamento com um arquivo realmente só na nuvem **não pôde ser simulado aqui** e é validado manualmente no [quickstart](quickstart.md) (cenário Q8). O código isola essa verificação numa função, testada com atributos simulados.
**Validado em 2026-11-26:** o Q8 foi feito pelo usuário numa pasta real do OneDrive e passou ([validação](checklists/validation.md)).

**Alternativas:** APIs do Cloud Files (`cfapi`) via `pywin32`/`ctypes`, mais precisas porém mais complexas; desnecessárias enquanto os atributos bastarem.

---

## R6. Trava da entrada: comparação de caminhos

**Decisão (`InputGuard`, em `shared`):**
1. Limpar cada caminho digitado: remover espaços nas pontas e aspas finais (`D:\RH"` vira `D:\RH`, o caso `"D:\RH\"` do Windows).
2. Resolver com `Path.resolve(strict=False)`, que torna o caminho absoluto e resolve `..`, links e junções.
3. Comparar com `os.path.normcase` (ignora maiúsculas e minúsculas e normaliza barras) e `os.path.commonpath`. A saída é inválida se `commonpath([entrada, saída]) == entrada`.
4. Aplicar a mesma checagem ao `--log`.
5. Antes de **cada** gravação, o `export` confirma que o destino está fora da entrada e não coincide com nenhum arquivo de origem.

**Justificativa:** resolver antes de comparar cobre `..`, grafias diferentes e junções que apontem para dentro da entrada.

**Alternativas:** comparar strings com `startswith` (falha com `D:\RH2` contra `D:\RH` e com grafias diferentes).

---

## R7. Descoberta dos PDFs

**Decisão:**
- **Varredura:** `os.scandir` iterativo, com pilha explícita e sem recursão, então não estoura em pastas profundas.
- **PDFs:** extensão `.pdf` em qualquer caixa.
- **Links:** entradas com `is_symlink()` ou `is_junction()` são ignoradas.
- **`--no-recursive`:** só o primeiro nível.
- **`--include` / `--exclude`:** `fnmatch.fnmatch` sobre o **caminho relativo** à entrada (no Windows, `fnmatch` já ignora maiúsculas e minúsculas). O `*` atravessa separadores, então `*2025*` casa com `2025\03-Marco\x.pdf`. O arquivo entra se casar com algum `--include` (quando houver) e com nenhum `--exclude`.
- **Ordem determinística:** os resultados são ordenados pelo caminho relativo no relatório e no resumo.

**Justificativa:** biblioteca padrão; `DirEntry` traz os atributos (R5) sem chamadas extras.

**Alternativas:** `os.walk` (segue a mesma ideia, mas sem acesso direto a `is_junction` por entrada); `pathlib.rglob` (mais lento e menos controle).

---

## R8. Comparação do termo

**Decisão:**
- **Padrão (tolerante):** a mesma função normaliza a página e o termo: Unicode NFKD, remoção das marcas combinantes (acentos), `casefold()` e colapso de qualquer sequência de espaço em branco (`\s+`, incluindo `\r\n` e espaço não separável) em um único espaço. O teste é de substring. A função guarda um **mapa de índices** do texto normalizado para o original, para devolver o `trecho_encontrado` como aparece no PDF.
- **`--exact`:** substring literal sobre o texto original. Um termo quebrado por linha **não** casa, e isso é documentado.
- **`--regex`:** `re.search` sobre o texto original, sem flags implícitas (o usuário pode usar `(?i)`). Regex inválida é erro de uso (código 2), validada antes de começar. O trecho é o `group(0)`.
- **Página com várias ocorrências:** entra uma vez; o trecho é o da primeira.

**Medição:** "Maria\r\nJosé" casou com "maria jose" no modo padrão; as páginas 47 e 82 foram encontradas exatamente no PDF de 1.000 páginas.

**Alternativas:** normalizar com `unidecode` (dependência extra e translitera demais); expressão regular para o modo padrão (mais lenta que substring).

---

## R9. Paralelismo e interrupção

**Decisão:**
- **Pool:** `concurrent.futures.ProcessPoolExecutor` com `max_workers = --workers` (padrão `os.cpu_count()`). Unidade de trabalho = 1 PDF.
- **Worker:** função de módulo (serializável), que abre o PDF, extrai, compara e devolve um `FileResult` pequeno, com os matches e as contagens, mas sem o texto completo.
- **Memória:** no máximo `2 × workers` tarefas em voo, para não enfileirar 10 mil futures de uma vez.
- **Ctrl+C:** os workers ignoram SIGINT (via `initializer`). No processo principal, `KeyboardInterrupt` executa `shutdown(cancel_futures=True)`, exporta os resultados já coletados (R10) e gera o resumo marcado como interrompido. Execução interrompida termina com código **3** (nem todos os arquivos foram verificados).
- **Exportação depois do processamento:** os `FileResult` são guardados em memória e exportados ao final, em ordem de caminho de origem (R10).
- **Spawn:** no Windows os processos são criados por *spawn*; o ponto de entrada fica protegido em `__main__`, e o *console script* do pip já cuida disso.

**Justificativa:** o PDFium não é thread-safe (ADR 0009), então o paralelismo é por processo. Também contorna o GIL na extração.

**Alternativas:** threads (inseguro com o PDFium); `multiprocessing.Pool.imap_unordered` (equivalente, com API menos clara para cancelamento).

---

## R10. Exportação e nomes

**Decisão:**
- **Termo sanitizado** (usado na pasta e nos arquivos): o termo como foi digitado, com `<>:"/\|?*` e caracteres de controle trocados por `_`, espaços por `-` e corte em 40 caracteres. Com `--regex`, usa-se a palavra `regex` no lugar do termo.
- **Pasta da execução:** `spdf_<termo>_<AAAA-MM-DD_HHMM>`, criada **só na primeira gravação** (FR-023). Se já existir, recebe ` (2)`, ` (3)`...
- **Layout:** todos os PDFs ficam **diretamente** na pasta da execução, sem subpastas.
- **Nome do arquivo:** `<nome original sem extensão>-<termo>.pdf` (ex.: `folha_lote2-maria-jose.pdf`).
- **`--per-page`:** `<nome original>-<termo>-p<NNN>.pdf`, com número de 3 dígitos ou mais.
- **Nomes repetidos:** sufixo no padrão do Windows, `<nome> (2).pdf`, `<nome> (3).pdf`...
- **Nome longo:** se o nome final passar de 200 caracteres, a parte do nome original é encurtada. O termo, o número da página e o sufixo são preservados.
- **Numeração determinística:** a exportação acontece **depois** do processamento, percorrendo os resultados em ordem de `PdfFile.relative_path` e, dentro de cada arquivo, de página. Assim `folha-maria-jose.pdf` é sempre o de março e `folha-maria-jose (2).pdf` sempre o de abril, mesmo com os workers terminando em ordem aleatória. Após Ctrl+C, os resultados já coletados são exportados do mesmo jeito.
- **Nunca sobrescrever:** gravar com `open(destino, "xb")` (criação exclusiva, já testada); em `FileExistsError`, tentar o próximo sufixo.
- **Ordem das páginas:** as páginas mantêm a ordem original.
- **Onde grava:** a exportação roda no processo principal, que reabre o PDF de origem para copiar as páginas (ARQUITETURA §7).
- **Rastreabilidade:** como o nome não carrega mais a pasta de origem, o `relatorio.csv` é a referência de origem de cada arquivo gerado (coluna `arquivo_origem` ao lado de `arquivo_gerado`).

**Justificativa:** é o layout pedido pelo usuário, com uma pasta só e nomes curtos e reconhecíveis. A criação exclusiva elimina o risco de sobrescrever, e a exportação ordenada torna a numeração previsível. Guardar os `Match`es até o fim custa pouca memória (só números de página e trechos).

**Alternativas:**
- espelhar a estrutura de pastas da entrada: o padrão original, trocado a pedido do usuário por ser aninhado demais para poucos arquivos;
- embutir o caminho de origem no nome (`2025_03-Marco_..._folha.pdf`, o antigo `--flat`): rejeitado pelo usuário, que prefere nomes curtos;
- exportar conforme os resultados chegam: numeração ` (2)` imprevisível;
- checar `exists()` antes de gravar: sujeito a corrida.

---

## R11. Relatório CSV

**Decisão:**
- **Formato:** `relatorio.csv` em **UTF-8 com BOM**, separador **`;`**, gerado com o módulo `csv`.
- **Colunas:** `arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao`.
- **Linhas:** uma por página encontrada (`situacao = ok`) e uma por arquivo não verificado (`situacao = não verificado: <motivo>`, sem página).
- **Quando é gravado:** no final, inclusive após interrupção (bloco `finally`), dentro da pasta da execução.
- **Nada encontrado:** sem pasta de resultado não há relatório; as falhas aparecem no console. Ver [contrato](contracts/relatorio-csv.md).

**Justificativa:** o Excel em português usa `;` como separador de lista e só reconhece os acentos em UTF-8 quando há BOM. É assim que o arquivo abre direto com duplo clique.

**Alternativas:** vírgula (abre tudo numa coluna no Excel pt-BR); UTF-8 sem BOM (acentos quebrados no Excel).

---

## R12. Interface de linha de comando

**Decisão:**
- Typer com um app raiz (`--version`/`-V` via callback, `no_args_is_help`) e o subcomando `extract`.
- `--target` é declarado como **lista** e validado para ter exatamente 1 item. O Click, por padrão, aceita a opção repetida e fica com o último valor **em silêncio**, o que violaria o FR-004.
- `--exact` com `--regex`, termo vazio, regex inválida, entrada inexistente ou que não é pasta, e saída ou log dentro da entrada: tudo validado **antes** de começar, com código 2.
- Erros de uso do próprio Click também saem com código 2, que já é o padrão dele.

**Alternativas:** `argparse` (sem dependência, mais código de interface); Click puro (o Typer é uma camada fina sobre ele).

---

## R13. Console, progresso e log

**Decisão:**
- **Progresso e resumo:** Rich, com uma barra de PDFs processados e o tempo estimado.
- **`--quiet`:** sem barra, só o resumo.
- **`--verbose`:** uma linha por arquivo.
- **`--dry-run`:** tabela com arquivo de origem e páginas.
- **Erros de uso:** vão para *stderr*.
- **`--log`:** `logging.FileHandler` com o detalhe completo (um evento por arquivo e por falha), num caminho validado pela trava (R6).

---

## R14. Estratégia de testes

**Decisão:**
- **pytest.**
- **Fixtures geradas em tempo de teste** com reportlab (dependência só de desenvolvimento, BSD): PDFs com texto e acentos, nome quebrado em linha, página sem texto, PDF com senha, PDF truncado, árvores com nomes repetidos e caminhos longos.
- **`tests/unit/<módulo>/`:** testes isolados de cada filtro.
- **`tests/integration/`:** executam o comando de ponta a ponta. Um *fixture* de integridade calcula o hash SHA-256 e a listagem completa da entrada antes e depois, em todos os cenários (normal, falhas, `--dry-run`, recusa, interrupção simulada). Isso cobre o Princípio VI e o SC-001.
- **`tests/architecture/`:** roda `lint-imports` com os contratos do `pyproject.toml`.
- **`tests/benchmark/`:** mede páginas/s sobre um PDF sintético grande. Acompanha a métrica, mas não bloqueia.
- **OneDrive:** atributos simulados nos testes unitários; validação real e manual no quickstart (R5).

---

## R15. Empacotamento para desenvolvimento

**Decisão:**
- `pyproject.toml` com *build backend* **hatchling** (MIT) e layout `src/`.
- Comando registrado: `[project.scripts] spdf = "spdf.cli:main"`.
- Dependências de desenvolvimento no extra `dev`: pytest, import-linter, reportlab.
- Instalação: `python -m venv .venv` e depois `.venv\Scripts\python -m pip install -e ".[dev]"`.
- Licença declarada no `pyproject` como `MIT`. O arquivo `LICENSE` fica para a 005 (precisa do nome do titular).
- **Versão:** fonte única em `src/spdf/__init__.py` (`__version__ = "0.1.0"`), lida pelo hatchling com `dynamic = ["version"]` e `[tool.hatch.version] path = "src/spdf/__init__.py"`. O `spdf --version` usa o mesmo valor. Segue SemVer (constituição 2.2.0 e [CONTRIBUTING.md](../../CONTRIBUTING.md)). A 001 entrega a `0.1.0`.

**Alternativas:** setuptools (também MIT, mais configuração); Poetry e uv (fora da decisão de usar só pip).
