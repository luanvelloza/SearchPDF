# Quickstart: validar a configuração permanente

**Contratos**: [cli-config.md](contracts/cli-config.md), [config-file.md](contracts/config-file.md), [cli-ocr-config.md](contracts/cli-ocr-config.md)

## Preparação

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\lint-imports
$env:SPDF_CONFIG_DIR = "C:\spdf-teste\config"   # isola a configuração desta validação
$env:SPDF_CACHE_DIR  = "C:\spdf-teste\cache"
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH2
cd C:\spdf-teste
```

Para validar também o local real (`%APPDATA%\spdf`), repita C1 e C2 numa janela sem `SPDF_CONFIG_DIR`. Termine com `spdf config reset --all`.

## Cenários

| # | Comando | Esperado |
|---|---|---|
| C1 | `spdf config` | Todas as chaves com `padrão`; "ainda não existe" no caminho; código 0 |
| C2 | `spdf config set ocr.engine rapidocr` e depois `spdf config` | Confirmação com o caminho; na listagem, `ocr.engine` aparece como `alterado` (US1, US2) |
| C3 | `spdf check-ocr` | `rapidocr` marcado `(padrão, da configuração)`; código 0 se estiver pronto (FR-018) |
| C4 | `spdf e -t "maria jose" -i .\RH2 -o .\s1 --ocr` | O resumo mostra o OCR com `rapidocr` |
| C5 | `spdf e -t "maria jose" -i .\RH2 -o .\s2 --ocr --ocr-engine windows` | O resumo mostra `windows`; `spdf config get ocr.engine` continua `rapidocr` (FR-002) |
| C6 | `spdf config set ocr.enabled sim` e `spdf config set ocr.rotate cw`; depois `spdf e -t "maria jose" -i .\RH2 -o .\s3 -q` | O OCR roda sem `--ocr`; o resumo tem a linha "OCR ligado pela configuração", mesmo com `-q` (US4) |
| C7 | `spdf e -t "maria jose" -i .\RH2 -o .\s4 --no-ocr` | Nenhum OCR; mesmo resultado de uma busca sem OCR da 0.3.0 (SC-009) |
| C8 | `spdf e -t x -i .\RH2 --ocr --no-ocr` e `spdf e -t x -i .\RH2 --no-ocr --ocr-dpi 400` | Código 2, mensagens do contrato |
| C9 | `spdf config reset ocr.enabled`; depois `spdf e -t "maria jose" -i .\RH2 -o .\s5` | Sem OCR e sem erro, apesar de `ocr.rotate = cw` e `ocr.engine` gravados (FR-022) |
| C10 | `spdf config set ocr.dpi 1000`, `set ocr.rotate diagonal`, `set ocr.cache_max 50MB`, `set ocr.engin x`, `set ocr.engine xyz` | Código 2 em todos; mensagem com faixa, valores aceitos ou sugestão; arquivo inalterado |
| C11 | `spdf config set ocr.cache_max 100MB` depois de C4 a C6 | Aceito; se o cache passar de 100 MB, avisa que o excesso vai ser descartado. Uma busca com OCR depois e `spdf check-ocr` mostram "de 100,0 MB" e uso ≤ 100 MB |
| C12 | Editar `C:\spdf-teste\config\config.toml` à mão: `dpi = 5000` e `cor = "azul"` em `[ocr]`; rodar `spdf e -t "maria jose" -i .\RH2 -o .\s6 -q` | Dois avisos no stderr; a busca roda com dpi 300 e as demais chaves; o código é o mesmo de sem os erros (US5) |
| C13 | Escrever `[ocr` (inválido) no arquivo; `spdf check-ocr`, `spdf config set ocr.dpi 400` | O `check-ocr` avisa e usa os padrões; o `set` é recusado com código 1 e o arquivo não muda |
| C14 | `spdf config reset --all`; depois `spdf config`; depois `spdf config reset --all` de novo | Cópia `config.toml.bak` criada e informada; a listagem mostra tudo como `padrão` e a linha "Cópias de segurança"; o segundo `reset --all` informa "1 cópia de segurança removida" e a pasta fica vazia |
| C15 | Hash da entrada antes e depois de tudo; procurar arquivos novos em `RH2` | Idêntico; nada criado (SC-007) |

## Desfazer

```powershell
spdf config reset --all
Remove-Item Env:SPDF_CONFIG_DIR, Env:SPDF_CACHE_DIR
```
