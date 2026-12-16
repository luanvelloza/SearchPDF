# Contrato: a tela da janela

O que a janela mostra e como responde. A referência visual é o
[protótipo aprovado](../design/prototipo/README.md) (2026-12-14); os fluxos, os
[esboços](../design/esbocos.html). Este contrato diz o que passa do protótipo para a janela, o que
muda e o que os testes da tela conferem. Decisões em [research.md](../research.md) (R4, R15, R16).

## 1. Do protótipo para a janela

| Protótipo (`design/prototipo/`) | Janela (`src/spdf/gui/web/`) |
|---|---|
| `css/tokens.css`, `base.css`, `componentes.css`, `telas.css` | Copiados como estão; ajustes só por mudança deste contrato |
| `js/icones.js`, `telas.js`, `acoes.js`, `app.js` | A base da janela; o estado e o desenho continuam os mesmos |
| `js/simulacao.js`, `js/dados.js` | **Saem.** No lugar, `js/ponte.js` (chamadas da [ponte](bridge.md), laço do `next_events`) e `js/textos.js` (todos os textos e os códigos de erro) |
| Moldura e painel (`css/prototipo.css`, `js/painel.js`, `index.html` do protótipo) | **Saem.** A barra de título é a do Windows, com as cores do tema (FR-030) |
| A página desenhada (`.pagina`) | Uma `<img>` com a imagem da [prévia](bridge.md#5-ver-a-página-us4) e os destaques por cima, em frações da página |
| Lista desenhada inteira | **Lista virtual:** só as linhas visíveis existem na página (altura fixa por linha), para milhares de páginas (SC-005) |
| Redesenho de tudo a cada mudança | Mantido para os formulários; no andamento, só os números e a barra são atualizados, uma vez por quadro |

O protótipo continua em `design/prototipo/` como registro do que os colegas aprovaram.

## 2. Telas e estados

| Tela | Estados | Spec |
|---|---|---|
| Procurar (principal) | Formulário; erro junto do campo; sugestões do histórico; "Mais opções" fechado com "N alteradas"; "?" de ajuda | US1, FR-005 a FR-007, FR-025 |
| Andamento | Etapa, PDFs feitos de quantos, página em leitura (OCR), tempo estimado, Parar → "Parando…" | US2, FR-011, FR-012 |
| Pergunta da nuvem | "Baixar e verificar" (padrão) / "Pular", com a quantidade e o tamanho | FR-013 |
| Resumo | Encontradas (exatas e aproximadas), não verificados com o motivo, aviso das páginas sem texto com OCR desligado, interrompida, nada encontrado, erro | US1, US2, FR-009, FR-010 |
| Lista | Marcar/desmarcar, filtro dos aproximados, contagem, extrair as marcadas, para onde vai o resultado (com “Trocar…”), salvar lista, aviso da lista do Excel e dos PDFs não verificados; prévia ao lado com zoom e divisória que se arrasta; página ampliada | US3, US4, FR-016 a FR-020 |
| Páginas escaneadas | Situação do OCR, preparar uma pasta (estimativa, pergunta, andamento, Parar), apagar o texto guardado | US5, FR-022, FR-023 |
| Preferências | Chaves do `spdf config` (com padrão e "voltar ao padrão"), "Usar vários processos", Aparência (tema), histórico, log completo, registros | US6, FR-024, FR-027, FR-032 a FR-034 |
| Erro inesperado | Mensagem simples com "Ver detalhes" | FR-028 |
| Fechar com execução | "Parar e fechar" / "Continuar a busca" | FR-014 |

## 3. Teclado (FR-029, SC-011)

| Onde | Tecla | Faz |
|---|---|---|
| Qualquer campo da tela principal | Enter | Extrair páginas |
| Termo e pastas | ↓ / ↑, Enter, Esc | Sugestões do histórico |
| "?" | Enter / Esc | Abre / fecha a ajuda |
| Andamento | Esc | Parar |
| Perguntas e confirmações | Enter / Esc | Botão padrão / cancelar |
| Lista | ↑ / ↓, Page Up / Page Down, Home / End, Espaço, Enter | Andar, marcar, abrir a página ampliada |
| Lista e prévia | + / − / 0, Ctrl + roda, R | Zoom, ajustar à largura, girar para a direita |
| Divisória entre a lista e a página | ← / →, Home / End | Alargar e estreitar a página; original e 50% da janela |
| Página ampliada | ← / →, + / − / 0, R, Esc | Página anterior/seguinte, zoom, girar para a direita, fechar |

A ordem do Tab segue a ordem visual; o foco é sempre visível (anel na cor principal), como no
protótipo.

## 4. Regras de texto

- Todos os textos em português, em `js/textos.js`, com os termos da CLI: "aproximados", "não
  verificados", "execução interrompida", "texto guardado"; o OCR aparece como "páginas
  escaneadas" (FR-004).
- Nenhum texto menciona o terminal, a linha de comando, opções (`--ocr`) ou o `spdf config`
  (FR-024, clarificação de 2026-12-14).
- O nome do aplicativo é **SearchPDF** (título da janela e textos).
- Erros dizem o que aconteceu e o que fazer; nunca o texto técnico (FR-028).

## 5. Aparência

- Tema: "Como o Windows" (padrão, segue `prefers-color-scheme`), Claro ou Escuro, aplicado na hora
  pelo atributo `data-tema` da raiz, como no protótipo.
- Cor de fundo da janela já no tema antes da página (sem clarão, R15).
- Tamanho de texto do Windows aplicado à fonte da raiz (R16); escala de tela automática.
- Cabe em 1366 × 768 a 150% (911 × 480 úteis): os container queries do protótipo (`janela`) passam
  a medir a própria janela.
- Nenhum recurso de fora (fontes, imagens, scripts): FR-031, conferido por teste.

## 6. O que os testes da tela conferem

Os roteiros do `verificar.py` do protótipo viram testes com a busca de verdade (`tests/ui/`,
marcador `ui`, Playwright com o Edge; R17):

| Roteiro | Confere |
|---|---|
| Extrair só com o teclado | SC-011: do termo ao resumo e "Abrir a pasta do resultado" sem mouse |
| Erros do formulário | Erro junto do campo e foco nele; nada começa (FR-007) |
| Parar | "Parando…" na hora; resumo de execução interrompida |
| Pergunta da nuvem | "Pular" lista os não verificados |
| Revisar e extrair as marcadas | Contagem, botão com o número, pasta igual à do `extract --from-csv` |
| Lista com 5.000 linhas | Rolar, marcar e andar com as setas respondem em < 0,5 s (SC-005) |
| Prévia e página ampliada | Imagem, destaque, zoom, Esc volta à lista no mesmo ponto (US4) |
| Tema e janela pequena | Escuro e 911 × 480 sem cortes |
| Preferências | Valor inválido recusado junto do campo; voltar ao padrão; `run.workers` |
