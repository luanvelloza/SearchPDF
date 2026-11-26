# Contrato: `spdf extract` (interface de linha de comando)

**Feature**: [spec.md](../spec.md) | **Referência ao usuário**: [docs/CLI.md](../../../docs/CLI.md)

Este é o contrato **testável** da interface. O `docs/CLI.md` é a referência amigável; em caso de divergência, este arquivo vale para a 001 e o `docs/CLI.md` deve ser corrigido.

---

## Comando raiz

```
spdf [-V | --version] [-h | --help]
spdf <subcomando> ...
```

| Entrada | Saída (stdout) | Código |
|---|---|---|
| `spdf --version` / `spdf -V` | `spdf <versão>` | 0 |
| `spdf --help` / `spdf -h` / `spdf` (sem argumentos) | Ajuda geral com a lista de subcomandos | 0 |
| `spdf <subcomando-inexistente>` | Erro de uso (stderr) | 2 |

Desde a `0.2.0`, `spdf e` é um atalho idêntico a `spdf extract`. Ver o [contrato de apelidos](../../008-command-aliases/contracts/cli-aliases.md).

---

## Sintaxe

```
spdf extract -t TEXT [-i DIR] [-o DIR]
             [-n] [--include PATTERN]... [--exclude PATTERN]... [--skip-cloud]
             [--exact | --regex]
             [--per-page] [--no-report] [--dry-run]
             [-w N] [-q | -v] [--log FILE]
```

| Opção | Tipo | Padrão | Repetível |
|---|---|---|---|
| `-t, --target` | texto | **obrigatória** | não (repetir é erro) |
| `-i, --input` | pasta | diretório atual | não |
| `-o, --output` | pasta | diretório atual | não |
| `-n, --no-recursive` | flag | desligada | — |
| `--include` | padrão `fnmatch` | — | sim |
| `--exclude` | padrão `fnmatch` | — | sim |
| `--skip-cloud` | flag | desligada | — |
| `--exact` | flag | desligada | — |
| `--regex` | flag | desligada | — |
| `--per-page` | flag | desligada | — |
| `--no-report` | flag | desligada | — |
| `--dry-run` | flag | desligada | — |
| `-w, --workers` | inteiro ≥ 1 | nº de núcleos | não |
| `-q, --quiet` | flag | desligada | — |
| `-v, --verbose` | flag | desligada | — |
| `--log` | arquivo | — | não |
| `-h, --help` | flag | — | — |

---

## Validação antes de começar (código 2, nada é criado)

Todas estas condições são verificadas **antes** de varrer a entrada. A mensagem vai para *stderr*, começa com `✖` e diz o que corrigir.

| Condição | Mensagem (essência) |
|---|---|
| `--target` ausente | `--target` é obrigatório |
| `--target` vazio ou só espaços | O termo não pode ser vazio |
| `--target` informado mais de uma vez | Informe apenas um `--target` por execução |
| `--exact` com `--regex` | `--exact` e `--regex` não podem ser usados juntos |
| `--quiet` com `--verbose` | `--quiet` e `--verbose` não podem ser usados juntos |
| `--regex` com expressão inválida | Expressão regular inválida: `<erro>` |
| Entrada inexistente | A pasta de entrada não existe: `<caminho>` |
| Entrada não é pasta | A entrada precisa ser uma pasta: `<caminho>` |
| Saída igual à entrada ou dentro dela (após resolver `..`, maiúsculas e junções) | A pasta de saída (`X`) está dentro da pasta de entrada (`Y`). A pasta de entrada é somente leitura. Use `--output` para escolher outro destino. |
| `--log` dentro da entrada | O arquivo de log não pode ficar dentro da pasta de entrada |
| `--workers` < 1 | `--workers` deve ser 1 ou mais |

**Normalização de caminhos digitados:** espaços nas pontas e aspas finais são removidos antes de validar. `D:\RH"` (o que o Windows entrega para `"D:\RH\"`) vira `D:\RH`.

---

## Saídas no console

| Momento | Conteúdo | Condição |
|---|---|---|
| Antes de processar | `☁ N PDFs estão só na nuvem do OneDrive e serão baixados (X GB). Use --skip-cloud para pular.` | `N > 0` e sem `--skip-cloud` |
| Antes de processar | `☁ N PDFs só na nuvem serão pulados (--skip-cloud).` | `N > 0` e com `--skip-cloud` |
| Durante | Barra de progresso (PDFs processados / total, tempo estimado) | sem `--quiet` |
| Durante | Uma linha por arquivo processado ou que falhou | `--verbose` |
| Ao final | Tabela `arquivo de origem → páginas` | `--dry-run` |
| Ao final | Resumo (abaixo) | sempre |

**Resumo** (cada linha só aparece se aplicável):

```
✔ <n> PDFs verificados · <n> páginas
✔ <n> PDFs baixados do OneDrive (<tamanho>)
✔ <n> páginas encontradas em <n> PDFs            | ✖ Nenhuma página encontrada
⚠ <n> páginas sem texto não foram verificadas (PDFs escaneados)
⚠ <n> PDFs não verificados:
    <caminho relativo> — <motivo>                  (até 10 linhas; o resto no relatório/log)
⚠ Execução interrompida pelo usuário
→ Resultado em: <pasta da execução>               (omitido em --dry-run e se nada foi encontrado)
```

---

## Efeitos no sistema de arquivos

| Situação | Efeito |
|---|---|
| Qualquer caso | **Nada** é criado, alterado ou apagado dentro da entrada |
| Encontrou e não é `--dry-run` | Cria `<output>\spdf_<termo>_<AAAA-MM-DD_HHMM>[ (N)]\` com os PDFs e o `relatorio.csv` (salvo `--no-report`) |
| Nada encontrado | Nenhuma pasta é criada |
| `--dry-run` | Nenhum arquivo ou pasta é criado (exceto o `--log`, se pedido) |
| Arquivo ou pasta de destino já existe | Novo nome com sufixo ` (2)`, ` (3)`…, como no Windows; nada é sobrescrito |

**Layout da pasta da execução:** uma pasta só, **sem subpastas**.

| Opção | Nome de cada PDF gerado |
|---|---|
| padrão | `<execução>\<nome original sem extensão>-<termo>.pdf` |
| `--per-page` | `<execução>\<nome original sem extensão>-<termo>-p<NNN>.pdf` |

- `<termo>` é o termo sanitizado ([research R10](../research.md#r10-exportação-e-nomes)). Com `--regex`, é a palavra `regex`.
- **Nomes repetidos** (ex.: um `folha.pdf` em março e outro em abril) recebem ` (2)`, ` (3)`… seguindo a ordem do caminho de origem, de modo que a numeração é a mesma em execuções repetidas. A origem de cada arquivo está no `relatorio.csv`.

```
C:\Caso\spdf_maria-jose_2026-11-25_0930\
├── relatorio.csv
├── folha-maria-jose.pdf          ← 2025\03-Marco\folha.pdf
├── folha-maria-jose (2).pdf      ← 2025\04-Abril\folha.pdf
└── ponto_marco-maria-jose.pdf    ← 2025\03-Marco\Ponto\ponto_marco.pdf
```

---

## Códigos de saída

| Código | Condição |
|---|---|
| `0` | Encontrou ≥ 1 página **e** todos os PDFs foram verificados |
| `1` | Nada encontrado **e** todos os PDFs foram verificados (inclui entrada sem PDFs) |
| `2` | Erro de uso (tabela de validação acima) |
| `3` | ≥ 1 PDF não verificado (falha, `--skip-cloud`, interrupção) ou cujo resultado não pôde ser gravado, com ou sem resultados |

`--dry-run` retorna o mesmo código que a execução real retornaria.
