# Quickstart: validar a 013

Roteiro para conferir, do começo ao fim, que a janela está pronta. Os formatos estão nos
contratos ([ponte](contracts/bridge.md), [tela](contracts/ui.md), [CLI](contracts/cli.md)); as
decisões, em [research.md](research.md).

## Pré-requisitos

- Branch `feat/013-gui`, ambiente do registro: `uv sync --locked --all-extras` (traz o extra
  `gui`).
- Windows 10/11 com o WebView2 Runtime e o motor de OCR do Windows.
- Microsoft Edge instalado (testes da tela, marcador `ui`).
- Uma pasta de teste **fora** de qualquer pasta real de RH, com PDFs de texto, PDFs escaneados e
  dois nomes parecidos. Pode ser gerada com `scripts/make_sample.py` / `tests/pdf_factory.py`.

## 1. Suíte, regras de arquitetura e CLI idêntica

```powershell
uv run pytest
uv run lint-imports
uv run pytest tests/golden -v
```

**Esperado:** tudo passa. O import-linter mostra os contratos novos (`gui` independente da `cli`,
nada importa `gui`, `webview`/`PIL`/`clr` só no `gui`) como `KEPT`. O teste de ouro passa **sem
regravar** a referência (SC-007).

## 2. Mesmo resultado que a CLI (SC-003)

```powershell
uv run pytest tests/integration/gui/test_same_as_cli.py -v
```

**Esperado:** para cada caso, o `ExtractOptions` da janela é igual ao da CLI (fora a hora), e as
duas pastas de resultado têm os mesmos PDFs, a mesma subpasta `aproximados\` e o mesmo relatório.

## 3. Entrada intacta (SC-008)

```powershell
uv run pytest tests/integration/gui/test_input_untouched.py -v
```

**Esperado:** o hash de todos os arquivos da entrada e a listagem da árvore são os mesmos antes e
depois de extrair, revisar, extrair as marcadas, abrir uma lista, ver páginas e preparar uma pasta.

## 4. Testes da tela

```powershell
uv run --group ui pytest -m ui -v
```

**Esperado:** os roteiros do [contrato da tela](contracts/ui.md#6-o-que-os-testes-da-tela-conferem)
passam com a busca de verdade (teclado, parar, nuvem, lista de 5.000 linhas, prévia, tema, janela
pequena, preferências).

## 5. Abrir a janela pelo terminal

```powershell
uv run spdf gui
```

**Esperado:** o terminal volta na hora; a janela "SearchPDF" abre, com o destino
`Documentos\SearchPDF` na primeira vez. Num ambiente sem o extra `gui`
(`uv run --no-extra gui spdf gui`), a mensagem explica como instalar e o código é 2.

## 6. Fluxos manuais (US1 a US6)

Com a janela aberta (`uv run spdf-gui`), na pasta de teste:

1. **US1:** extrair as páginas de um nome; o resumo mostra exatas e aproximadas; "Abrir a pasta
   do resultado" abre o Explorador. Repetir com o OCR desligado numa pasta com escaneadas: o aviso
   em destaque e "Procurar de novo incluindo as escaneadas".
2. **US2:** com OCR, acompanhar a página em leitura; Parar → "Parando…" em até 1 s, fim em até
   5 s, resumo de execução interrompida. Fechar a janela no meio pede confirmação.
3. **US3:** "Revisar antes de extrair", desmarcar o nome parecido, extrair as marcadas; salvar a
   lista, editá-la no Excel, abrir de volta: conferência com andamento e o aviso antes de extrair.
4. **US4:** ver páginas, zoom (botões, teclas, Ctrl + roda), arrastar, "Ampliar", ← e →, Esc;
   apagar um PDF de origem e tentar vê-lo: a explicação de que o arquivo não está mais lá.
5. **US5:** preparar a pasta (estimativa, pergunta, Parar, preparar de novo só o que faltava),
   conferir com `uv run spdf ocr` os mesmos números, apagar o texto guardado.
6. **Duas janelas e a linha de comando (FR-015):** abrir duas janelas e, ao mesmo tempo, rodar
   um `uv run spdf extract` na mesma pasta; as três terminam com o resultado certo, sem estragar
   o texto guardado nem o histórico.
7. **US6:** ligar o OCR nas preferências e ver em `uv run spdf config`; mudar "Usar vários
   processos" para 2 e ver `run.workers = 2`; `spdf config reset run.workers` volta ao automático
   na janela ao reabrir as preferências.

## 7. Prévia rápida (SC-013)

Num PDF de centenas de páginas, abrir uma página da lista e mudar o zoom.

**Esperado:** a página aparece em até 2 s; o zoom responde na hora (escala) e fica nítido em até
2 s. O log de desempenho da prévia (com o log completo ligado) mostra o tempo de cada desenho.

## 8. Pacote do executável

```powershell
uv run python scripts/build_exe.py
uv run pytest -m packaging -v
```

**Esperado:** a pasta tem `spdf.exe` e `spdf-gui.exe` com o ícone do SearchPDF; o teste abre
`spdf-gui.exe` no modo de verificação (`SPDF_GUI_SMOKE`) e lê os tempos; a lista de licenças traz
pywebview, pythonnet, clr-loader, cffi, pycparser, proxy-tools, bottle, typing-extensions, Pillow e
o SDK do WebView2. Anotar o tamanho do `.zip` (esperado: cerca de 9 MB a mais que a 0.10.0).

## 9. Abertura num computador do escritório (SC-002)

Levar o `.zip` para o computador mais lento de um colega e rodar duas vezes:

```powershell
$env:SPDF_GUI_SMOKE = "$env:TEMP\searchpdf-tempos.json"; .\spdf-gui.exe; Get-Content $env:TEMP\searchpdf-tempos.json
```

**Esperado:** tela pronta em até 2 s; na primeira abertura depois de ligar o computador, até 4 s.

## 10. Teste com colegas (SC-001, SC-012, SC-014)

Com a janela pronta, 5 colegas que nunca a viram:
- extrair as páginas de um nome sem ajuda em até 2 minutos (SC-001, ao menos 4 de 5);
- repetir uma busca recente em até 20 s (SC-012);
- revisar uma lista com 20 aproximados e extrair as marcadas em até 3 minutos (SC-014).

Registrar o resultado em `specs/013-gui/checklists/validation.md`.
