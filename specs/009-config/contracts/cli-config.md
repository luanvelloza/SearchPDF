# Contrato: `spdf config`

**Feature**: [spec.md](../spec.md) | Chaves e tipos: [data-model.md](../data-model.md) | Arquivo: [config-file.md](config-file.md)

Sem atalho de uma letra (FR-012, [008](../../008-command-aliases/contracts/cli-aliases.md)).

## Formas

| Comando | Faz | Saída (stdout) |
|---|---|---|
| `spdf config` | Lista todas as chaves | Tabela abaixo |
| `spdf config get <chave>` | Mostra o valor em vigor | Só o valor, no formato de exibição (ex.: `rapidocr`, `500,0 MB`, `sim`) |
| `spdf config set <chave> <valor>` | Valida e grava | Confirmação + caminho |
| `spdf config reset <chave>` | Volta a chave ao padrão | Confirmação |
| `spdf config reset --all` | Volta tudo ao padrão; apaga o arquivo e as cópias `.bak` (com arquivo ilegível, guarda uma cópia nova) | Confirmação (+ caminho da cópia ou nº de cópias removidas) |

O valor em vigor no `get` e na listagem considera só **arquivo → padrão** (não há linha de comando de busca aqui).

## Listagem

```
PS> spdf config
Chave           Valor      Origem     Descrição
ocr.enabled     sim        alterado   Ligar o OCR em toda busca (desligue numa busca com --no-ocr)
ocr.engine      rapidocr   alterado   Motor de OCR usado quando o OCR está ligado
ocr.dpi         300        padrão     Resolução usada no OCR (72 a 600)
ocr.rotate      cw         alterado   Orientação do conteúdo: auto, cw, ccw, 180 ou none
ocr.min_chars   50         padrão     Abaixo desse nº de caracteres, a página passa pelo OCR
ocr.cache_max   1,0 GB     padrão     Teto do texto guardado pelo OCR (100 MB a 100 GB)

Arquivo: C:\Users\<você>\AppData\Roaming\spdf\config.toml
A linha de comando sempre vence a configuração. Voltar ao padrão: spdf config reset <chave>
```

- Sem arquivo: todas as linhas com `padrão` e `Arquivo: ... (ainda não existe; é criado no primeiro set)`.
- Com cópias `.bak` na pasta: uma linha `Cópias de segurança: config.toml.bak, config.toml.2.bak (apague com: spdf config reset --all)`.
- Sem pasta de configuração (nem `APPDATA` nem pasta do usuário): `Arquivo: indisponível` e o aviso correspondente.
- Com avisos de leitura, eles aparecem no final, um por linha, com `⚠` ([R8](../research.md#r8-avisos-e-mensagens)).

## Mensagens e códigos

| Situação | Mensagem (essência) | Código |
|---|---|---|
| `set` aceito | `✔ ocr.engine = rapidocr` + `Gravado em <caminho>` | 0 |
| `set` com valor igual ao padrão | `✔ ocr.dpi voltou ao padrão (300).` | 0 |
| `set ocr.engine` instalado mas não pronto | `✔ ...` + `⚠ O motor 'windows' não está pronto: <motivo do check-ocr>` | 0 |
| `set ocr.cache_max` abaixo do uso atual | `✔ ...` + `⚠ O texto guardado ocupa 800,0 MB; o excesso será descartado na próxima busca com OCR (ou agora: spdf clear-cache).` | 0 |
| `reset <chave>` | `✔ ocr.engine voltou ao padrão (windows).` | 0 |
| `reset --all` | `✔ Configuração apagada; tudo voltou ao padrão.` (+ `N cópias de segurança removidas.`, se havia) | 0 |
| `reset --all` com arquivo ilegível | `✔ ...` + `O arquivo antigo foi guardado em <caminho>.bak. O próximo "spdf config reset --all" apaga as cópias.` | 0 |
| `set`/`reset` sem pasta de configuração | `✖ Não há pasta para a configuração (APPDATA ausente); nada foi gravado.` | 1 |
| Chave desconhecida | `✖ Chave desconhecida: ocr.engin. Você quis dizer ocr.engine? Chaves: ocr.enabled, ocr.engine, ...` | 2 |
| Valor inválido | `✖ Valor inválido para ocr.dpi: 1000. Aceito: inteiro de 72 a 600.` | 2 |
| Motor não instalado no `set` | `✖ Motor de OCR desconhecido: xyz. Disponíveis: windows, rapidocr.` | 2 |
| Faltam argumentos / `reset` sem chave nem `--all` / chave com `--all` | Erro de uso do Typer ou `✖ Informe uma chave ou --all.` | 2 |
| `set`/`reset <chave>` com arquivo ilegível | `✖ A configuração em <caminho> não pôde ser lida (<motivo>); nada foi alterado. Corrija o arquivo ou use: spdf config reset --all` | 1 |
| Falha ao gravar (permissão, disco cheio) | `✖ Não foi possível gravar <caminho>: <motivo>. Nada foi alterado.` | 1 |

Mensagens de erro vão para o stderr; avisos (`⚠`) também.

## Valores aceitos no `set`

| Tipo | Exemplos aceitos | Exemplos recusados |
|---|---|---|
| `bool` | `sim`, `não`, `nao`, `true`, `false`, `on`, `off`, `1`, `0` (sem diferenciar maiúsculas) | `talvez` |
| `int_range` | `300` | `300dpi`, `1000` (fora da faixa) |
| `choice` | `cw` | `diagonal` |
| `size` | `500MB`, `500 mb`, `1,5GB`, `1.5GB`, `2GB` | `500`, `500KB`, `50MB` (abaixo de 100 MB), `200GB` |
| `engine_name` | nome de um motor instalado | nome de motor não instalado |
