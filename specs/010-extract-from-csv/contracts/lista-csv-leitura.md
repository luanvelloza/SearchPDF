# Contrato: a lista do `find`, lida pelo `extract --from-csv`

**Feature**: [spec.md](../spec.md) | Formato gravado pelo `find`:
[specs/007-find/contracts/lista-csv.md](../../007-find/contracts/lista-csv.md)

## Mudança no formato gravado pelo `find` (0.7.0)

A coluna **8, `modo`**, é acrescentada no fim; as 7 primeiras não mudam de nome nem de posição.

```
termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo
maria jose;D:\RH\2025\03-Marco\Folha\folha.pdf;1;exato;100%;não;ok;tolerante
maria jose;D:\RH\2025\04-Abril\Ponto\ponto_abril.pdf;30;aproximado;89%;sim;ok;tolerante
maria jose;D:\RH\2023\senha.pdf;;;;;não verificado: protegido por senha;tolerante
```

| Busca do `find` | `modo` |
|---|---|
| padrão | `tolerante` |
| `--exact` | `exato` |
| `--regex` | `regex` |

O valor vai em **todas** as linhas, inclusive nas não verificadas. O contrato da 007 é atualizado
com a coluna 8 ("desde 0.7.0").

## O que o `extract --from-csv` aceita

O leitor é mais tolerante que o gravador, porque a lista passa pelo Excel e pelas mãos do usuário.

### Arquivo

| Aspecto | Aceito |
|---|---|
| Codificação | UTF-8 com ou sem BOM; senão Windows-1252 (Excel em português, "CSV (separado por vírgulas)") |
| Separador | `;` ou `,`, pelo cabeçalho |
| Fim de linha | `\r\n` ou `\n` |
| Aspas | campos entre aspas com `;`, `,`, aspas dobradas ou quebra de linha |
| Linhas vazias | ignoradas (também `;;;;;;;`) |

### Cabeçalho

- Colunas pelo **nome**, em qualquer ordem, sem diferenciar maiúsculas, acentos e espaços nas
  pontas (`Página` = `pagina`).
- **Obrigatórias:** `termo`, `arquivo`, `pagina`.
- **Opcionais:** `tipo`, `similaridade`, `via_ocr`, `situacao`, `modo`.
- Outras colunas (ex.: `observação`) são ignoradas.

### Valores

| Coluna | Valores | Em branco |
|---|---|---|
| `termo` | o termo | linha inválida |
| `arquivo` | caminho completo, ou relativo à pasta da lista | linha inválida |
| `pagina` | inteiro ≥ 1 (`47`, `47,0`, `47.0`) | o PDF inteiro (lista do `--files-only`) |
| `tipo` | `exato`, `aproximado` | exato |
| `similaridade` | `0`–`100`, com ou sem `%` | o limiar em vigor (valor estranho: idem, com aviso no log) |
| `via_ocr` | nome do motor (`windows`, `rapidocr`), `não`/`nao` | regra normal de OCR |
| `situacao` | `ok` usa a linha; outro valor a ignora | `ok` |
| `modo` | `tolerante`, `exato`, `regex` | o modo das demais linhas |

Valor fora dessas listas em `tipo`, `via_ocr` ou `modo`, ou `tipo=aproximado` com modo `exato`/
`regex`: **linha inválida**. `sim` (das listas antigas) também: gere a lista de novo com o `find`.

### Regras da lista inteira

- **Um termo:** todas as linhas `ok` válidas com o mesmo termo (no modo tolerante, comparados sem
  maiúsculas, acentos e espaços repetidos; nos modos exato e regex, como texto). Senão, código 2.
- **Um modo:** os valores não vazios de `modo` iguais entre si e sem contradizer `--exact`/
  `--regex`. Senão, código 2.
- **Sem `modo` em nenhuma linha** (lista da 0.6.0 ou feita à mão): vale `--exact`/`--regex`, senão
  o tolerante.
- **Mesma página repetida** (mesmo arquivo, sem diferenciar maiúsculas, e mesma página): entra uma
  vez; vale a combinação mais permissiva das linhas (aproximada se alguma for, OCR com o motor
  da primeira que nomear um, a menor similaridade).

## Acrescentar uma linha à mão

Basta preencher `termo` (igual ao das outras linhas), `arquivo` (caminho completo) e `pagina`:

```
maria jose;D:\RH\2025\05-Maio\VT\vt_maio.pdf;4;;;;;
```

A página é reconferida no modo da lista, como exata. Se for uma página escaneada, preencha
`via_ocr` com o nome do motor, como `windows` (ou use `--ocr`); se for um nome mal lido pelo OCR, preencha `tipo` com
`aproximado`.
