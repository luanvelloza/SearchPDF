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
investigação (1,5 s). A medição no computador do escritório continua no
[quickstart](../quickstart.md) (item 9).

## Pasta solta na janela (T034)

*A conferir no começo da US1.*
