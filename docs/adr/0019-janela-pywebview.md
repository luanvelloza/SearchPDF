# ADR 0019 — Janela com pywebview e WebView2: tela do protótipo, sem servidor, processo de prévia

- **Status:** Aceito
- **Data:** 2026-12-14

> **Atualização (014):** a janela desliga os envios opcionais do WebView2 (verificação de endereços e relatórios de falha) e o preenchimento automático, só para o SearchPDF. Detalhes em `specs/014-microsoft-store/research.md`, R9.

## Contexto

A etapa 013 dá ao `spdf` uma janela (aplicativo SearchPDF) para quem não usa o terminal. A
constituição 2.4.0 a admite como componente opcional e segundo cliente do `search`, ao lado do
console. As condições vêm da spec e do plano (`specs/013-gui`):
- **Mesmo resultado que a CLI:** a janela usa os pipelines, os avisos e o cancelamento da 012
  (ADR 0018), sem regra de busca própria.
- **100% local (Princípio II):** os termos, os caminhos e as imagens das páginas são dados
  pessoais e não podem passar por uma porta que outro programa da máquina consiga abrir.
- **Abertura em até 2 s (SC-002)** num computador comum do escritório.
- **Design aprovado:** o protótipo em HTML, CSS e JavaScript (`specs/013-gui/design/prototipo`),
  testado com colegas, com tema claro e escuro, foco visível, zoom e página ampliada.
- **PDFium numa thread só:** o pypdfium2 não é thread-safe (ADR 0009), e a janela precisa
  desenhar páginas enquanto uma execução usa o PDFium no mesmo processo (`-w 1` e a exportação).
- **Mesmo pacote:** a janela vai na pasta do executável (ADR 0015) e, depois, na Store (014).

Um spike em 2026-12-10 mediu a abertura (i5-14600KF, mediana de 5 execuções, desde o início do
processo):

| | Janela aparece | Tela pronta | spdf carregado por trás | 1ª execução |
|---|---|---|---|---|
| pywebview pelo Python | 0,57 s | 0,77 s | 0,87 s | 2,07 s |
| **pywebview empacotado (cx_Freeze)** | **0,52 s** | **0,73 s** | **0,80 s** | **1,41 s** |
| Tkinter empacotado | 0,10 s | 0,10 s | 0,24 s | 0,49 s |

## Decisão

- **pywebview com o WebView2:** a janela é do [pywebview](https://github.com/r0x0r/pywebview)
  6.2.1, que usa o WebView2 (o motor do Edge que vem no Windows).
  - A tela é a do protótipo: HTML, CSS e JavaScript puros, em arquivos do pacote
    (`spdf/gui/web`). Não há framework nem etapa de build.
  - O Python fica com tudo o que não é tela.
- **O WebView2 Runtime é exigido, nunca o motor antigo:**
  - o `spdf-gui` força `gui="edgechromium"` e confere o runtime antes de criar a janela (chave
    `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` do EdgeUpdate, em HKLM e HKCU);
  - sem ele, uma caixa de mensagem do Windows (`MessageBoxW`, sem o pywebview) explica o que
    falta, onde baixá-lo da Microsoft e que a linha de comando continua funcionando; a saída é
    com o código 1;
  - o MSHTML (Internet Explorer) não roda o CSS e o JavaScript da tela: cair para ele daria uma
    janela quebrada em vez de uma explicação.
- **Nenhuma porta:**
  - a página é carregada por `file://` (`spdf/gui/web/index.html`). Com `file://`, o pywebview
    não sobe o servidor HTTP (conferido no código da 6.2.1);
  - os dados passam só pela ponte, dentro do processo;
  - um teste de arquitetura confere que nada em `web/` aponta para um endereço de fora.
- **Ponte em uma direção, com espera longa:**
  - a tela chama os métodos da classe `GuiApi` (`window.pywebview.api.*`), e cada chamada roda numa
    thread do pywebview;
  - durante uma execução, a tela chama `next_events(run_id, after)` em laço. O Python devolve na
    hora os avisos acumulados ou espera até 0,25 s por um;
  - os avisos vão em lotes: de vários `page_progress` do mesmo PDF, só o último. Cada aviso vai no
    mesmo JSON da 012 (`event_to_json`);
  - só dois eventos raros, causados pela pessoa, chamam a tela pelo `evaluate_js`: fechar a janela
    e soltar uma pasta;
  - o Python manda códigos e dados; os textos em português ficam na tela.
- **Processo de prévia:**
  - as páginas são desenhadas num processo separado (`multiprocessing`, *spawn*), aberto depois de
    a janela aparecer e fechado com ela. A janela fala com ele por um `Pipe`;
  - o PDF é aberto só para leitura e desenhado na largura da vista, com o lado maior limitado a
    4.096 px;
  - a imagem volta à tela em JPEG (Pillow, qualidade 85) pela ponte, e nada é gravado em disco;
  - o zoom muda a escala na tela na hora e pede a imagem nova 200 ms depois do último passo. Só o
    pedido mais recente vale;
  - o destaque do termo usa o `matching.locate` e os retângulos do texto no PDFium. Uma página
    lida por OCR não tem destaque.
- **Programa e comando:**
  - o programa da janela é o `spdf-gui` (`spdf.gui:main`): `spdf-gui.exe` sem console no
    executável, `[project.gui-scripts]` pelo Python;
  - o `spdf gui` abre a janela desligada do terminal e devolve o código 0 na hora;
  - sem o extra `gui` instalado, explica como instalar e sai com o código 2, como um motor de OCR
    que falta.
- **Extra `gui`:** `pywebview>=6.2.1,<7` e `pillow>=13,<14`. O executável sempre traz a janela:
  o `freeze.py` ganha o segundo executável e deixa de fora as plataformas do pywebview que não são
  do Windows.
- **Camadas (import-linter):**
  - `spdf.cli` e `spdf.gui` ficam no topo, e nenhum importa o outro;
  - `webview`, `PIL` e `clr` só são importados no `spdf.gui`.

### Dependências novas (conferência da ADR 0017)

| Pacote | Versão | Autor | Origem | Licença | Entra por |
|---|---|---|---|---|---|
| pywebview | 6.2.1 | Roman Sirokov | github.com/r0x0r/pywebview | BSD-3-Clause | extra `gui` |
| pythonnet | 3.2.1 | The Contributors of the Python.NET Project | github.com/pythonnet/pythonnet | MIT | pywebview |
| clr-loader | 0.3.1 | Benedikt Reinartz | github.com/pythonnet/clr-loader | MIT | pythonnet |
| cffi | 2.1.1 | Armin Rigo, Maciej Fijalkowski | github.com/python-cffi/cffi | MIT-0 | clr-loader |
| pycparser | 3.12 | Eli Bendersky | github.com/eliben/pycparser | BSD-3-Clause | cffi |
| proxy-tools | 0.1.0 | Jonathan Tushman | github.com/jtushman/proxy_tools | MIT | pywebview |
| bottle | 0.13.5 | Marcel Hellkamp | github.com/bottlepy/bottle | MIT | pywebview (o servidor não é usado) |
| typing-extensions | 4.16.0 | Guido van Rossum e outros | github.com/python/typing_extensions | PSF-2.0 | pywebview (já está no `uv.lock`) |
| SDK do WebView2 (DLLs) | 1.0.3856.49 | Microsoft | pacote NuGet `Microsoft.Web.WebView2`, dentro do pacote do pywebview | licença da Microsoft de três cláusulas, no estilo BSD-3-Clause | pywebview |
| Pillow | 13.0.0 | Jeffrey A. Clark e colaboradores | github.com/python-pillow/Pillow | MIT-CMU | extra `gui` (já está no `uv.lock`, pelo grupo `dev`) |
| Playwright | 1.65.2 | Microsoft Corporation | github.com/microsoft/playwright-python | Apache-2.0 | grupo `ui`, só nos testes |
| greenlet | 3.5.6 | Alexey Borzenkov; mantido por Jason Madden | github.com/python-greenlet/greenlet | MIT AND PSF-2.0 | Playwright, só nos testes |

- Nenhum copyleft. Todas as licenças já estão na lista permitida de `scripts/licenses.py`.
- **Quarentena:** todas as versões da tabela resolvem com o `exclude-newer` de hoje
  (2026-12-01), conferido em 2026-12-14.
- **Playwright:** o pacote traz o driver do Playwright com o Node.js (cerca de 113 MB
  instalados), só no ambiente de desenvolvimento; nada disso vai no pacote do SearchPDF.
- **DLLs do WebView2:** são as do pacote do pywebview: `Microsoft.Web.WebView2.Core.dll`,
  `Microsoft.Web.WebView2.WinForms.dll` e `WebView2Loader.dll` de cada arquitetura.
  - Licença conferida na página do NuGet da versão 1.0.3856.49 (2026-12-14). É uma licença de três
    cláusulas que nomeia a Microsoft na cláusula de endosso, sem identificador SPDX.
  - Ela pede que o aviso acompanhe a distribuição em binário. Por isso o texto vai para a pasta
    `licencas` do pacote, e a origem fica registrada em `packaging/license-overrides.toml`.
- **`WebBrowserInterop.*.dll`:** são do próprio pywebview e estão na licença dele.
- **Outras plataformas:** o `uv.lock` registra também o que o pywebview pede só no macOS
  (pyobjc 13.1, MIT) e numa plataforma que o spdf não usa (qtpy 2.4.3, MIT). Ficam no registro
  com o hash, mas nunca são instaladas no Windows nem vão no pacote.
- **O que não vai no pacote:**
  - o WebView2 Runtime é do Windows;
  - o Playwright usa o Edge instalado (`channel="msedge"`) e não baixa navegadores.

## Consequências

**Positivas:**
- O design aprovado com os colegas vira a janela quase sem mudança, e a tela pode ser testada no
  navegador e pelo Playwright.
- A abertura medida (0,73 s até a tela pronta, empacotada) fica bem abaixo dos 2 s.
- Nenhuma porta aberta: outro programa da máquina não lê o que a janela mostra.
- Uma rajada de avisos (milhares de PDFs sem OCR) não trava a tela, porque é a tela que dita o
  ritmo.
- Um PDF que trave o PDFium derruba só o processo de prévia, que é reaberto no pedido seguinte.

**Negativas / riscos:**
- A janela depende do WebView2 Runtime. Ele vem no Windows 11 e chegou ao Windows 10 pelas
  atualizações, mas pode faltar num Windows 10 desatualizado: a janela explica e a CLI continua.
- O pacote cresce cerca de 9 MB (pywebview e pythonnet ~3 MB, Pillow ~6 MB; medir no quickstart).
- Mais um processo (a prévia), além dos auxiliares da 012.
- Uma página lida por OCR aparece sem o termo destacado.
- Falta medir a abertura num computador do escritório (quickstart, item 9).
- Falta conferir, na primeira tarefa da US1, que o WebView2 entrega o caminho de uma pasta
  arrastada.
- Duas linguagens na janela (Python e JavaScript). O JavaScript fica sem framework e sem build,
  como no protótipo.

## Alternativas consideradas

- **Tkinter:** rejeitado. Abre 0,6 s antes, mas a aparência é datada, e o design aprovado (cores,
  cartões, foco, tema escuro, zoom) teria que ser refeito à mão, widget por widget.
- **PySide6 / Qt:** rejeitado. É LGPL, acrescenta cerca de 100 MB ao pacote e é outro jeito de
  desenhar, diferente do protótipo.
- **Flet (Flutter):** rejeitado. Outro motor de desenho e outro processo, e o protótipo não seria
  reaproveitado.
- **NiceGUI:** rejeitado. Sobe um servidor web local, com uma porta que outro programa da máquina
  pode abrir.
- **Tauri, Electron, WinUI/WPF:** rejeitado. Outra linguagem (Rust, JavaScript, C#) e outro
  ecossistema para manter; o Electron leva um Chromium inteiro (100 MB+).
- **Levar o WebView2 Runtime no pacote (Fixed Version):** rejeitado. Cerca de 150 MB para um caso
  raro.
- **O servidor HTTP do pywebview (bottle) numa porta aleatória:** rejeitado. Uma porta aberta com
  dados pessoais.
- **Empurrar cada aviso com `evaluate_js`:** rejeitado. Uma chamada à thread da tela por aviso, e
  as rajadas travariam a tela.
- **Consultar a cada X ms:** rejeitado. Atraso fixo ou consultas inúteis; a espera longa evita os
  dois.
- **Desenhar a prévia no processo da janela, com uma trava global do PDFium:** rejeitado. Exigiria
  pôr a mesma trava em todo uso do PDFium dentro dos pipelines.
- **Imagens das páginas em arquivos temporários (`file://`):** rejeitado. Imagens de documentos
  com dados pessoais ficariam em disco.
