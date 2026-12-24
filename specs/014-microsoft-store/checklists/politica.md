# Conferência da política de privacidade (014, SC-008, FR-023)

Cada afirmação de [textos/politica-de-privacidade.md](../textos/politica-de-privacidade.md) e como foi
conferida no programa. A política só é publicada (T065) com todas as linhas conferidas na versão final,
e esta tabela é revista a cada versão que mude o que é guardado ou enviado.

**Publicada em 2026-12-24 com 19 de 20 linhas conferidas, por decisão do autor.** A 17 descreve o que a
Microsoft faz com qualquer app da Store, e os relatórios só aparecem no Partner Center depois do envio;
o autor confere na primeira submissão (T067).

Conferido em 2026-12-22, na branch `feat/014-microsoft-store` (versão 0.11.0 em desenvolvimento). A
conferência final é a do quickstart, item 10, com a 1.0.0 (T059).

## Resumo

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 1 | Lê seus PDFs no seu computador | Nenhum módulo do SearchPDF importa biblioteca de rede: `tests/architecture/test_public_promises.py::test_the_program_has_no_network_code`. A tela não aponta para fora do pacote: `test_gui_web_offline.py` e `test_no_address_inside_the_screen` | ✅ |
| 2 | Não envia seus documentos, suas buscas nem os resultados a ninguém | Os mesmos testes da linha 1. Na janela real, tudo o que a página pede durante uma busca com revisão é `file:`, `data:` ou `blob:`: `tests/packaging/test_exe.py::test_search_and_preview_in_the_built_window` | ✅ |
| 3 | Não tem cadastro, anúncios nem rastreamento | Não há tela de conta nem endereço externo na tela (linha 1); nenhum código de rede (linha 1) | ✅ |

## O que fica guardado no seu computador

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 4 | O texto lido de páginas escaneadas, se você permitir | A pergunta antes da primeira leitura, "Não guardar" e a chave `ocr.keep_text`: `tests/unit/search/test_keep_text.py`, `tests/integration/test_keep_text.py`, `tests/ui/test_keep_text.py`, golden 32 e 33 | ✅ |
| 5 | Fica criptografado | Nenhuma palavra das páginas, do termo, dos nomes dos PDFs ou das pastas nos arquivos guardados, em UTF-8, UTF-16 e cp1252, `-wal` incluído: `tests/integration/test_nothing_readable.py`; o texto não abre com o segredo trocado: `tests/unit/extraction/ocr/test_cache.py` | ✅ |
| 6 | As últimas pastas e os últimos termos procurados ficam criptografados | `tests/unit/gui/test_store.py::test_the_history_is_not_readable` e os testes de conversão do histórico antigo; na janela real, nada legível em `janela\` nem em `janela\webview\` depois de digitar o termo e buscar: `test_search_and_preview_in_the_built_window` | ✅ |
| 7 | Suas preferências | Ficam no `config.toml` da pasta de configuração, sem dado pessoal: `tests/unit/gui/test_store.py::test_nothing_goes_to_the_config_file` | ✅ |
| 8 | Registros de erro, por até 30 dias; podem conter nomes de arquivos e pastas | `tests/unit/gui/test_records.py::test_old_files_are_pruned_when_opening`; um erro no meio do OCR não leva o texto da página para o registro: `test_an_error_in_the_middle_of_the_ocr_leaves_no_page_text` | ✅ |
| 9 | Registros completos, só se você ligar, por até 30 dias; contêm o que você procurou e nomes de arquivos e pastas | Só com "Gravar o registro completo" ligado (`log_completo`); o conteúdo é o do `--log-file` da linha de comando (termo, pastas, arquivos, páginas). Prazo: `test_old_files_are_pruned_when_opening`; texto das páginas fora: `test_an_error_in_the_middle_of_the_ocr_leaves_no_page_text` | ✅ |
| 10 | Os registros não são criptografados, para que você possa ler | Ficam em texto em `erros\` e `logs\`; a explicação está nas Preferências: `tests/ui/test_preferences.py::test_about_shows_the_version_and_opens_the_links_by_name` | ✅ |

## Como apagar

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 11 | Nas abas Preferências e Páginas escaneadas | "Apagar histórico" e "Apagar registros": `tests/ui/test_preferences.py`; o texto guardado: `tests/ui/test_scanned.py` e "Apagar" ao passar para "Não": `tests/ui/test_keep_text.py` | ✅ |
| 12 | Ao desinstalar a versão da Store, tudo o que o programa guardou é apagado | `tests/packaging/test_msix.py::test_uninstalling_leaves_nothing` (a pasta do pacote some; as outras formas ficam iguais) | ✅ |
| 13 | Nas outras versões, siga o guia de instalação | `docs/INSTALACAO.md`, seção 5, "Apagar": pela janela, pelo terminal e as pastas a apagar depois de remover o executável ou a instalação pelo Python; o mesmo no `LEIA-ME.txt` do executável. Seções conferidas por `tests/architecture/test_install_guides.py` | ✅ |
| 14 | Os arquivos que você extraiu ou salvou continuam onde estão | Resultado extraído pelo app da Store fica igual depois de desinstalar: `test_uninstalling_leaves_nothing`. O `remover.cmd` do executável só apaga a pasta do programa e tira o `spdf` do PATH (`packaging/windows/spdf-path.ps1`, `Remove-SpdfFolder`); os resultados ficam na pasta que a pessoa escolheu | ✅ |

## O que a Microsoft pode receber

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 15 | Windows, Store e WebView2 podem enviar dados técnicos à Microsoft | Aviso, não promessa do SearchPDF: os dados obrigatórios do WebView2 não podem ser desligados por um programa ([research R9](../research.md#r9-webview2-quieto)) | ✅ |
| 16 | O SearchPDF desliga os envios opcionais do WebView2 que um programa pode desligar | Na janela real: verificação de endereços (SmartScreen), preenchimento automático e senhas desligados, e o processo do WebView2 com `--edge-webview-disable-crash-reporting=1`: `tests/packaging/test_exe.py::test_webview2_is_quiet_in_the_built_window`. Sem a classe derivada a opção não aparece (controle negativo, medido em 2026-12-22). Falha ao aplicar volta ao modo normal: `tests/unit/gui/test_quiet_webview.py` | ✅ |
| 17 | A Microsoft Store mostra ao desenvolvedor estatísticas de uso e de falhas | Fato do Partner Center, conferido pelo autor no Partner Center, com o app enviado | ⏳ T067 |

## Arquivos no OneDrive

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 18 | Se um PDF estiver só na nuvem, o Windows precisa baixá-lo para o SearchPDF ler | O SearchPDF pergunta antes de baixar: `tests/integration/gui/test_run_session.py::test_cloud_question_answered_no` e `..._yes`; `tests/unit/discovery/test_cloud.py` | ✅ |

## Mudanças e contato

| # | Afirmação | Como foi conferida | Situação |
|---|---|---|---|
| 19 | Se a política mudar, a data e a versão mudam | Regra do FR-023: esta tabela é revista a cada versão que mude o que é guardado ou enviado | ✅ |
| 20 | Contato: atendimento@dynamai.com.br | Endereço decidido pelo autor (spec) | ✅ |

## Promessas além da política (FR-022)

Nenhum texto da janela, README, guias, CHANGELOG, site ou textos da Store promete que "nada é
enviado": `tests/architecture/test_public_promises.py::test_no_text_promises_that_nothing_is_sent`. A
frase da 0.11.0 no CHANGELOG foi corrigida (achada por esse teste).

## Procura dos termos com a janela real (SC-002)

`tests/packaging/test_exe.py::test_search_and_preview_in_the_built_window`: o `spdf-gui.exe` gerado,
dirigido pela porta de depuração do WebView2, busca "MARIA JOSÉ" em `Recursos Humanos\a\folha.pdf` e
`Recursos Humanos\b\ponto.pdf` e mostra a página ao lado. Depois de fechar, nenhuma ocorrência de
"maria jos", do CPF, do cargo, dos nomes dos PDFs ou da pasta em `janela\` (com `janela\webview\`), na
pasta do texto guardado e na de configuração, em UTF-8, UTF-16 e cp1252; fora só `erros\` e `logs\`.
