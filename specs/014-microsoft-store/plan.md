# Implementation Plan: SearchPDF na Microsoft Store

**Branch**: `feat/014-microsoft-store` (a partir de `main` na 0.11.0) | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/014-microsoft-store/spec.md`

## Summary

Publicar o SearchPDF na Microsoft Store, gratuito e para qualquer pessoa, com o mesmo programa do
GitHub. Antes disso, o que ele guarda passa a ser criptografado e opcional, em todas as formas de
instalação.

- **Pacote:** um MSIX com a janela no menu Iniciar e o `spdf` no terminal, gerado a partir da mesma
  pasta do executável. Testado em 2026-12-18 no Windows 11
  ([R1](research.md#r1-formato-do-pacote), [R2](research.md#r2-ferramentas-de-empacotamento)).
- **Lugar dos dados:** o app da Store usa o `LocalState` do pacote, apagado ao desinstalar; as outras
  formas não mudam ([R3](research.md#r3-saber-que-é-o-app-da-store),
  [R4](research.md#r4-lugar-dos-dados)).
- **Proteção:** criptografia do Windows no texto (AES com chave protegida pela DPAPI) e no histórico
  (DPAPI), e código com segredo no lugar do caminho dos PDFs. Custo medido: cerca de 0,1 s a mais em
  10 mil páginas
  ([R5](research.md#r5-proteção-dos-dados-guardados),
  [R6](research.md#r6-cache-novo-ocr-textosqlite3)).
- **Dados antigos:** o texto legível é apagado na primeira execução; o histórico é convertido
  ([R7](research.md#r7-dados-antigos-legíveis)).
- **Escolha:** `ocr.keep_text`, perguntada uma vez, antes da primeira leitura, na janela ou no
  terminal ([R8](research.md#r8-guardar-ou-não-guardar)).
- **Privacidade:** envios opcionais do WebView2 desligados; política no GitHub Pages
  ([R9](research.md#r9-webview2-quieto), [R11](research.md#r11-política-e-site)).
- **Publicação:** roteiro com o que é automático e o que só o autor faz, primeiro para um público
  privado ([contrato](contracts/pacote-e-publicacao.md#4-roteiro-de-publicação)).
- **Governança, antes do código:** constituição **2.5.0**, **ADR 0020** e **ADR 0021**
  ([R16](research.md#r16-governança)). Versão **1.0.0**.

## Technical Context

**Language/Version**: Python 3.14; tela em HTML, CSS e JavaScript puros (sem mudança).

**Primary Dependencies**: nenhuma nova no programa. A DPAPI, o AES e a identidade do pacote vêm do
Windows, por `ctypes`. Só para gerar o pacote: `makeappx` e `makepri` do `Microsoft.Windows.SDK.BuildTools`
10.0.28000.2957, com SHA-256 fixo, sem ir no pacote.

**Storage**: ver [data-model.md](data-model.md). Novos `ocr-texto.sqlite3` e `historico.dat`; saem
`ocr-cache.sqlite3` e `historico.json`; chave nova `ocr.keep_text`.

**Testing**: pytest, como hoje, mais:
- procura de termos, nomes e pastas em tudo o que fica guardado;
- dados adulterados, segredo que não abre e falha ao proteger;
- limpeza dos dados antigos, também com o banco em uso;
- pergunta com e sem terminal;
- manifesto e regras do pacote; testes com o app instalado, só com o modo de desenvolvedor.

**Target Platform**: Windows 11 x64; Windows 10 2004 ou mais novo, se o teste aprovar (R14).

**Project Type**: CLI e aplicação de janela no mesmo pacote.

**Performance Goals**: SC-005, no máximo 2 s a mais para 10 mil páginas relidas. A abertura da janela
continua dentro das metas da 013.

**Constraints**:
- nada pessoal legível no perfil, fora os registros;
- se proteger falhar, não grava;
- um código só para todas as formas de instalação;
- nenhum endereço externo em `web/`;
- sem administrador.

**Scale/Scope**: 6 módulos novos no programa, cerca de 15 alterados, um script de pacote, e cerca de
10 arquivos de teste novos.

Não há itens `NEEDS CLARIFICATION`. Três pontos só se confirmam testando, e estão no
[quickstart](quickstart.md): o Windows 10 (item 11), a janela que não fechou uma vez (item 8) e a
aceitação da Store.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **2.4.0**, com a emenda **2.5.0** como primeira tarefa.

| Princípio / Restrição | Como o plano atende | Pré | Pós |
|---|---|---|---|
| **I. Entrada somente leitura** | Nenhuma mudança na leitura dos PDFs; o teste de hash da entrada continua valendo | ✅ | ✅ |
| **II. 100% local; cache apagável** | Nada do usuário é enviado. O que fica no perfil passa a ser criptografado e opcional. Os comandos de apagar continuam. A pasta da Store também é do perfil local | ✅ | ✅ |
| **III. Nada em silêncio** | Avisos quando o texto antigo é apagado e quando um script não guarda. Com "Não guardar", o resultado é o mesmo | ✅ | ✅ |
| **IV. Núcleo enxuto, OCR opcional** | OCR continua desligado por padrão; a pergunta só aparece com ele ligado; nenhuma dependência nova | ✅ | ✅ |
| **V. Windows em primeiro lugar** | Recursos do próprio Windows; caminhos longos e OneDrive não mudam | ✅ | ✅ |
| **VI. Verificado por teste** | Teste que procura dados legíveis; contratos de importação mantidos; regras do manifesto testadas | ✅ | ✅ |
| **VII. Simplicidade incremental** | Um código para todas as formas, sem banco criptografado de terceiros e sem instalador novo | ✅ | ✅ |
| **Interface** | Janela e terminal fazem a mesma pergunta, com uma escolha só | ✅ | ✅ |
| **Estilo: pipes and filters** | Os pipelines recebem só `keep_text`; a pergunta fica em quem apresenta | ✅ | ✅ |
| **Licença MIT / dependências travadas** | Sem dependência nova; a ferramenta da Microsoft não é distribuída e tem versão e hash fixos | ✅ | ✅ |
| **ADR / documentação** | ADR 0020 e 0021 antes do código; ARQUITETURA, CLI, INSTALACAO, README, CHANGELOG e ROADMAP na mesma etapa | ✅ | ✅ |
| **SemVer** | 1.0.0, com o compromisso de compatibilidade da constituição | ✅ | ✅ |

**Resultado:** nenhuma violação. A emenda 2.5.0 não libera nada: torna obrigatório o que o plano faz.

**Reconferência depois do desenho:** sem mudança na tabela. O desenho da Fase 1 confirmou que:
- `config.toml` e `janela.json` não têm caminhos, nomes nem termos e podem continuar legíveis;
- a tela não consegue começar uma leitura sem a escolha, porque o Python recusa;
- o app da Store nunca lê as pastas das outras formas.

## Project Structure

### Documentation (this feature)

```text
specs/014-microsoft-store/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md                     # a pergunta, ocr.keep_text, avisos
│   ├── janela.md                  # aviso, Preferências, ponte, WebView2
│   └── pacote-e-publicacao.md     # build_msix.py, manifesto, roteiro, site
├── textos/                        # página da Store e política
├── checklists/requirements.md
└── tasks.md                       # /speckit-tasks
```

### Source Code (repository root)

```text
src/spdf/
├── __init__.py                    # 1.0.0
├── shared/
│   ├── places.py                  # NOVO: pastas por forma de instalação; identidade do pacote
│   ├── protection.py              # NOVO: DPAPI (proteger, abrir)
│   ├── cipher.py                  # NOVO: AES-256-GCM do Windows para os textos
│   ├── links.py                   # NOVO: endereços públicos
│   └── edition.py                 # textos para a Store
├── config/                        # ocr.keep_text; config_dir() usa places
├── extraction/ocr/
│   ├── cache.py                   # ocr-texto.sqlite3 protegido
│   ├── legacy.py                  # NOVO: apagar o ocr-cache.sqlite3
│   └── context.py                 # keep_text
├── search/                        # keep_text nas opções; worker sem criar o banco; ocr_admin;
│                                  # legacy_data.py (NOVO): dados antigos, para as duas interfaces
├── cli/                           # pergunta, avisos e limpeza na entrada
├── report/                        # textos da pergunta e do spdf ocr
└── gui/
    ├── app.py                     # WebView2 quieto
    ├── store.py                   # historico.dat e conversão do antigo
    ├── api.py                     # keep_text_needed, set_keep_text, open_link
    ├── winsys.py                  # sem AppUserModelID no pacote
    └── web/                       # aviso, opção nas Preferências, "Sobre"

packaging/msix/                    # NOVO: AppxManifest.xml, identity.toml, priconfig.xml
scripts/build_msix.py              # NOVO (da branch spike/014-msix)
scripts/check_installed_app.py     # NOVO: 50 aberturas do app instalado

tests/
├── conftest.py                    # escolha "yes" nos testes que não tratam dela
├── unit/shared/                   # test_places.py, test_protection.py, test_cipher.py
├── unit/extraction/ocr/           # test_cache.py revisto, test_legacy.py
├── unit/gui/                      # histórico protegido, keep_text_needed, open_link
├── integration/                   # test_nothing_readable.py, test_keep_text.py (terminal)
├── ui/test_keep_text.py
├── architecture/                  # regras do manifesto
└── packaging/test_msix.py

docs/
├── privacidade.md, index.md, _config.yml     # o site: só a política
├── PUBLICACAO.md                             # roteiro
├── adr/0020-*.md, adr/0021-*.md              # e notas nas ADRs 0011, 0016 e 0019
└── ARQUITETURA.md, CLI.md, INSTALACAO.md, ROADMAP.md
README.md, CHANGELOG.md, CONTRIBUTING.md, .specify/memory/constitution.md
```

**Structure Decision**:
- **`places` e `protect` ficam no `shared`:** a configuração, o OCR e a janela precisam deles, e os
  três já podem importar o `shared`.
- **A ordem do trabalho**, com a suíte verde a cada passo:
  1. constituição 2.5.0, ADR 0020 e ADR 0021;
  2. lugar dos dados, proteção, cache novo e limpeza do antigo (US2);
  3. escolha de guardar, no terminal e na janela (US3);
  4. pacote da Store e testes com o app instalado (US1);
  5. WebView2 quieto, "Sobre" e política (US4);
  6. README, guias e textos (US5);
  7. roteiro, varredura e publicação, com o autor (US6).

  A proteção vem antes do pacote porque vale para todas as formas e não depende da Store.

## Complexity Tracking

| Ponto | Por que é necessário | Alternativa mais simples recusada porque |
|---|---|---|
| Classe derivada do controle WebView2, dentro do `gui/app.py` | Os relatórios de falha só se desligam na criação do ambiente, e o pywebview não dá acesso a ela | Argumentos de linha de comando não mostraram efeito; não desligar contrariaria o FR-020 |
| Segredo próprio para o código dos caminhos, além da DPAPI | A DPAPI não permite procurar, e um hash simples deixaria testar nomes (FR-010) | Proteger o caminho só com a DPAPI obrigaria a abrir todas as linhas a cada consulta |
