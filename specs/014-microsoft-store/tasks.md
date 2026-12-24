---

description: "Task list for feature 014 — SearchPDF on the Microsoft Store"
---

# Tasks: SearchPDF na Microsoft Store

**Input**: Design documents from `specs/014-microsoft-store/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [contracts/janela.md](contracts/janela.md), [contracts/pacote-e-publicacao.md](contracts/pacote-e-publicacao.md), [quickstart.md](quickstart.md)

**Tests**: **incluídos** (constituição, Princípio VI; SC-002 a SC-009). Em cada história, os testes vêm primeiro e devem falhar antes da implementação.
- **Dados isolados:** todo teste usa `SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR` e `SPDF_GUI_DIR` em pastas temporárias. Nenhum toca no perfil real nem usa documento real.
- **Teste de ouro** (`tests/golden`): só é regravado nas tarefas que dizem isso, e a diferença é conferida contra o [contrato do terminal](contracts/cli.md).
- **Entrada intacta:** os testes com PDFs usam as fixtures de integridade de sempre (Princípio I).

**Organization**: tarefas agrupadas por história. Citações como `data-model.md: ocr_text.stamp` apontam para a definição do campo.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**:
  - **US1:** instalar pela Store e usar;
  - **US2:** ter o que fica guardado protegido;
  - **US3:** escolher se o texto lido fica guardado;
  - **US4:** saber o que acontece com os dados;
  - **US5:** instalar pelo GitHub, sem a Store;
  - **US6:** publicar com segurança.
- **(autor)**: só o autor consegue fazer.

**Ordem das histórias:** US1, US2 e US3 são P1. A US2 e a US3 vêm antes da US1 porque valem para todas as formas de instalação e o pacote precisa delas prontas.

---

## Phase 1: Setup (governança)

**Purpose**: as regras novas escritas antes do código ([R16](research.md#r16-governança)).

- [X] T001 Emenda da constituição 2.5.0 em `.specify/memory/constitution.md`: no Princípio II, dados pessoais guardados são criptografados com a conta do Windows, guardar o texto lido é escolha da pessoa, e o app da Store usa a pasta própria; relatório de impacto e data.
- [X] T002 [P] ADR 0020 em `docs/adr/0020-pacote-e-dados-na-store.md` (R1 a R4, R14), com nota em `docs/adr/0016-lugar-dos-dados-e-msix.md` de que a parte da Store foi substituída.
- [X] T003 [P] ADR 0021 em `docs/adr/0021-protecao-dos-dados-guardados.md` (R5 a R8), com notas em `docs/adr/0011-ocr-plugins-windows-padrao.md` (o "sem cifragem" foi revisto) e em `docs/adr/0019-janela-pywebview.md` (WebView2 quieto, R9).
- [X] T004 Linhas das ADRs 0020 e 0021 em `docs/adr/README.md` (depois de T002 e T003).

**Checkpoint**: nenhuma linha de código mudou; as regras que o código vai seguir estão aprovadas.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: o lugar dos dados e a criptografia, que todas as histórias usam.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase.

- [X] T005 [P] Testes do lugar dos dados em `tests/unit/shared/test_places.py` e `tests/unit/test_data_locations.py` (FR-006, FR-008):
  - a ordem de decisão do [data-model.md](data-model.md#forma-de-instalação), para as três pastas;
  - só a edição ou só a identidade não bastam (R3);
  - executável, uv e desenvolvimento continuam nas pastas de hoje;
  - perfil com espaço e acento.
- [X] T006 [P] Testes da proteção em `tests/unit/shared/test_protection.py`: ida e volta com acentos, texto vazio e texto longo; resultado sem o original em UTF-8 nem UTF-16; um byte trocado e dado vazio → erro próprio do módulo, nunca o conteúdo; nenhuma janela do Windows aparece (opção sem interface).
- [X] T007 Implementar `src/spdf/shared/places.py` (identidade por `GetCurrentPackageFamilyName`, com `ctypes`) e usá-lo em `src/spdf/config/store.py` (`config_dir`), `src/spdf/extraction/ocr/cache.py` (`default_cache_dir`) e `src/spdf/gui/store.py` (`gui_dir`), sem mudar a assinatura dessas funções (depois de T005).
- [X] T008 Implementar `src/spdf/shared/protection.py` (DPAPI, escopo do usuário, sem interface) e exportar em `src/spdf/shared/__init__.py` (depois de T006). Na T021, a medida pediu também `src/spdf/shared/cipher.py` (AES com chave protegida, [R5](research.md#r5-proteção-dos-dados-guardados)).
- [X] T009 `uv run lint-imports` e suíte completa verdes, com o teste de ouro sem regravar.

**Checkpoint**: nada muda para quem usa o programa; as duas peças novas estão testadas.

---

## Phase 3: User Story 2 - Ter o que fica guardado protegido (Priority: P1) 🎯 MVP

**Goal**: texto lido, caminhos e histórico ilegíveis para outras pessoas, em todas as formas de instalação, e o texto legível das versões antigas apagado.

**Independent Test**: buscar um nome conhecido com OCR, procurar esse nome em todos os arquivos guardados (zero) e repetir a busca, que reaproveita o texto. [Quickstart, itens 2, 3 e 5](quickstart.md#2-nada-legível-sc-002-e-dados-que-não-abrem-sc-003).

### Tests for User Story 2

- [X] T010 [P] [US2] Testes do cache novo em `tests/unit/extraction/ocr/test_cache.py`:
  - mesmas regras de hoje (reaproveitar, PDF alterado, dpi, giro, teto, descarte, estatísticas, limpeza por motor);
  - nenhum caminho, nome ou texto legível no banco, no `-wal` e no `-shm`;
  - tamanho e data do PDF não aparecem no banco;
  - texto que não abre → linha apagada; segredo que não abre → banco recriado;
  - falha ao proteger → nada gravado;
  - dois processos criando o banco ao mesmo tempo ficam com o mesmo segredo.
- [X] T011 [P] [US2] Testes da limpeza em `tests/unit/extraction/ocr/test_legacy.py` ([R7](research.md#r7-dados-antigos-legíveis)): banco antigo com páginas, vazio, corrompido e ausente; `-wal` e `-shm` apagados; banco em uso por outro processo → sem conteúdo legível, sem erro, e apagado na próxima vez; número de páginas devolvido uma vez só.
- [X] T012 [P] [US2] Testes do histórico em `tests/unit/gui/test_store.py`: `historico.dat` sem pasta nem termo legível; `historico.json` convertido sem perder itens e apagado; se proteger falhar, nada legível é gravado; arquivo que não abre conta como ausente; "Apagar" remove os dois nomes.
- [X] T013 [P] [US2] Teste de ponta a ponta em `tests/integration/test_nothing_readable.py` (SC-002): buscas pelo terminal e pela `GuiApi`, com OCR falso, e procura do termo, de palavras das páginas, dos nomes dos PDFs e das pastas em tudo o que foi guardado, em UTF-8 e UTF-16, fora `erros\` e `logs\`.
- [X] T014 [P] [US2] Testes do aviso em `tests/integration/test_legacy_notice.py` e `tests/unit/gui/test_api_basics.py` ([contrato do terminal, §5](contracts/cli.md#5-dados-antigos); [da janela, §4](contracts/janela.md#4-dados-antigos)): uma vez só, com o número de páginas, também com `-q`; nada em `--version` e `--help`; nada quando não havia texto.

### Implementation for User Story 2

- [X] T015 [US2] Cache protegido em `src/spdf/extraction/ocr/cache.py` (`ocr-texto.sqlite3`), conforme `data-model.md: meta.secret`, `data-model.md: ocr_text.doc`, `data-model.md: ocr_text.stamp`, `data-model.md: ocr_text.text`, `data-model.md: ocr_text.bytes` e as [regras](data-model.md#texto-guardado-ocr-textosqlite3). A interface da classe `OcrCache` não muda (depois de T010).
- [X] T016 [US2] Limpeza em `src/spdf/extraction/ocr/legacy.py`, e `src/spdf/search/legacy_data.py` (`clean_legacy_data`: texto e histórico) para as duas interfaces (depois de T011 e T015).
- [X] T017 [P] [US2] `historico.dat` e a conversão do antigo em `src/spdf/gui/store.py`, conforme [data-model.md, Histórico](data-model.md#histórico-historicodat) (depois de T012).
- [X] T018 [US2] Limpeza e aviso no terminal em `src/spdf/cli/__init__.py` e `src/spdf/cli/common.py` (depois de T014 e T016).
- [X] T019 [US2] Limpeza e aviso na janela: `legacy_pages` no `options()` em `src/spdf/gui/api.py` e a faixa em `src/spdf/gui/web/js/telas.js`, `preferencias.js`, `app.js` e `textos.js` (depois de T016).
- [X] T020 [US2] Textos do texto guardado em `src/spdf/cli/ocr_cmd.py` ([contrato, §7](contracts/cli.md#7-spdf-ocr)) e em `src/spdf/gui/web/js/textos.js`; nome novo do banco em `tests/integration/test_ocr_command.py`, `tests/integration/test_extract_config.py`, `tests/unit/shared/test_events_json.py` e `tests/unit/test_data_locations.py`; regravar o teste de ouro e conferir que só esses textos mudaram.
- [X] T021 [US2] Medida em `tests/benchmark/test_cache_protection.py` (marcador `benchmark`): reler 10 mil páginas custa no máximo 2 s a mais que o formato antigo (SC-005).

**Checkpoint**: nada pessoal legível no perfil, fora os registros. Entregável sozinha.

---

## Phase 4: User Story 3 - Escolher se o texto lido fica guardado (Priority: P1)

**Goal**: a pergunta única, na janela ou no terminal, e "Não guardar" de verdade.

**Independent Test**: [Quickstart, item 4](quickstart.md#4-guardar-ou-não-guardar-sc-007).

### Tests for User Story 3

- [X] T022 [P] [US3] Testes da chave `ocr.keep_text` em `tests/unit/config/test_keep_text_key.py` e `tests/unit/search/test_config_admin.py`: `ask`, `yes`, `no`, valor inválido, `reset` e descrição na lista.
- [X] T023 [P] [US3] Testes de "não guardar" em `tests/unit/search/test_keep_text.py`: com um e com dois processos, nenhum banco é criado; texto já guardado é reaproveitado; `--no-cache` com "não" não grava; mesmo resultado de "guardar" (SC-007); as opções nunca recebem `ask`.
- [X] T024 [P] [US3] Testes do terminal em `tests/integration/test_keep_text.py` ([contrato, §2 a §4](contracts/cli.md#2-a-pergunta)):
  - pergunta só com OCR ligado e escolha `ask`, depois de validar as opções e antes de ler;
  - respostas aceitas, resposta inválida e Ctrl+C sem gravar nada;
  - sem terminal na entrada **ou** na saída de erro: não espera, avisa, não guarda e não grava a escolha;
  - `extract`, `extract --from-csv`, `find` e `ocr fill`; `fill --dry-run` também pergunta (a amostra fica guardada); `fill` com "não" sai com 2.
- [X] T025 [P] [US3] Testes da ponte em `tests/unit/gui/test_api_settings.py`, `tests/unit/gui/test_api_extract.py` e `tests/unit/gui/test_api_ocr.py` ([contrato, §5](contracts/janela.md#5-ponte)): `keep_text_needed` em vez de começar, `set_keep_text` com e sem apagar, `kept_pages`, preparo com "não".
- [X] T026 [P] [US3] Testes da tela em `tests/ui/test_keep_text.py` ([contrato, §1 a §3](contracts/janela.md#1-o-aviso)): aviso antes da busca, Guardar, Não guardar, Esc, foco e teclado, mudança nas Preferências com Apagar e Manter, preparo com "Não".

### Implementation for User Story 3

- [X] T027 [US3] Chave em `src/spdf/config/keys.py`, conforme [data-model.md, Escolha de guardar](data-model.md#escolha-de-guardar-ocrkeep_text) (depois de T022).
- [X] T028 [US3] `keep_text` nas opções em `src/spdf/shared/contracts.py` e `src/spdf/search/requests.py`, e até a gravação em `src/spdf/search/pipeline_common.py`, `src/spdf/search/worker.py`, `src/spdf/search/fill_pipeline.py` e `src/spdf/extraction/ocr/context.py`. Com "não", o banco só é aberto se já existir (depois de T023 e T027).
- [X] T029 [US3] Fixture `keeps_text` em `tests/conftest.py` (grava a escolha `yes` na configuração isolada) e o seu uso nos testes de OCR que dependem do texto guardado; casos do teste de ouro com OCR passam a usá-la.
- [X] T030 [US3] Pergunta e avisos do terminal em `src/spdf/cli/common.py`, `src/spdf/cli/app.py`, `src/spdf/cli/ocr_cmd.py` e `src/spdf/cli/config_cmd.py` (depois de T024 e T028); regravar o teste de ouro e conferir que só a chave nova e os avisos do contrato mudaram.
- [X] T031 [US3] Ponte em `src/spdf/gui/api.py` (depois de T025 e T028).
- [X] T032 [US3] Aviso, opção nas Preferências e preparo com "Não" em `src/spdf/gui/web/js/telas.js`, `acoes.js`, `textos.js` e `src/spdf/gui/web/css/componentes.css` (depois de T026 e T031).
- [X] T033 [US3] `uv run --group ui pytest -m ui` verde, com os testes que já existiam.

**Checkpoint**: proteção e escolha prontas em todas as formas de instalação.

---

## Phase 5: User Story 1 - Instalar pela Store e usar (Priority: P1)

**Goal**: o pacote da Store, com a janela no menu Iniciar, o `spdf` no terminal e os dados na pasta própria.

**Independent Test**: [Quickstart, itens 6 a 9](quickstart.md#6-app-instalado-fr-001-a-fr-008), com o pacote de teste instalado.

### Tests for User Story 1

- [X] T034 [P] [US1] Regras do manifesto em `tests/architecture/test_msix_manifest.py` ([contrato, §3](contracts/pacote-e-publicacao.md#3-manifesto)): um aplicativo, alias `spdf.exe` de console, só `runFullTrust`, `pt-BR`, e toda imagem citada existe em `packaging/icon/msix/`.
- [X] T035 [P] [US1] Testes do script em `tests/unit/scripts/test_build_msix.py`: versão `X.Y.Z.0`; `--store` recusa árvore suja, commit sem tag, versão 0.x, identidade vazia e de teste; SHA-256 errado da ferramenta interrompe antes de extrair.
- [X] T036 [P] [US1] Testes da forma "Microsoft Store" em `tests/unit/shared/test_edition.py`, `tests/unit/extraction/ocr/test_registry_edition.py` e `tests/unit/gui/test_smoke_mode.py` (FR-004, [R10](research.md#r10-textos-que-dependem-da-forma-de-instalação)): `--version`, dica sobre outros motores sem "executável", nenhum `AppUserModelID` dentro do pacote.

### Implementation for User Story 1

- [X] T037 [P] [US1] `packaging/msix/AppxManifest.xml` a partir da branch `spike/014-msix`, `packaging/msix/priconfig.xml` sem `<packaging>` e `packaging/msix/identity.toml` vazio (depois de T034).
- [X] T038 [US1] `scripts/build_msix.py` a partir da branch `spike/014-msix` ([contrato, §1](contracts/pacote-e-publicacao.md#1-scriptsbuild_msixpy), [R2](research.md#r2-ferramentas-de-empacotamento)), com uma opção de versão só para o pacote de teste, usada no teste de atualização (depois de T035 e T037).
- [X] T039 [US1] Textos e identidade em `src/spdf/shared/edition.py` e `src/spdf/gui/app.py` (depois de T036).
- [X] T040 [US1] `scripts/check_installed_app.py`: 50 aberturas do app instalado, 25 pelo menu Iniciar e 25 pelo `spdf gui`, com título, fechamento e diagnóstico ([R13](research.md#r13-a-janela-que-não-fechou-no-teste)). Só fecha os processos que abriu.
- [X] T041 [US1] Testes com o pacote instalado em `tests/packaging/test_msix.py` (marcador `packaging`; pulados sem o modo de desenvolvedor): conteúdo do pacote e licenças, `spdf --version`, dados em `LocalState`, pastas das outras formas intactas, atualização que mantém os dados, desinstalação sem sobras (SC-004) e mesmo resultado do executável (SC-006). O pacote de teste é removido no fim.
- [X] T042 [US1] Gerar o executável e o pacote, rodar T041 e T040, e registrar o resultado em `specs/014-microsoft-store/checklists/validation.md`. Se uma das 50 aberturas falhar, achar e corrigir a causa antes de seguir (SC-009).
- [X] T043 [US1] **(autor)** Instalar o mesmo pacote num Windows 10 22H2; sem esse teste, `MinVersion` passa a 10.0.22000 em `packaging/msix/AppxManifest.xml`, e `specs/014-microsoft-store/textos/pagina-da-loja.md` diz "Windows 11" ([R14](research.md#r14-versão-mínima-do-windows)). **Encerrada por decisão do autor (2026-12-24):** o executável funciona no Windows 10; o pacote da Store não foi testado nele, e o `MinVersion` continua 10.0.19041 ([R14](research.md#r14-versão-mínima-do-windows)).

**Checkpoint**: o app se instala, funciona, atualiza e some sem deixar nada.

---

## Phase 6: User Story 4 - Saber o que acontece com os dados (Priority: P2)

**Goal**: política verdadeira, pública e ao alcance, e os envios opcionais do WebView2 desligados.

**Independent Test**: [Quickstart, item 10](quickstart.md#10-privacidade-sc-008).

### Tests for User Story 4

- [X] T044 [P] [US4] Testes em `tests/unit/gui/test_api_basics.py` e `tests/architecture/test_public_promises.py`: `open_link` aceita só `privacy` e `project`; falha ao abrir devolve o endereço; nenhum texto da janela, README, guias, CHANGELOG ou textos da Store promete que "nada é enviado" (FR-022). `tests/architecture/test_gui_web_offline.py` continua valendo.
- [X] T045 [P] [US4] Teste da janela real em `tests/packaging/test_exe.py` e no modo de verificação de `src/spdf/gui/app.py`: as quatro opções do [contrato, §6](contracts/janela.md#6-webview2).
- [X] T046 [P] [US4] Teste dos registros em `tests/unit/gui/test_records.py` (FR-013): um erro no meio do OCR não leva o texto da página para o registro.

### Implementation for User Story 4

- [X] T047 [US4] WebView2 quieto em `src/spdf/gui/app.py` ([R9](research.md#r9-webview2-quieto)): classe derivada, opções aplicadas antes da primeira página e queda para o modo atual se ela falhar (depois de T045).
- [X] T048 [US4] `src/spdf/shared/links.py`, `open_link` em `src/spdf/gui/api.py`, e o grupo "Sobre" e a explicação dos registros em `src/spdf/gui/web/js/telas.js`, `acoes.js` e `textos.js` ([contrato, §2](contracts/janela.md#2-preferências)) (depois de T044).
- [X] T049 [P] [US4] Site em `docs/privacidade.md`, `docs/index.md` e `docs/_config.yml`, publicando só a política ([R11](research.md#r11-política-e-site)). O texto vem de `specs/014-microsoft-store/textos/politica-de-privacidade.md`, ainda com o aviso de rascunho.
- [X] T050 [US4] Tabela "afirmação da política → como foi conferida" em `specs/014-microsoft-store/checklists/politica.md`, com cada linha conferida no programa, e a procura dos termos em `janela\webview\` com a janela real (SC-002, SC-008).

**Checkpoint**: cada frase da política foi conferida.

---

## Phase 7: User Story 5 - Instalar pelo GitHub, sem a Store (Priority: P2)

**Goal**: quem chega ao repositório sabe em segundos o que baixar.

**Independent Test**: instalar seguindo só o README. Sem conta no GitHub, só dá para testar com o repositório público (T069).

- [X] T051 [US5] `README.md` (FR-026): nome "SearchPDF"; primeiro a Store ("em breve" até a publicação) e o executável com a impressão digital; depois o uv; diferença entre o executável e o "Download ZIP" do código; link da política; a promessa do FR-019.
- [X] T052 [P] [US5] `docs/INSTALACAO.md` e `packaging/windows/LEIA-ME.txt` (FR-027): para cada forma, instalar, atualizar, remover e onde ficam os dados; duas formas instaladas; versão antiga e nova no mesmo computador.
- [X] T053 [P] [US5] `CONTRIBUTING.md`: nome "SearchPDF", ambiente de desenvolvimento e como gerar o pacote de teste.

**Checkpoint**: o README serve para alguém que nunca viu o projeto.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: documentação de referência, versão e conferência final, antes de publicar.

- [X] T054 [P] `docs/CLI.md`: `ocr.keep_text`, a pergunta, os avisos, o nome novo do banco e "criptografado".
- [X] T055 [P] `docs/ARQUITETURA.md`: `places`, `protect`, cache, histórico, forma Store e WebView2.
- [X] T056 [P] `docs/ROADMAP.md`: 014 como projeto público, com o inglês como etapa seguinte.
- [X] T057 Versão 1.0.0 em `src/spdf/__init__.py` e `uv.lock`, e a entrada em `CHANGELOG.md`: proteção, texto antigo apagado, escolha, Store e o compromisso de compatibilidade; corrigir a frase "nada é enviado" da 0.11.0.
- [X] T058 `uv run python scripts/licenses.py` e `uv run python scripts/audit_deps.py`, sem pendência.
- [X] T059 Rodar o [quickstart](quickstart.md), itens 1 a 10, com a versão final, e registrar em `specs/014-microsoft-store/checklists/validation.md`.
- [ ] T060 **(autor)** Testar os arquivos guardados em outra conta do Windows (SC-003) e a primeira busca de uma pessoa nova em até 3 minutos (SC-001); registrar em `specs/014-microsoft-store/checklists/validation.md`. **Adiada para depois do lançamento (2026-12-24).**

**Checkpoint**: programa pronto; falta só publicar.

---

## Phase 9: User Story 6 - Publicar com segurança (Priority: P2)

**Goal**: publicar numa ordem que não expõe nada antes da hora.

**Independent Test**: o [roteiro](contracts/pacote-e-publicacao.md#4-roteiro-de-publicação) seguido do começo ao fim, com cada passo marcado.

- [X] T061 [P] [US6] `docs/PUBLICACAO.md` (FR-031): o roteiro do contrato, a justificativa do `runFullTrust`, as respostas sugeridas para a classificação etária e o que se repete nas próximas versões.
- [ ] T062 [P] [US6] Pelo menos cinco imagens da janela em `packaging/msix/loja/`, com documentos fictícios de `scripts/make_sample.py`, e a conferência final de `specs/014-microsoft-store/textos/pagina-da-loja.md` (FR-024). **Adiada (2026-12-22):** as imagens vão junto com o vídeo, num trabalho próprio de divulgação; o envio à Store (T067) precisa de pelo menos uma.
- [X] T063 [US6] Varredura de todo o histórico ([R15](research.md#r15-varredura-antes-de-abrir-o-repositório)), com cada achado conferido e só o resumo, sem dado pessoal, em `specs/014-microsoft-store/checklists/varredura.md`. Um achado real interrompe a publicação até o autor decidir.
- [X] T064 [US6] **(autor)** Criar a conta no Partner Center e reservar o nome; preencher `packaging/msix/identity.toml` com os valores dela. **Feita em 2026-12-24.**
- [X] T065 [US6] **(autor)** Aprovar o merge na `main` e a tag `v1.0.0`; tirar antes o aviso de rascunho de `docs/privacidade.md` e pôr a data nela e na entrada 1.0.0 do `CHANGELOG.md` (FR-023). **Feita em 2026-12-24.**
- [ ] T066 [US6] **(autor)** Tornar o repositório público e ligar o GitHub Pages em `docs/`; conferir a política sem estar conectado ao GitHub.
- [ ] T067 [US6] **(autor)** Gerar `dist/SearchPDF-1.0.0-x64.msix` com `scripts/build_msix.py --store`, rodar o Windows App Certification Kit e enviar para o público privado.
- [ ] T068 [US6] **(autor)** Instalar pela Store num computador sem o SearchPDF, repetir o [quickstart](quickstart.md), itens 6 a 10, e registrar em `specs/014-microsoft-store/checklists/validation.md` (SC-010).
- [ ] T069 [US6] **(autor)** Publicar a Release com o `.zip` e o `.sha256`, pedir a uma pessoa sem conta no GitHub que instale seguindo só o `README.md` (SC-011) e liberar o app para o público geral.
- [ ] T070 [US6] Link da Store em `README.md` e `docs/INSTALACAO.md`, e a 014 concluída em `docs/ROADMAP.md`.

**Checkpoint**: qualquer pessoa encontra e instala o SearchPDF.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1** → **Phase 2** → histórias.
- **Phase 2:** T005 → T007; T006 → T008; T009 por último.
- **US2 (Phase 3):** só da Phase 2. T015 → T016 → T018 e T019 → T020; T017 independente; T021 depois de T015.
- **US3 (Phase 4):** depois da US2, porque usa o cache novo. T027 → T028 → T029 → T030; T031 → T032 → T033.
- **US1 (Phase 5):** o pacote (T034 a T040) só precisa da Phase 2; a validação (T041, T042) precisa da US2 e da US3.
- **US4 (Phase 6):** T044 a T049 só da Phase 2; T050 precisa de US1, US2 e US3.
- **US5 (Phase 7):** depois da US1.
- **Polish (Phase 8):** depois de US1 a US5.
- **US6 (Phase 9):** T061 e T062 podem adiantar; T063 a T070 em sequência, depois da Phase 8.

### Cobertura dos requisitos

| Requisitos | Tarefas |
|---|---|
| FR-001 a FR-005 (app da Store) | T034 a T042, T067 a T069 |
| FR-006 a FR-008 (lugar dos dados) | T005, T007, T041 |
| FR-009 a FR-013 (proteção) | T006, T008, T010 a T021, T046 |
| FR-014 a FR-018 (escolha) | T022 a T033 |
| FR-019 a FR-023 (privacidade) | T044, T045, T047 a T050, T065, T066 |
| FR-024 a FR-027 (página e repositório) | T051 a T053, T062, T069 |
| FR-028 a FR-031 (publicação) | T057, T061, T063 a T069 |

### Arquivos tocados por várias histórias

`src/spdf/gui/api.py`, `src/spdf/gui/app.py`, `web/js/telas.js`, `web/js/acoes.js`, `web/js/textos.js`, `src/spdf/cli/common.py` e a referência do teste de ouro: essas tarefas não rodam em paralelo entre si.

### Parallel Opportunities

- Phase 1: T002 e T003.
- Phase 2: T005 e T006.
- US2: T010 a T014 juntas; depois T015 e T017.
- US3: T022 a T026 juntas.
- US1: T034 a T036 juntas.
- US4: T044 a T046 juntas; T049 a qualquer momento.
- Documentação: T052 e T053; T054 a T056.

## Parallel Example: User Story 2

```text
Task: "Testes do cache novo em tests/unit/extraction/ocr/test_cache.py"     (T010)
Task: "Testes da limpeza em tests/unit/extraction/ocr/test_legacy.py"       (T011)
Task: "Testes do histórico em tests/unit/gui/test_store.py"                 (T012)
Task: "Ponta a ponta em tests/integration/test_nothing_readable.py"         (T013)
Task: "Testes do aviso em tests/integration/test_legacy_notice.py"          (T014)
```

---

## Implementation Strategy

### MVP First (US2)

1. Phase 1 e Phase 2.
2. US2: o texto e o histórico protegidos. Já vale para quem usa o programa hoje, sem Store.
3. **Parar e validar** com o quickstart, itens 1, 2, 3 e 5.

### Incremental Delivery

1. US2 → dados protegidos.
2. US3 → a pessoa escolhe se quer guardar.
3. US1 → o app se instala num pacote de teste.
4. US4 e US5 → política e guias.
5. Polish → versão 1.0.0 conferida.
6. US6 → publicação, com o autor.

Cada passo deixa a suíte verde.

---

## Notes

- [P] = arquivos diferentes, sem dependência de tarefa incompleta.
- Commits em Conventional Commits, em inglês, um por tarefa ou grupo lógico. Push, merge, tag e publicação só com o pedido do autor.
- Marcar cada tarefa feita com `[X]` neste arquivo.
- Na US2, abrir a versão nova fora dos testes apaga o texto legível guardado no perfil de quem a abre: é o comportamento pedido (FR-012).
