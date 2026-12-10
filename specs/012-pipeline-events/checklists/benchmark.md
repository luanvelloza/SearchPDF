# Benchmark: 0.9.0 × 0.10.0 (SC-007)

`uv run pytest -m benchmark -s`, 3 vezes; vale a mediana. Máquina: Intel Core i5-14600KF
(14 processos), 32 GB, Windows 11. Meta: a 0.10.0 no máximo 5% abaixo da 0.9.0.

| Medida | 0.9.0 (T003, 2026-12-09, `b6ec033`) | 0.10.0 (T041) | Diferença |
|---|---|---|---|
| 1 processo (páginas/s) | 894 (886 · 894 · 897) | | |
| 14 processos (páginas/s) | 6.064 (6.010 · 6.064 · 6.181) | | |
| Sem `--fuzzy` (páginas/s) | 6.027 (6.014 · 6.027 · 6.050) | | |
| Com `--fuzzy` (páginas/s) | 4.810 (4.789 · 4.810 · 4.812) | | |
| `find` completo (páginas/s) | 5.988 (5.925 · 5.988 · 6.062) | | |
| OCR do Windows, 1ª passada (páginas/s) | 13,9 (13,6 · 13,9 · 14,0) | | |
