# Data model: SearchPDF na Microsoft Store (014)

## Forma de instalação

| Forma | `edition.json` | Identidade do Windows | Pasta dos dados |
|---|---|---|---|
| Microsoft Store | "Microsoft Store" | sim | `%LOCALAPPDATA%\Packages\<família>\LocalState\spdf\` |
| Executável | "executável" | não | `%APPDATA%\spdf`, `%LOCALAPPDATA%\spdf` |
| uv / desenvolvimento | não existe | não importa | as mesmas do executável |

**Ordem de decisão** (`spdf.shared.places`), para cada pasta:
1. a variável dos testes (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`, `SPDF_GUI_DIR`);
2. o app da Store (edição **e** identidade);
3. a pasta atual do perfil.

| Pasta | Store | Outras |
|---|---|---|
| Configuração | `LocalState\spdf\` | `%APPDATA%\spdf\` |
| Texto guardado | `LocalState\spdf\` | `%LOCALAPPDATA%\spdf\` |
| Janela | `LocalState\spdf\janela\` | `%LOCALAPPDATA%\spdf\janela\` |

## O que fica guardado

| Dado | Arquivo | Protegido |
|---|---|---|
| Preferências | `config.toml` | Não: sem dados pessoais |
| Texto das páginas | `ocr-texto.sqlite3` | **Sim** |
| Histórico | `janela\historico.dat` | **Sim** |
| Preferências da janela | `janela\janela.json` | Não: sem dados pessoais |
| Registros | `janela\erros\`, `janela\logs\` | Não: para a pessoa ler |
| Dados internos da janela | `janela\webview\` | Não pode conter termos, nomes nem caminhos dos PDFs |

## Texto guardado (`ocr-texto.sqlite3`)

Tabela `meta`: `name TEXT PRIMARY KEY`, `value BLOB`. Uma linha, `secret`: 32 bytes aleatórios,
protegidos pela DPAPI, criados numa transação única junto com o banco.

Tabela `ocr_text`:

| Coluna | Tipo | Conteúdo |
|---|---|---|
| `doc` | BLOB | `HMAC(secret, "doc\0" + caminho normalizado)` |
| `page` | INTEGER | Página |
| `engine` | TEXT | Motor |
| `stamp` | BLOB | `HMAC(secret, "stamp\0" + tamanho + "\0" + data em ns)` |
| `dpi`, `rotate` | INTEGER, TEXT | Como foi lida |
| `text` | BLOB | Texto em UTF-8 com AES-256-GCM: 12 bytes de nonce, 16 de conferência e o texto. A chave é `HMAC(secret, "key\0text")`; abre só com o mesmo `doc`, `page` e `engine` |
| `bytes` | INTEGER | Tamanho de `text` como gravado |
| `last_used` | REAL | Para o descarte do menos usado |

Chave primária: (`doc`, `page`, `engine`). `user_version`: 1.

**Regras:**
- a linha vale se `stamp`, `dpi` e `rotate` forem iguais; um PDF alterado substitui a linha;
- `text` que não abre: a linha é apagada e a página é lida de novo;
- `secret` que não abre: o banco é recriado vazio;
- proteger falhou: nada é gravado, e a busca continua;
- teto, descarte, estatísticas e limpeza por motor não mudam.

## Histórico (`historico.dat`)

O JSON atual do `historico.json` (versão 1), protegido pela DPAPI num bloco só. Escrita atômica, como
hoje. Ilegível conta como ausente.

## Escolha de guardar (`ocr.keep_text`)

| Valor | Significado |
|---|---|
| `ask` (padrão) | Ainda não escolheu |
| `yes` | Guardar |
| `no` | Não guardar |

```text
ask ──Guardar──► yes ◄──────► no ◄──Não guardar── ask
 └── desistir: continua ask, e a leitura não começa
```

- `yes → no` com texto guardado: oferece apagar.
- `spdf config reset` volta a `ask`.
- `ExtractOptions`, `FindOptions`, `FillOptions` e a extração por lista ganham `keep_text: bool`;
  nunca recebem `ask`.

## Dados antigos

| Arquivo | O que acontece |
|---|---|
| `ocr-cache.sqlite3`, `-wal`, `-shm` | Apagados; aviso único com o número de páginas |
| `janela\historico.json` | Convertido para `historico.dat` e apagado |
