# Contrato: a CLI não muda

O que o usuário vê no console continua igual, byte a byte, nos quatro comandos (FR-006, SC-002).
A única mudança visível é o **Ctrl+C mais rápido com OCR**, com as mesmas mensagens.

## 1. O que fica igual

| Item | Regra |
|---|---|
| Subcomandos e opções | Nenhuma opção nova, nenhuma removida, nenhum padrão mudado |
| Saída padrão e de erro | Mesmo texto, mesma ordem, nos modos normal, `-q`, `-v`, `--dry-run` |
| Pasta de resultado | Mesmos nomes de pasta e de PDF; mesma subpasta `aproximados\` |
| `relatorio.csv`, lista do `find --csv` | Mesmas colunas e linhas |
| Log (`--log`) | Mesmas linhas de hoje. Só em situações que não existiam (PDF parado no meio, ouvinte com erro) aparecem as linhas novas `interrupted ... page=N of=M` e `listener-error` (FR-005, FR-017) |
| Códigos de saída | 0, 1, 2, 3 com o mesmo significado |
| Download da nuvem | Continua automático, com a mesma linha de aviso; `--skip-cloud` igual |
| `ocr fill` | Continua sem perguntar: estimativa, amostra e OCR em seguida; `--dry-run` igual |

As barras do Rich (terminal interativo) continuam as mesmas: por PDF no `extract`, `find` e
lista; por página no `fill`. Não há barra nova por página no `extract`/`find`: o andamento por
página só vai para o ouvinte (FR-001, FR-006).

## 2. O que muda: Ctrl+C

| | 0.9.0 | 0.10.0 |
|---|---|---|
| Com OCR, quando para | Depois que cada processo termina **o PDF inteiro** | Depois que cada processo termina **a página atual** |
| Sem OCR | Depois do PDF atual (frações de segundo) | Igual |
| PDF parado no meio | (não acontecia) | Fica como "execução interrompida"; o OCR das páginas lidas fica guardado; sem PDF parcial |
| Mensagens, resumo, código 3 | — | Iguais |
| Ctrl+C na descoberta dos arquivos ou na gravação do resultado | "Aborted!" do console | Igual (R13) |

`docs/CLI.md` ganha uma frase: "Com OCR, o Ctrl+C para depois da página em andamento; rodar de
novo lê só as páginas que faltaram."

## 3. Prova: teste de ouro

Gravado da 0.9.0 **antes** de qualquer mudança de código, em `tests/golden/`, e comparado depois
(R11). Cada caso registra: comando, saída padrão, saída de erro, código, lista dos arquivos
gerados, `relatorio.csv` / lista do `find` e log, normalizados (pasta temporária `<TMP>`, data
e hora, tempo decorrido, nome da pasta de resultado).

| # | Comando | Modos / situação |
|---|---|---|
| 1–5 | `extract` | normal, `-q`, `-v`, `--dry-run`, `--log` |
| 6–7 | `extract` | sem resultado (código 1); com protegido e corrompido (código 3) |
| 8–9 | `extract` | `--fuzzy` (aproximados); `--regex` |
| 10–11 | `extract --ocr` (motor falso) | normal; segunda vez (OCR guardado) |
| 12–13 | `extract` | PDFs simulados só na nuvem; o mesmo com `--skip-cloud` |
| 14 | `extract` | interrompido (`KeyboardInterrupt` num PDF escolhido, `-w 1`) |
| 15–18 | `find` | normal, `-q`, `--files-only`, `--csv` |
| 19–20 | `find` | `--fuzzy`; `--ocr` |
| 21 | `find` | interrompido |
| 22–25 | `extract --from-csv` | normal, `--dry-run`, linhas inválidas, páginas que não conferem |
| 26 | `extract --from-csv` | interrompido |
| 27–29 | `ocr fill` | normal, `--dry-run`, nada a ler |
| 30 | `ocr fill` | interrompido na amostra |
| 31 | `ocr fill` | PDFs só na nuvem |

Os arquivos de referência **não são regravados** nesta etapa. Um caso que mudar é um defeito da
refatoração, não uma referência a atualizar.
