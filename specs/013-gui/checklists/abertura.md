# Abertura da janela e conferências do WebView2 (013)

Medições e conferências pedidas por [tasks.md](../tasks.md) (T033, T034) e pela
[research.md](../research.md) (R15, R16).

## Tempo de abertura (T033, SC-002)

- **Data:** 2026-12-14
- **Máquina:** a de desenvolvimento (Windows 11 10.0.26300, Intel família 6 modelo 183, 14
  núcleos lógicos), WebView2 Runtime 158.0.4370.61
- **Como:** pelo Python, `uv run spdf-gui` com `SPDF_GUI_SMOKE=<arquivo>` e uma pasta da janela
  vazia (`SPDF_GUI_DIR`), 5 vezes seguidas. Os tempos são contados desde a criação do processo
  Python (`GetProcessTimes`); a janela abre escondida.

| Marco | Rodadas (s) | Mediana (s) |
|---|---|---|
| Janela criada | 0,116 · 0,114 · 0,116 · 0,113 · 0,112 | **0,114** |
| Tela pronta (`ready()`) | 0,774 · 0,729 · 0,697 · 0,706 · 0,721 | **0,721** |
| `search` carregado | 0,821 · 0,772 · 0,740 · 0,750 · 0,765 | **0,765** |

**Resultado:** dentro do esperado (spike: tela pronta ≈ 0,77 s) e bem abaixo do limite de
investigação (1,5 s).

## Num computador do escritório (T089, SC-002)

- **Data:** 2026-12-16, medição informada pelo usuário. Configuração do computador não anotada.

| Medição | Tempo (s) | Limite (SC-002) |
|---|---|---|
| 1ª (não se sabe se foi logo depois de ligar o computador) | 2,98 | 4 s logo depois de ligar; 2 s nas outras |
| 2ª | falta | 2 s |

**Resultado:** em aberto. O tempo cabe no limite se foi a primeira abertura depois de ligar o
computador, e passa dele se não foi. A segunda medição, com a janela já aberta uma vez naquele dia,
decide.

## Pasta solta na janela (T034)

- **Data:** 2026-12-15, com o `spdf-gui.exe` do pacote e o WebView2 Runtime da máquina de
  desenvolvimento.
- **Como:** os eventos de arrastar e soltar (`dragEnter`, `dragOver`, `drop`) foram enviados à
  janela pela porta de depuração do WebView2 (`Input.dispatchDragEvent`), com caminhos reais do
  disco. O gesto com o mouse, a partir do Explorador, foi feito pelo usuário em 2026-12-16 e
  funcionou.

| O que foi solto | Onde | Resultado |
|---|---|---|
| Uma pasta com espaço e acento no nome | "Onde estão os PDFs" | O caminho completo da pasta no campo |
| A mesma pasta | "Onde salvar o resultado" | O caminho no campo e o aviso de destino dentro da origem |
| Um arquivo `.pdf` | "Onde estão os PDFs" | "Isto é um arquivo, não uma pasta…" |
| Duas pastas juntas | "Onde estão os PDFs" | "Solte uma pasta só…"; o campo não muda |

**Resultado:** o WebView2 entrega o caminho também para pastas (`pywebviewFullPath`). O FR-005 fica
como está.
