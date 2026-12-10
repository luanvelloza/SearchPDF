# Quickstart: validar a 012

Roteiro para conferir, do começo ao fim, que a etapa está pronta. Os detalhes de cada aviso estão
no [contrato](contracts/events.md); o que não pode mudar na CLI, em
[cli-unchanged.md](contracts/cli-unchanged.md).

## Pré-requisitos

- Branch `feat/012-pipeline-events`, ambiente do registro: `uv sync --all-extras`.
- Windows 10/11 com o motor de OCR do Windows (para os itens manuais 6 e 7).
- Uma pasta de teste com PDFs escaneados (100 páginas cada) **fora** de qualquer pasta real de
  RH. Pode ser gerada com `tests/pdf_factory.py`.

## 1. Suíte completa e regras de arquitetura

```powershell
uv run pytest
uv run lint-imports
```

**Esperado:** tudo passa. O import-linter mostra o contrato novo ("search não depende do
terminal") como `KEPT`.

## 2. Saída idêntica (teste de ouro)

```powershell
uv run pytest tests/golden -v
```

**Esperado:** os ≥ 30 casos passam, comparados com a referência gravada da 0.9.0 (SC-002). O
`git log -- tests/golden/` mostra que os arquivos de referência só foram criados no primeiro
commit da etapa e nunca alterados depois.

## 3. Avisos e JSON

```powershell
uv run pytest tests/unit/shared/test_events_json.py tests/integration/test_events_order.py -v
```

**Esperado:** todo tipo de aviso e de pergunta vai e volta pelo JSON igual (SC-004); a ordem do
contrato §2 vale nos 4 comandos; sem ouvinte, nada é escrito (SC-003).

## 4. Cancelamento, confirmações e erro no ouvinte

```powershell
uv run pytest tests/integration/test_cancel.py tests/integration/test_confirmations.py `
              tests/integration/test_listener_error.py tests/integration/test_interrupt.py -v
```

**Esperado:**
- cancelar no meio de um PDF com OCR para antes da página seguinte; o PDF aparece como
  interrompido, sem PDF parcial; código 3 (SC-005);
- rodar de novo lê só as páginas que faltavam (SC-005b);
- "não" na nuvem dá o mesmo resultado que `--skip-cloud`; "não" no OCR, o mesmo que
  `--dry-run` (SC-006);
- ouvinte com erro: código 3, causa no log, nenhum processo sobrando;
- os testes de Ctrl+C de hoje passam sem mudar as mensagens esperadas (SC-001).

## 5. Desempenho

```powershell
git stash; git checkout v0.9.0; uv run pytest -m benchmark -s; git checkout -; git stash pop
uv run pytest -m benchmark -s
```

**Esperado:** páginas por segundo da 0.10.0 no máximo 5% abaixo da 0.9.0 (SC-007). Rodar cada
um 3 vezes e comparar as medianas.

## 6. Manual: Ctrl+C com OCR

```powershell
uv run spdf extract -t "maria" -i <pasta de teste> -o <pasta fora> --ocr -w 2
```

Apertar Ctrl+C no meio de um PDF longo.

**Esperado:**
- a execução termina em até 5 s (SC-005a), com o resumo e a linha de interrompidos de hoje;
- código 3 (`echo $LASTEXITCODE`);
- nenhum `python.exe`/`spdf.exe` sobrando no Gerenciador de Tarefas;
- rodando de novo com `-v`, o resumo mostra páginas lidas do texto guardado (as do PDF parado
  no meio) e o tempo é menor.

Repetir com o `ocr fill`, que é o caso medido pelo SC-005a:

```powershell
uv run spdf ocr fill -i <pasta de teste> -w 2
```

Apertar Ctrl+C durante "Passando o OCR". **Esperado:** termina em até 5 s, com código 3, e um
`ocr fill` seguinte lê só as páginas que faltaram.

## 7. Manual: cancelamento por script (como a janela fará)

Um script curto, fora do repositório, que:
1. roda `run_extract` com OCR numa thread, com um ouvinte que imprime cada aviso em JSON
   (`event_to_json`) e a hora;
2. chama `control.cancel(StopReason.CANCEL)` 3 s depois (`threading.Timer`).

**Esperado:**
- `stopping` sai em até 1 s depois do pedido; `run_finished` em até 5 s (SC-005a);
- `page_progress` aparece durante o OCR, só para PDFs lidos com OCR;
- `run_finished.report.interrupted` é `true`;
- cada linha impressa é JSON válido.

Rodar também com uma resposta "não" programada para `confirm_cloud_download` (com um PDF só na
nuvem, se houver OneDrive) e conferir que nada foi baixado.

## 8. Entrada intacta

O teste de integridade de sempre (hash antes e depois, nada criado na entrada) passa também com
cancelamento e com ouvinte com erro: está em `test_cancel.py` e `test_listener_error.py`.

## 9. Documentação

- `docs/adr/0018-eventos-e-cancelamento.md` existe e está no índice;
- `docs/ARQUITETURA.md` descreve os avisos, o ouvinte e a regra nova;
- `docs/CLI.md` tem a frase do Ctrl+C por página;
- `CHANGELOG.md` com a 0.10.0; `docs/ROADMAP.md` com a 012 concluída.
