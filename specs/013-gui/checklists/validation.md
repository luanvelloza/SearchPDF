# Validação da 013

Resultados do [quickstart](../quickstart.md). O que depende de outras pessoas ou de outro
computador está no fim, em aberto.

## Itens 1 a 8 (T088), 2026-12-15, máquina de desenvolvimento, versão 0.11.0

| Item | Resultado |
|---|---|
| 1. Suíte, arquitetura, CLI idêntica | 1252 testes passaram; 6 contratos do import-linter mantidos; teste de ouro sem regravar |
| 2. Mesmo resultado que a CLI | Passou (na suíte) |
| 3. Entrada intacta | Passou (na suíte) |
| 4. Testes da tela | 78 passaram no Edge |
| 5. `spdf gui` | No pacote: código 0, e a janela abre (modo de verificação). A falta do extra `gui` é conferida por teste |
| 6. Fluxos da US1 à US6 | Conferidos pelos testes da tela, com a busca de verdade. Ver "Falta fazer à mão" |
| 6.6. Duas janelas e a linha de comando | No pacote, as três ao mesmo tempo, na mesma pasta, com OCR: 12 PDFs em cada resultado, 12 páginas no texto guardado, histórico das duas, entrada intacta |
| 7. Prévia (limite: 2 s) | PDF de 800 páginas, no pacote: trocar de página 0,055 s (mediana de 15; máximo 0,059 s); zoom nítido em 0,27 s |
| 8. Pacote | 10 testes passaram; `.zip` de 28,2 MB; tela pronta em 0,98 s |

A janela do pacote foi dirigida pela porta de depuração do WebView2, não com o mouse.

## Feito à mão pelo usuário, 2026-12-16

- [X] "Abrir a pasta do resultado" e "Abrir o relatório" abrem o Explorador e o Excel (nos testes,
  a abertura é um dublê).
- [X] Salvar a lista, editá-la no Excel e abri-la de volta na janela.
- [X] Arrastar uma pasta do Explorador com o mouse ([abertura.md](abertura.md)).
- [X] Ícone do SearchPDF na barra de tarefas.
- [X] Item 9 (T089): abertura num computador do escritório, 2,98 s. O usuário aceitou o tempo com
  uma medição, no lugar das duas previstas ([abertura.md](abertura.md)).

O teste também pediu ajustes: contagem num lugar fixo no andamento, ícone do SearchPDF na janela
aberta pelo Python, barra de título com as cores do tema, "Girar" na página ampliada e a divisória que
se arrasta entre a lista e a página
([spec](../spec.md), sessão de 2026-12-16).

## Falta fazer à mão

- [ ] Item 10 (T090): teste com 5 colegas (SC-001, SC-012, SC-014). Adiado em 2026-12-16: os colegas
  estão muito ocupados. Observar também se descobrem sozinhos a divisória da lista.
