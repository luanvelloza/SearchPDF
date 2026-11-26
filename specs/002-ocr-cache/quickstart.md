# Quickstart: validar o OCR

**Contratos**: [cli-ocr.md](contracts/cli-ocr.md), [ocr-plugin-api.md](contracts/ocr-plugin-api.md), [relatorio-csv-ocr.md](contracts/relatorio-csv-ocr.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"     # dev já inclui os dois motores
$env:SPDF_CACHE_DIR = "C:\spdf-teste\cache"          # isola o cache desta validação
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH2    # agora com PDFs escaneados
cd C:\spdf-teste
```

## Cenários

| # | Comando | Esperado |
|---|---|---|
| O1 | `spdf check-ocr` | `windows` e `rapidocr` prontos; windows é o padrão; cache vazio |
| O2 | `spdf e -t "maria jose" -i .\RH2 -o .\s1` | Mesmas páginas e arquivos da 0.2.0. O resumo sugere `--ocr` para as páginas sem texto, e o relatório tem a coluna `via_ocr` (toda `não`) ao fim |
| O3 | `spdf e -t "maria jose" -i .\RH2 -o .\s2 --ocr` | Páginas escaneadas com o nome entram no resultado; `via_ocr=sim` no relatório; o resumo mostra as páginas que passaram pelo OCR |
| O4 | Repetir O3 com outro `-o` e `Measure-Command` | Mesmo resultado; o resumo indica as páginas reaproveitadas do cache; a parte de OCR é ≥ 10× mais rápida (SC-002) |
| O5 | `spdf e -t "maria jose" -i .\RH2 -o .\s3 --ocr --ocr-engine rapidocr` | Resultado equivalente com o motor rapidocr (mais lento) |
| O6 | `spdf e -t "maria jose" -i .\RH2 -o .\s4 --ocr --ocr-force` | A página escaneada com texto ruim do scanner também é encontrada |
| O7 | `spdf e -t x -i .\RH2 --ocr-engine windows` e `--ocr-force` sem `--ocr` | Código 2, "só pode ser usado junto com --ocr" |
| O8 | `spdf e -t x -i .\RH2 --ocr --ocr-engine xyz` | Código 2, lista os motores disponíveis |
| O9 | `spdf clear-cache` e depois `spdf check-ocr` | Espaço liberado informado; cache vazio |
| O10 | Ctrl+C no meio de um `--ocr` grande e rodar de novo | Páginas reconhecidas antes da interrupção são reaproveitadas |
| O11 | Hash da entrada antes e depois de tudo | Idêntico (SC-005) |

**Instalação sem OCR**, num ambiente novo com `pip install -e .`, sem extras:
- `spdf e ... --ocr` sai com código 2 e diz `pip install spdf[windows-ocr]`;
- sem `--ocr`, tudo funciona (FR-007).

## Teste de aprovação (no escritório, com dados reais)

Este é o teste que decide se o motor padrão atende ao SC-001 (≥ 90%).

1. Separe ~20 páginas escaneadas reais em que você sabe quem aparece. Copie os PDFs para uma pasta local, por exemplo `C:\aprovacao\pdfs`.
2. Crie o gabarito `C:\aprovacao\gabarito.csv`, com uma linha por página e nome esperado:
   ```csv
   arquivo;pagina;nome
   ponto_marco.pdf;2;Maria José da Silva
   ```
3. Rode:
   ```powershell
   .venv\Scripts\python scripts\ocr_approval.py C:\aprovacao\pdfs C:\aprovacao\gabarito.csv
   ```
4. O script imprime **apenas métricas**, sem nomes, textos ou imagens:
   ```
   motor     páginas  encontrados  acentos exatos  s/página  falhas
   windows   20       18 (90%)     18 (90%)        0,3       0
   rapidocr  20       19 (95%)     17 (85%)        2,9       0
   ```
5. **Traga só essa tabela** para a conversa.

O resultado decide:
- se o SC-001 foi atingido;
- se vale rever o motor padrão ([research R3](research.md#r3-motor-padrão-ocr-do-windows)).
