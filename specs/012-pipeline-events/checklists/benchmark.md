# Benchmark: 0.9.0 × 0.10.0 (SC-007)

`uv run pytest -m benchmark -s`, 3 vezes; vale a mediana. Máquina: Intel Core i5-14600KF
(14 processos), 32 GB, Windows 11. Meta: a 0.10.0 no máximo 5% abaixo da 0.9.0.

| Medida | 0.9.0 (T003, 2026-12-09, `b6ec033`) | 0.10.0 (T041, 2026-12-09, depois de `53a5b19`) | Diferença |
|---|---|---|---|
| 1 processo (páginas/s) | 894 (886 · 894 · 897) | 902 (887 · 902 · 902) | +0,9% |
| 14 processos (páginas/s) | 6.064 (6.010 · 6.064 · 6.181) | 6.442 (6.240 · 6.442 · 6.466) | +6,2% |
| Sem `--fuzzy` (páginas/s) | 6.027 (6.014 · 6.027 · 6.050) | 6.161 (5.757 · 6.161 · 6.381) | +2,2% |
| Com `--fuzzy` (páginas/s) | 4.810 (4.789 · 4.810 · 4.812) | 5.074 (5.053 · 5.074 · 5.269) | +5,5% |
| `find` completo (páginas/s) | 5.988 (5.925 · 5.988 · 6.062) | 6.274 (6.138 · 6.274 · 6.651) | +4,8% |
| OCR do Windows, 1ª passada (páginas/s) | 13,9 (13,6 · 13,9 · 14,0) | 14,9 (14,8 · 14,9 · 14,9) | +7,2% |

**Resultado (T041):** nenhuma medida ficou mais lenta; a meta (no máximo 5% abaixo) foi cumprida.
As diferenças para cima estão dentro da variação entre rodadas (ex.: 5.757 a 6.381 sem
`--fuzzy` na 0.10.0) e não devem ser lidas como ganho da 012: o laço que acorda a cada 0,1 s e a
fila do andamento não custam nada que se meça. Os 6 testes do benchmark passaram nas 3 rodadas
(saída em UTF-8: `PYTHONIOENCODING=utf-8`, porque a saída redirecionada para arquivo usa a
página de código do console e falha nos caracteres acentuados).
