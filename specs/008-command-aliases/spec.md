# Feature Specification: Apelidos de subcomandos (`spdf e`)

**Feature Branch**: `008-command-aliases` *(sem branch git; a funcionalidade ativa fica em `.specify/feature.json`)*

**Created**: 2026-11-25

**Status**: Draft

**Input**: User description: "Permitir abreviar `spdf extract` para `spdf e`, mantendo os dois modos. Reservar desde já as letras dos subcomandos futuros."

> Os títulos das seções seguem o template do Spec Kit (em inglês); o conteúdo está em português.
> Referências: `docs/CLI.md`, `specs/001-extract-pages/contracts/cli-extract.md`, `docs/ROADMAP.md`.

## Clarifications

### Session 2026-11-25

- Q: Apelidos fixos ou prefixo automático (`spdf ex`, `spdf ext`...)? → A: Apelidos fixos. Um
  subcomando novo nunca pode tornar ambíguo um apelido que já existe.
- Q: Reservar as letras dos subcomandos futuros? → A: Sim. `f` para `find` (etapa 007) e `i`
  para `index` (etapa 006). `check-ocr` e `clear-cache` ficam sem apelido (uso raro).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Digitar menos no uso diário (Priority: P1)

O analista usa o `spdf extract` várias vezes por semana. Ele quer digitar `spdf e` com as mesmas
opções e obter exatamente o mesmo resultado, sem perder o nome completo, que continua
funcionando para quem prefere clareza ou para scripts.

**Why this priority**: é a única história da funcionalidade.

**Independent Test**: executar o mesmo comando como `spdf extract ...` e como `spdf e ...` sobre a
mesma entrada e comparar o resultado, as mensagens e o código de saída.

**Acceptance Scenarios**:

1. **Given** uma pasta com PDFs que contêm o termo, **When** o usuário executa
   `spdf e -t "maria jose" -i D:\RH -o C:\Caso`, **Then** o resultado é idêntico ao de
   `spdf extract -t "maria jose" -i D:\RH -o C:\Caso`: mesmos arquivos, mesmo relatório, mesmo
   resumo e mesmo código de saída.
2. **Given** qualquer erro de uso (ex.: `spdf e` sem `--target`), **When** o comando é executado,
   **Then** a mensagem e o código de saída (2) são os mesmos de `spdf extract`.
3. **Given** o usuário digita `spdf --help`, **When** a ajuda é exibida, **Then** ela mostra que
   `extract` pode ser chamado como `e`.
4. **Given** o usuário digita `spdf e --help`, **When** a ajuda é exibida, **Then** ela é a ajuda
   do `extract`, com o uso mostrado como `spdf extract`.
5. **Given** as letras reservadas, **When** o usuário digita `spdf f` ou `spdf i` antes de esses
   subcomandos existirem, **Then** recebe um erro de uso (código 2) e nada é executado.
6. **Given** um começo de nome que não é apelido (ex.: `spdf ex`), **When** é executado, **Then**
   recebe um erro de uso (código 2): não existe correspondência por prefixo.

### Edge Cases

- **Apelido com opções antes do subcomando** (`spdf -V`): continua mostrando a versão; o apelido
  não altera as opções do comando raiz.
- **Maiúsculas** (`spdf E`): não é apelido; erro de uso, como qualquer subcomando inexistente.
- **Subcomando futuro com a mesma letra de um apelido** (ex.: um hipotético `export`): não
  recebe a letra `e`; os apelidos já publicados nunca mudam de dono.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE aceitar `e` como apelido de `extract`, com exatamente as mesmas
  opções, validações, saídas e códigos de saída.
- **FR-002**: O nome completo `extract` DEVE continuar funcionando.
- **FR-003**: A ajuda geral (`spdf --help`) DEVE indicar o apelido de cada subcomando que tiver
  um.
- **FR-004**: A ajuda e as mensagens de uso de um subcomando chamado pelo apelido DEVEM mostrar o
  nome completo.
- **FR-005**: As letras `f` (para `find`) e `i` (para `index`) DEVEM ficar reservadas. Enquanto
  esses subcomandos não existirem, usá-las é erro de uso (código 2), e nenhuma outra funcionalidade
  pode receber essas letras.
- **FR-006**: `check-ocr` e `clear-cache` NÃO DEVEM ter apelido.
- **FR-007**: O sistema NÃO DEVE aceitar abreviações por prefixo: só os apelidos definidos valem.
- **FR-008**: O mapa de apelidos DEVE ser tratado como parte do contrato da interface: a partir
  da `1.0.0`, remover ou reatribuir um apelido é quebra de compatibilidade (MAJOR).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para 100% das combinações de opções testadas, `spdf e` e `spdf extract` produzem
  resultado, mensagens e código de saída idênticos.
- **SC-002**: O comando mais usado fica 6 caracteres mais curto (`extract` → `e`).
- **SC-003**: Um usuário que lê apenas `spdf --help` descobre o apelido sem consultar a
  documentação.

## Assumptions

- Não há outros subcomandos implementados além de `extract`; os apelidos de `find` e `index`
  passam a funcionar quando esses subcomandos forem entregues (etapas 007 e 006).
- Os apelidos são em minúsculas, como os nomes dos subcomandos.
