# Contrato: `spdf ocr`, `spdf ocr clear` e `spdf ocr fill`

**Spec**: [../spec.md](../spec.md) | **Research**: [../research.md](../research.md) |
**Modelo**: [../data-model.md](../data-model.md)

Substitui o contrato de `check-ocr` e `clear-cache` da 002 (`specs/002-ocr-cache/contracts/cli-ocr.md`).

## Comandos

```
spdf ocr                                  # motores e uso do cache (era: spdf check-ocr)
spdf ocr clear [--ocr-engine MOTOR]       # apaga o texto guardado (era: spdf clear-cache)
spdf ocr fill [-i PASTA] [OPÇÕES]         # passa o OCR antes e só guarda o texto
```

- Sem atalho de uma letra (como o `config`).
- `spdf check-ocr` e `spdf clear-cache` não existem mais: o erro de comando desconhecido do
  programa (código 2), sem apelido nem mensagem especial.
- `spdf --help` lista `extract`, `find`, `config` e `ocr`.

## `spdf ocr`

```
PS> spdf ocr
Motores de OCR:
  ✔ windows    pronto   (padrão)
  ✔ rapidocr   pronto
Texto guardado: 48,2 MB de 1,0 GB · 24.310 páginas
  windows    20.100 páginas  ≈ 39,6 MB
  rapidocr    4.210 páginas  ≈ 8,6 MB
  C:\Users\<você>\AppData\Local\spdf\ocr-cache.sqlite3
  Contém texto de documentos (dados pessoais). Apague com: spdf ocr clear
```

- As linhas dos motores e do padrão são as do `check-ocr` (com `(padrão, da configuração)`
  quando vem de `ocr.engine`).
- Uma linha por motor com texto guardado, em ordem de nome, inclusive motores não instalados.
  Sem texto guardado, não há linhas de motor.
- **Código:** 0 se o motor em vigor estiver pronto; 1 caso contrário.

## `spdf ocr clear`

```
PS> spdf ocr clear
✔ Texto guardado apagado: 48,2 MB liberados.

PS> spdf ocr clear --ocr-engine rapidocr
✔ Texto do motor rapidocr apagado: 4.210 páginas, 8,1 MB liberados.
  O texto dos outros motores continua guardado.

PS> spdf ocr clear --ocr-engine rapidocr
Nenhum texto guardado do motor rapidocr.

PS> spdf ocr clear --ocr-engine xyz
✖ Motor de OCR desconhecido: xyz. Motores com texto guardado ou instalados: rapidocr, windows.

PS> spdf ocr clear       (cache vazio)
Nenhum texto guardado.
```

- O motor não precisa estar instalado nem pronto.
- **Cache em uso** por outra execução, sem conseguir compactar depois de 30 s:
  ```
  ⚠ 4.210 páginas do motor rapidocr apagadas, mas o arquivo está em uso por outra execução do
    spdf e não pôde ser compactado agora. Rode de novo depois para liberar o espaço.
  ```
  (código 1). Sem `--ocr-engine` e com o arquivo aberto por outra execução, o texto é apagado
  por dentro do arquivo; a mesma mensagem vale se nem isso for possível.
- **Códigos:** 0 apagado ou nada para apagar; 1 não compactado (em uso) ou erro de gravação; 2
  motor desconhecido.

## `spdf ocr fill`

### Opções

| Opção | Como no `extract` | Observação |
|---|---|---|
| `-i, --input`, `-n, --no-recursive`, `--include`, `--exclude`, `--skip-cloud` | sim | Origem |
| `--ocr-engine`, `--ocr-force`, `--ocr-min-chars`, `--ocr-dpi`, `--ocr-rotate`, `--no-cache` | sim | Não exigem `--ocr`: o OCR é sempre ligado. Um motor só (FR-019) |
| `-w`, `-q`, `-v`, `--log` | sim | `--log` fora da pasta de entrada |
| `--dry-run` | — | Estimativa e amostra; não passa o OCR no resto |

A configuração (`spdf config`: `ocr.engine`, `ocr.dpi`, `ocr.rotate`, `ocr.min_chars`,
`ocr.cache_max`) vale como no `extract`; a opção digitada vence. `ocr.enabled` não importa.

**Recusadas (código 2):**

```
✖ -t não existe no spdf ocr fill: ele só passa o OCR e guarda o texto; não procura termos nem
  gera arquivos. Para buscar depois: spdf find -t TERMO -i PASTA --ocr
✖ --ocr não é necessário no spdf ocr fill: o OCR é sempre ligado nele.
```

(a mesma explicação para `-o`, `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold`, `--exact`,
`--regex`, `--per-page`, `--no-report`, `--csv`, `--files-only`, `--from-csv` e `--no-ocr`).

### Ordem das validações (antes de qualquer OCR)

1. Opções recusadas; `-q` com `-v`; `--workers` < 1.
2. Configuração e opções de OCR (`effective_extract_settings`, com `ocr=True`).
3. Pasta de entrada existe e é pasta; `--log` fora dela e arquivo.
4. Motor pronto (mesma mensagem do `extract --ocr`, com as dicas da configuração).
5. Pasta do cache fora da entrada (Princípio I) e cache acessível: arquivo bloqueado ou sem
   permissão → `✖ O texto guardado não pode ser usado agora: <motivo>. Feche outros programas que
   o usem ou confira a permissão em <pasta>.` (código 2).
6. Depois do levantamento: o volume cabe em 90% do teto (senão, código 2).

### Saída

```
PS> spdf ocr fill -i D:\RH
⠋ Verificando PDFs ━━━━━━━━━━━━━━━━ 1.204/1.204
ℹ 4.210 páginas para o OCR (windows) em 312 PDFs · 18.950 já guardadas · 41.300 com texto
ℹ Volume estimado: cerca de 9,4 MB · cabe no teto (1,0 GB)
ℹ Tempo estimado: cerca de 3 h 10 min (amostra de 16 páginas: 2,7 s por página)
⠋ Passando o OCR ━━━━━━━━━━━━━━━━ 1.380/4.210 páginas · restam 2 h 05 min

✔ 4.210 páginas passaram pelo OCR (windows) e foram guardadas
  18.950 já estavam guardadas · 41.300 não precisavam de OCR
  1.204 PDFs verificados em 3:02:11
Texto guardado: 57,6 MB de 1,0 GB
ℹ O texto guardado vale enquanto o arquivo (caminho, tamanho e data), o motor, o DPI e a
  orientação não mudarem. Para refazer depois de atualizar um motor:
  spdf ocr clear --ocr-engine windows
```

- **Aviso de texto antigo** (cabe no teto, não no espaço livre), antes de começar:
  `⚠ Cerca de 120 MB de texto antigo (o usado há mais tempo) vai sair para caber o novo.`
- **Recusa pelo teto** (código 2), sem nenhum OCR:
  ```
  ✖ O volume estimado (cerca de 1,4 GB) não cabe no cache: ele se mantém em até 90% do teto
    (1,0 GB). Aumente com: spdf config set ocr.cache_max 3GB, ou escolha menos pastas.
  ```
  (a sugestão de teto arredonda para cima o volume ÷ 0,9 + o uso atual).
- **Nada para ler:** `✔ Nenhuma página precisava de OCR: 41.300 com texto · 18.950 já
  guardadas` (sem amostra e sem estimativa de tempo; código 0).
- **Nenhum PDF:** como no `extract` (código 1).
- **Falhas:** "N páginas falharam no OCR (não guardadas; serão tentadas de novo)" e o bloco de
  não verificados do `extract` (até 10 linhas; o resto no `--log`); código 3.
- **Ctrl+C:** `⚠ Interrompido: o texto das páginas já lidas ficou guardado. Rode de novo para
  continuar.` mais o resumo do que foi feito; código 3. No levantamento: `⚠ Interrompido no
  levantamento: nenhuma página passou pelo OCR.` e as contagens até ali.
- **Teto atingido no fim** (a estimativa ficou abaixo do real): `⚠ O teto do cache foi atingido:
  N páginas deste preenchimento saíram (as usadas há mais tempo).`
- **`--no-cache`:** a linha da estimativa diz "N já guardadas serão refeitas".
- **`--dry-run`:** as linhas da estimativa (com a amostra) e
  `Simulação: só as 16 páginas da amostra passaram pelo OCR (guardadas). Para preencher: rode sem --dry-run.`
- **`-q`:** sem barras e sem as linhas da estimativa; o resumo mínimo e os erros. **`-v`:** uma
  linha por PDF lido.

### Códigos de saída

| Código | Quando |
|---|---|
| 0 | Todos os PDFs verificados, sem falha de OCR (inclusive sem nenhuma página para ler) |
| 1 | Nenhum PDF encontrado |
| 2 | Erro de uso: opção recusada, pasta inexistente, motor não pronto, volume acima do teto |
| 3 | Algum PDF não verificado, alguma página falhou no OCR ou a execução foi interrompida |

## `--log` do `fill`

Linhas `start fill ...`, `survey <arquivo> pages=N to_read=N stored=N`, `fill <arquivo>
done=N stored=N seconds=S`, `ocr-failed ...`, `not-verified ...`, `estimate ...`, `ocr-cache
evicted=N from_run=N`, `end exit_code=N`.
