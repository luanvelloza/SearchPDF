# Quickstart: validar o `spdf ocr`

**Contrato**: [cli-ocr.md](contracts/cli-ocr.md) | **Modelo**: [data-model.md](data-model.md) |
**Research**: [research.md](research.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev,rapidocr]"
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
$env:SPDF_CONFIG_DIR = "C:\spdf-teste\config"
$env:SPDF_CACHE_DIR  = "C:\spdf-teste\cache"
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH11 --scanned 60
cd C:\spdf-teste
```

`--scanned 60` (novo nesta feature) acrescenta `RH11\escaneados\` com 60 páginas escaneadas
espalhadas por vários PDFs, além da massa de sempre (que já tem 1 página escaneada e 1 de scanner
ruim). Os cenários Q4 a Q11 usam o motor do Windows (idioma português instalado); Q12 usa o
RapidOCR.

## Cenários

| # | Comando / ação | Esperado |
|---|---|---|
| Q1 | `spdf --help` | Comandos `extract`, `find`, `config` e `ocr`; nem `check-ocr` nem `clear-cache` |
| Q2 | `spdf check-ocr` e `spdf clear-cache` | Comando desconhecido (código 2) |
| Q3 | `spdf ocr` com o cache vazio | Motores e situação (como o antigo `check-ocr`); "0 páginas"; nenhuma linha de motor; aviso cita `spdf ocr clear`; código 0 |
| Q4 | `spdf ocr fill -i .\RH11 --dry-run` | Levantamento; linhas da estimativa (páginas, volume, teto, tempo com a amostra); "Simulação: só as N páginas da amostra..."; código 3 (a massa tem 1 PDF com senha e 1 corrompido, não verificados, como no `extract`). `spdf ocr` mostra N páginas do `windows` |
| Q5 | `spdf ocr fill -i .\RH11` | As N páginas da amostra do Q4 contam como "já guardadas"; estimativa com uma amostra nova, barra por página com tempo restante; resumo "65 − N páginas passaram pelo OCR" (65 = 60 de `escaneados\` + as 5 escaneadas da massa); nenhum arquivo criado em `RH11` nem fora do cache; código 3 (os 2 PDFs com problema da massa) |
| Q6 | `spdf find -t "maria jose" -i .\RH11 --ocr` | Nenhuma página passa pelo OCR: todas as escaneadas vêm do cache (SC-001) |
| Q7 | `spdf ocr fill -i .\RH11` de novo, cronometrado, e `spdf find -t zzqqxx -i .\RH11` (sem OCR), cronometrado | "Nenhuma página precisava de OCR"; tempo ≤ 2 × o do `find` (SC-002) |
| Q8 | `spdf ocr fill -i .\RH11 --no-cache` e apertar Ctrl+C no meio | "Interrompido: o texto das páginas já lidas ficou guardado"; código 3. Rodar `spdf ocr fill -i .\RH11 --no-cache` de novo refaz todas (é o `--no-cache`); rodar sem `--no-cache` não lê nada (SC-003) |
| Q9 | Recusa pelo teto | Coberta pelos testes automáticos (`test_fill_refuses_above_the_cap`, com a estimativa simulada): o teto mínimo (100 MB) exigiria dezenas de milhares de páginas escaneadas. Esperado: estimativa, "até 90% do teto", sugestão de `ocr.cache_max`; nenhuma página passa pelo OCR; código 2 |
| Q10 | `spdf ocr fill -i .\RH11 -t maria` e `spdf ocr fill -i .\RH11 --ocr` | Código 2 com a explicação de cada uma |
| Q11 | `spdf ocr fill -i .\RH11 --ocr-engine rapidocr` | Lê tudo de novo com o RapidOCR (o texto do Windows não serve para ele); `spdf ocr` mostra as duas linhas de motor |
| Q12 | `spdf ocr clear --ocr-engine rapidocr` | Só as páginas do `rapidocr` saem; o arquivo diminui; `spdf ocr` mostra só o `windows`. De novo: "Nenhum texto guardado do motor rapidocr" |
| Q13 | `spdf ocr clear --ocr-engine xyz` | Código 2 com os nomes válidos; nada apagado |
| Q14 | Rodar `spdf ocr fill -i .\RH11 --no-cache` e, em outro terminal, `spdf ocr clear` | O `clear` apaga (por dentro do arquivo, que está aberto) ou avisa que não pôde compactar; o `fill` segue e volta a guardar; ao final, `spdf ocr` mostra as páginas guardadas depois da limpeza |
| Q15 | `spdf ocr clear` | Tudo apagado, espaço liberado; `spdf ocr` mostra 0 páginas |
| Q16 | Conferir `RH11` (hash antes e depois de todos os cenários) | Nada criado nem alterado (SC-005) |

## Desempenho (SC-002)

```powershell
.venv\Scripts\python -m pytest tests\benchmark -m benchmark -k fill -s
```

Esperado: um `fill` sem nada a ler (só o levantamento) leva no máximo o dobro de um `find` sem
OCR na mesma massa.
