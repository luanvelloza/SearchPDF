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
| Política | Tabela em [politica.md](politica.md): 18 de 20 afirmações conferidas; faltam o guia de instalação (T052) e o fato do Partner Center (T064) |

## Em aberto

- [ ] T043 **(autor)**: instalar o mesmo pacote num Windows 10 22H2. Sem esse teste, `MinVersion`
  passa a 10.0.22000 e a página da Store diz "Windows 11".
- [ ] Quickstart, itens 1 a 10, com a versão final (T059).
- [ ] Arquivos guardados em outra conta do Windows (SC-003) e a primeira busca de uma pessoa nova
  (SC-001), pelo autor (T060).
- [ ] Instalação pela Store num computador sem o SearchPDF (T068).
