# Validação final da 012 (T042)

Itens do [quickstart](../quickstart.md). Máquina: Intel Core i5-14600KF (14 processos), 32 GB,
Windows 11. Data: 2026-12-09.

## Automáticos

- [x] **1. Suíte completa e arquitetura:** `uv run pytest`: 866 testes passaram (12 de
  benchmark/empacotamento fora, como sempre); `uv run lint-imports`: 3 contratos mantidos,
  inclusive "The search does not depend on the terminal (012 FR-018)".
- [x] **2. Saída idêntica:** `uv run pytest tests/golden`: 31 casos iguais à referência da 0.9.0.
  `git log -- tests/golden/expected` mostra só `b6ec033` (a gravação da T002). Em cada caso, o
  resumo montado só com os avisos bate com o relatório (SC-003), e cada aviso volta igual do
  JSON (SC-004).
- [x] **3. Avisos e JSON:** `tests/integration/test_events_order.py` e
  `tests/unit/shared/test_events_json.py` passam. O andamento pela fila entre processos foi
  conferido com o motor do Windows e `-w 2` (`test_page_progress_through_the_queue`).
- [x] **4. Cancelamento, confirmações e erro no ouvinte:** `test_cancel.py`,
  `test_confirmations.py`, `test_listener_error.py` e `test_interrupt.py` passam.
- [x] **5. Desempenho:** ver [benchmark.md](benchmark.md). Nenhuma medida ficou mais lenta (meta:
  no máximo 5% abaixo).
- [x] **8. Entrada intacta:** os testes de cancelamento, confirmação e erro no ouvinte usam as
  árvores com conferência de integridade (hash antes e depois).
- [x] **9. Documentação:** ADR 0018 no índice; `docs/ARQUITETURA.md` (§3, §4 regra 5, §7 "Avisos,
  ouvinte e cancelamento", §8, §9); `docs/CLI.md` (frase do Ctrl+C no `extract`/`--from-csv`, no
  `find` e no `ocr fill`); `CHANGELOG.md` com a 0.10.0; `docs/ROADMAP.md` com a 012 concluída.

## Manuais

- [x] **7. Cancelamento por script** (como a janela fará): `run_extract` numa thread, motor do
  Windows, `-w 2`, 3 PDFs escaneados de 100 páginas, `control.cancel(StopReason.CANCEL)` 3 s
  depois (`threading.Timer`), ouvinte que imprime cada aviso em JSON.
  - `stopping` 0,09 s depois do pedido (meta ≤ 1 s); `run_finished` 0,18 s depois (meta ≤ 5 s);
  - `page_progress` durante o OCR (18 avisos, só dos PDFs em leitura);
  - `run_finished.report.interrupted` verdadeiro, código 3, os 3 PDFs interrompidos;
  - 26 avisos, todos JSON válido; `stopping` uma vez; nenhum processo filho vivo depois.
  - Achado e corrigido: um PDF que o pool já tinha passado para a fila interna dos processos
    começava depois do pedido e lia uma página. Agora cada tarefa confere o pedido antes de
    começar ("nenhum PDF novo começa", contracts/events.md §5).
  - A resposta "não" ao `confirm_cloud_download` com um PDF de verdade só na nuvem não foi
    feita (sem OneDrive configurado para o teste); está coberta pelos testes com a nuvem
    simulada (`test_confirmations.py`, SC-006).
- [x] **6. Ctrl+C de verdade com OCR** (depende de uma pessoa no teclado):
  - `uv run spdf extract -t "maria" -i <pasta> -o <fora> --ocr -w 2`, Ctrl+C no meio de um PDF
    longo: termina em até 5 s, com o resumo e a linha de interrompidos de hoje, código 3, nenhum
    `python.exe` sobrando; rodando de novo com `-v`, páginas lidas do texto guardado e tempo
    menor;
  - `uv run spdf ocr fill -i <pasta> -w 2`, Ctrl+C durante "Passando o OCR": até 5 s, código 3,
    e o `ocr fill` seguinte lê só as páginas que faltaram.
  - Feito pelo usuário no teclado, com o motor do Windows: os dois comandos pararam como
    esperado.
  - Achado e corrigido: Ctrl+C logo depois de começar (antes de a barra andar) matava os
    processos auxiliares que ainda estavam abrindo. A 0.10.0 então terminava com
    `BrokenProcessPool`; corrigido em `0d9524d` (um processo perdido depois de um pedido de
    parada encerra a execução como interrompida). Sobrava um traceback por processo na tela;
    corrigido em `782e540` (`WorkerPool`: no Windows, os processos auxiliares nascem sem
    receber o Ctrl+C). Conferido com Ctrl+C de verdade num console separado: sem a correção,
    43 tracebacks em 12 execuções; com ela, nenhum, sempre com o código 3
    (`tests/integration/test_worker_pool.py`).
