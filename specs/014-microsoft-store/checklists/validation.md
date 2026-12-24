# Validação da 014

Resultados do pacote e do [quickstart](../quickstart.md). O que depende do autor, de outro
computador ou da Store está no fim, em aberto.

## Pacote de teste (T042), 2026-12-22, máquina de desenvolvimento, versão 0.11.0

Windows 11 Home, build 26300, modo de desenvolvedor. Pacote de teste `SearchPDF.Teste`, gerado
por `scripts/build_msix.py` a partir do programa do `scripts/build_exe.py` (o mesmo do `.zip`).

| Verificação | Resultado |
|---|---|
| Pacote | Gerado em 10 s; 40 imagens e um `resources.pri` único com elas (41 entradas, nada do programa) |
| Testes com o pacote instalado (T041) | 6 passaram: conteúdo e licenças, `spdf 0.11.0 (Microsoft Store)` pelo alias, dados em `LocalState`, mesmo resultado do executável (SC-006), atualização para 0.11.1.0 mantendo os dados, desinstalação sem sobras (SC-004) |
| Outras formas de instalação | `%LOCALAPPDATA%\spdf` e `%APPDATA%\spdf` iguais antes e depois (só leitura de nome, tamanho e data) |
| 50 aberturas (T040, SC-009) | 50 de 50 com o título e fechadas pelo pedido. Menu Iniciar: título em 0,75 s (mediana), 1,17 s (maior). `spdf gui`: 0,85 s e 0,89 s. Fechamento: até 0,93 s |
| Depois | Pacote de teste removido; nenhuma pasta em `Packages` e nenhum alias `spdf.exe` sobrando |

A falha vista uma vez no teste técnico antes da spec (janela sem título após 5 s) não se repetiu
nas 54 aberturas (4 de ensaio e 50). A causa continua desconhecida; o script pode repetir a
verificação com qualquer pacote instalado (`--name`).

## Privacidade (US4), 2026-12-22, mesma máquina

| Verificação | Resultado |
|---|---|
| WebView2 quieto no executável gerado (T045) | SmartScreen, preenchimento automático e senhas desligados; o processo do WebView2 com `--edge-webview-disable-crash-reporting=1`. Controle negativo, sem a classe derivada: as três opções desligadas, mas sem a opção dos relatórios de falha |
| Janela real com busca e revisão (T050) | Tudo o que a página pediu foi `file:`, `data:` ou `blob:`; nenhuma palavra das páginas, do termo, dos PDFs ou da pasta em `janela\` (com `webview\`), no texto guardado e na configuração |
| Testes com o pacote instalado | 6 passaram, agora também com o resultado extraído intacto depois de desinstalar |
| 50 aberturas com o WebView2 quieto (SC-009) | 50 de 50. Título: 0,86 s (mediana), 1,38 s (maior); fechamento até 0,89 s. Pacote removido depois, sem alias sobrando |
| Política | Tabela em [politica.md](politica.md): 19 de 20 afirmações conferidas (o guia de instalação, na US5); falta o fato do Partner Center, conferido com o app enviado (T067) |

## Quickstart com a versão final (T059), 2026-12-22, versão 1.0.0

Mesma máquina. PDFs fictícios de `scripts/make_sample.py` (com `--scanned 20`); dados sempre em
pastas isoladas ou na pasta do pacote de teste.

| Item | Como | Resultado |
|---|---|---|
| 1. Suíte e regras | `pytest` em partes, `lint-imports`, `pytest -m ui` | Unidade 866 + 249 da janela, integração 321, ouro 33, tela 105; 6 contratos. Executável 11 e pacote da Store 6 (`-m packaging`) |
| 2. Nada legível e dados que não abrem | `test_nothing_readable.py`; janela real com `janela\webview\` (`test_exe.py`); dado alterado: `test_cache.py` (texto, linha trocada, segredo), `test_protection.py`, histórico com defeito (`test_store.py`) | Zero ocorrências; o que não abre conta como inexistente e é lido de novo. **2.4 é do autor** (T060) |
| 3. Desempenho (SC-005) | `pytest -m benchmark tests/benchmark/test_cache_protection.py` | 10 mil páginas: 0,08 s → 0,17 s (+0,09 s; limite +2 s) |
| 4. Guardar ou não (SC-007) | `test_keep_text` (unidade, integração, tela) e à mão: `extract --ocr < NUL` e `ocr fill < NUL` | Sem terminal: não esperou, avisou, nenhum banco criado, a escolha continuou `ask`; o `fill` saiu com código 2 e a explicação |
| 5. Dados da versão anterior | O `spdf.exe` **publicado da 0.11.0** (`dist\`) criou o banco legível com 20 páginas; depois a 1.0.0 | Aviso uma vez, com as 20 páginas; banco apagado; na segunda vez, sem aviso. Com o banco antigo aberto por outro processo: a busca funcionou, o conteúdo foi apagado e o arquivo sumiu na execução seguinte. Histórico: `test_legacy_notice.py` |
| 6. App instalado | Pacote de teste 1.0.0.0 | `spdf 1.0.0 (Microsoft Store)`; busca com `--ocr -w 2` pelo alias; dados só em `LocalState\spdf`; `%LOCALAPPDATA%\spdf` e `%APPDATA%\spdf` iguais antes e depois (291 arquivos, só nome, tamanho e data). Atualização: `test_an_update_keeps_the_data`. Ícone no menu Iniciar: conferido pelo autor (2026-12-24) |
| 7. Mesmo resultado (SC-006) | A mesma busca com OCR no app da Store, no executável e na forma uv | Relatórios e PDFs idênticos (15 linhas, 11 PDFs; código 3 pelos PDFs corrompido e com senha da amostra) |
| 8. 50 aberturas (SC-009) | `check_installed_app.py --times 50` | 50 de 50; título em 0,85 s (mediana), 1,27 s (maior) |
| 9. Desinstalar (SC-004) | `Remove-AppxPackage` | Pacote, pasta do pacote e alias removidos; resultados extraídos intactos; dados da outra forma iguais. Só "com dados de outra forma" (esta máquina tem); "sem" está no teste com perfil vazio |
| 10. Privacidade (SC-008) | `test_webview2_is_quiet_in_the_built_window`, [politica.md](politica.md), `test_records.py`, `test_public_promises.py`, `test_preferences.py` | Quatro opções conferidas; 19 de 20 afirmações (a 17 com o app enviado, T067); registro sem texto das páginas; nenhuma promessa além da do FR-019. **Do autor:** 10.2 (sem Wi-Fi e sem cabo) ✅ (2026-12-24); 10.4 com o navegador de verdade, depois de a política estar no ar (T066) |

## Testes do autor (2026-12-24)

Com os pacotes de teste da 1.0.0 (`spdf-1.0.0-dev-windows-x64.zip` e o pacote de teste da Store),
feitos do commit `be35187`.

| Teste | Resultado |
|---|---|
| Executável num PC com Windows 10 | ✅ Funciona, num computador antigo |
| Busca com Wi-Fi e cabo desligados (10.2) | ✅ Funciona igual |
| Ícone no menu Iniciar (item 6) | ✅ Certo |
| Pacote da Store num Windows 10 (T043) | Não testado: no Windows 10 foi usado o executável |
| Primeira busca de uma pessoa nova (SC-001) | Não medido. Impressão do autor: rápido no computador antigo com Windows 10. Fica para depois do lançamento |
| Arquivos guardados em outra conta do Windows (2.4, SC-003) | Fica para depois do lançamento |
| Links da janela no navegador (10.4) | Depois de o repositório ficar público (T066) |

## Em aberto

- [X] T043 **(autor)**: encerrada por decisão do autor (2026-12-24). O executável funciona no
  Windows 10; o pacote da Store não foi testado nele, e o `MinVersion` continua 10.0.19041
  ([R14](../research.md#r14-versão-mínima-do-windows)).
- [ ] Quickstart, itens 2.4 e 10.4 **(autor)**. 10.2 e a conferência visual do item 6: ✅ 2026-12-24.
- [ ] Arquivos guardados em outra conta do Windows (SC-003) e a primeira busca de uma pessoa nova
  (SC-001), pelo autor (T060). Adiados para depois do lançamento (2026-12-24).
- [ ] Instalação pela Store num computador sem o SearchPDF (T068).
