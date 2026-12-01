# Contrato: arquivo `config.toml`

**Feature**: [spec.md](../spec.md) | Chaves: [data-model.md](../data-model.md#chaves-iniciais)

## Local

`%APPDATA%\spdf\config.toml` (sem `APPDATA`: `~\AppData\Roaming\spdf\config.toml`).
`SPDF_CONFIG_DIR` troca a pasta, só para testes e diagnóstico ([R1](../research.md#r1-local-do-arquivo)).

## Formato

TOML em UTF-8. Uma seção por grupo de chaves; o nome completo da chave é `seção.nome`.

```toml
# Gerado pelo spdf. Use "spdf config" para ver e alterar.
[ocr]
enabled = true
engine = "rapidocr"
rotate = "cw"
cache_max = "500MB"
```

| Chave | Tipo TOML | Exemplo |
|---|---|---|
| `ocr.enabled` | booleano | `true` |
| `ocr.engine` | texto | `"rapidocr"` |
| `ocr.dpi` | inteiro | `400` |
| `ocr.rotate` | texto | `"cw"` |
| `ocr.min_chars` | inteiro | `30` |
| `ocr.cache_max` | texto: número + `MB`/`GB` (1 GB = 1.024 MB) | `"1.5GB"` |

## Regras

- **Só o que foi alterado:** o arquivo contém só as chaves com valor diferente do padrão. Gravar o padrão remove a chave; sem chaves, o arquivo é apagado (FR-004).
- **Gravação do `spdf`:** o arquivo é sempre reescrito por inteiro, de forma atômica, com o cabeçalho acima. Comentários escritos à mão **não** são preservados.
- **Edição à mão:** é permitida. O que o `spdf` faz ao ler:

| Encontrado | Efeito | Aviso |
|---|---|---|
| Arquivo ausente ou vazio | Todos os padrões | Nenhum |
| TOML inválido, não UTF-8 ou sem permissão de leitura | Todos os padrões | `⚠ Configuração ignorada: <caminho> não pôde ser lida (<motivo>).` |
| Seção ou chave desconhecida | Ignorada | `⚠ Configuração: chave desconhecida 'ocr.engin' ignorada.` |
| Valor de tipo errado ou fora da faixa | Padrão daquela chave | `⚠ Configuração: valor inválido para ocr.dpi (5000): aceito inteiro de 72 a 600. Usando 300.` |
| Seção conhecida que não é tabela (`ocr = 5`) | Padrão das chaves da seção | `⚠ Configuração: 'ocr' deveria ser uma seção [ocr].` |
| `ocr.engine` bem formado, mas não instalado | Mantido; a busca com OCR é recusada com instrução ([R7](../research.md#r7-ocrengine-motor-não-instalado)) | Só na hora de usar o OCR |

- **Conteúdo proibido:** o arquivo não guarda termos buscados, caminhos de entrada nem resultados (FR-025).
