# Research: SearchPDF na Microsoft Store (014)

Decisões da Fase 0. As medidas são de 2026-12-18, neste computador (Windows 11, build 26300), com
textos fictícios. O teste do pacote está na branch `spike/014-msix`.

## R1. Formato do pacote

**Decisão:** MSIX, gerado a partir da pasta do `build_exe.py`, com **um** aplicativo
(`spdf-gui.exe`) e o `spdf.exe` como alias de execução de console. Só a capacidade `runFullTrust`.

**Motivo:** a Store assina o MSIX de graça e cuida das atualizações; o pacote de teste instalou,
abriu a janela, rodou o `spdf` com OCR e dois processos, e desinstalou.

**Detalhes conferidos com o `makeappx`:**
- o alias de console pede `uap5:AppExecutionAlias` com `desktop4:Subsystem="console"`, e o
  `Application` precisa de `desktop4:SupportsMultipleInstances="true"`;
- o quarto número da versão é da Store e fica 0; o primeiro não pode ser 0 (R12);
- o pacote de teste tem 29,9 MB.

**Alternativas:** instalador EXE/MSI na Store (certificado pago, hospedagem e atualização por nossa
conta); dois aplicativos no pacote (o `spdf` ganharia um bloco inútil no menu Iniciar).

## R2. Ferramentas de empacotamento

**Decisão:** `makeappx` e `makepri` do pacote NuGet oficial `Microsoft.Windows.SDK.BuildTools`
**10.0.28000.2957**, baixado para `build/` pelo `scripts/build_msix.py`, com o SHA-256 fixo no
script: `b7163fc6f636172726d0985963e4f7f11c41afe1c7fdfe78f8051877360ed696`. Não vai no pacote.

**Motivo:** não exige instalar o SDK do Windows e mantém a regra da ADR 0017 (versão exata e hash).
Os executáveis têm assinatura válida da Microsoft.

**Ícones:** o `makepri` gera um `resources.pri` **único**, com uma configuração versionada sem a
seção `<packaging>`. Com a configuração padrão ele cria um arquivo por escala, próprio para bundles.
Conferido: 43 imagens, nas cinco escalas e nos tamanhos com e sem fundo.

## R3. Saber que é o app da Store

**Decisão:** é o app da Store quando valem **as duas** condições: o `edition.json` diz "Microsoft
Store" e o Windows informa a família do pacote (`GetCurrentPackageFamilyName`).

**Motivo:** medido com um executável mínimo instalado: o `spdf.exe` do alias, os processos de
trabalho e o `spdf-gui.exe` aberto desligado do terminal recebem a identidade. Só a identidade não
basta: um `spdf` do uv rodando com o Python da própria Store teria a identidade **do Python**. Só o
`edition.json` também não: o programa pode ser testado fora do pacote.

## R4. Lugar dos dados

**Decisão:** no app da Store, tudo fica em
`%LOCALAPPDATA%\Packages\<família>\LocalState\spdf\` (configuração, texto guardado e `janela\`). As
outras formas não mudam. As variáveis `SPDF_*_DIR` dos testes continuam valendo acima de tudo. Um
módulo novo, `spdf.shared.places`, responde às três perguntas (configuração, cache e janela).

**Motivo:** medido no pacote de teste: se `%LOCALAPPDATA%\spdf` **já existe**, o app grava tudo na
pasta real, que sobrevive à desinstalação; se não existe, na privada. O comportamento padrão
dependeria do passado do computador. O `LocalState` é gravado sem desvio e apagado na desinstalação.

**Alternativas:** as mesmas pastas com `unvirtualizedResources` (ADR 0016): a Microsoft diz que a
capacidade é para certos jogos e "não é destinada a outros cenários", e uma recusa reprova o envio;
deixar o padrão do MSIX: o problema acima.

## R5. Proteção dos dados guardados

**Decisão:** DPAPI do Windows (`CryptProtectData`, escopo do usuário, sem interface), por `ctypes`,
num módulo `spdf.shared.protection`. Ela protege o histórico inteiro e, no banco do texto, um segredo
aleatório. Os textos são criptografados com AES-256-GCM do próprio Windows (CNG), com uma chave tirada
desse segredo (`spdf.shared.cipher`). Nenhuma dependência nova. Se proteger falhar, o dado **não é
gravado**; se abrir falhar, é tratado como inexistente.

**Motivo:** criptografia do sistema, com a chave ligada à conta, sem senha e sem internet. Um dado
adulterado é recusado.

| 10 mil páginas de 3 KB, um processo | Gravar | Ler | Arquivo |
|---|---|---|---|
| Versão 0.11.0 | 0,5 s | 0,08 s | 41,6 MB |
| DPAPI em cada página (protótipo, 2026-12-18) | 2,1 a 2,4 s | 1,2 s | 41,6 MB |
| DPAPI em cada página (programa, 2026-12-20) | 5,6 s | 3,65 s | — |
| **AES com chave protegida pela DPAPI** | 0,6 a 0,8 s | 0,16 a 0,20 s | 41,6 MB |

**Mudança na implementação (2026-12-20):** o plano protegia cada página com a DPAPI. No programa pronto,
cada chamada levou o dobro do protótipo e passou do limite do SC-005 (2 s). Com uma chave só, reler
custa cerca de **0,1 s a mais**. Cada texto fica ligado ao seu PDF, página e motor: trocado de lugar,
não abre.

**Alternativas:** SQLCipher (dependência nativa nova, e a chave ainda precisaria da DPAPI);
`cryptography` (AES pronto, mas mais uma dependência grande); senha da pessoa (atrito, e esquecer
perde tudo); EFS ou BitLocker (não dependem do programa nem existem em todas as edições).

## R6. Cache novo: `ocr-texto.sqlite3`

**Decisão:** arquivo com **nome novo**, em que:
- a chave é `HMAC-SHA256(segredo, caminho normalizado)`, no lugar do caminho;
- o tamanho e a data do PDF viram um `HMAC` só, porque juntos identificariam um arquivo conhecido;
- o texto é criptografado (R5);
- o segredo, aleatório, fica numa tabela do próprio banco, protegido pela DPAPI. Se não abrir, o
  banco é recriado.

**Motivo do HMAC:** a DPAPI dá um resultado diferente a cada vez, então não serve para procurar. Um
hash sem segredo deixaria testar nomes (FR-010).

**Motivo do nome novo:** uma versão antiga do programa na mesma máquina apagaria e recriaria um banco
de formato diferente, em texto legível, a cada uso. Com outro nome, as duas não se atropelam.

## R7. Dados antigos legíveis

**Decisão:** ao iniciar qualquer comando ou a janela, se existir o `ocr-cache.sqlite3`:
1. contar as páginas;
2. apagar o arquivo, o `-wal` e o `-shm`;
3. se estiver em uso, apagar as linhas com `secure_delete`, compactar e esvaziar o WAL, e tentar
   apagar os arquivos na próxima vez;
4. avisar uma vez, se havia páginas.

O histórico (`historico.json`) é **convertido** para o formato protegido (`historico.dat`) e o antigo
é apagado: nada se perde.

**Motivo:** apagar o texto antigo foi a escolha do usuário, e a pessoa ainda não respondeu se quer
guardar. O histórico já tinha a opção de desligar, então pode ser mantido.

**Limite:** só vale nas pastas da própria forma de instalação. O app da Store não toca nas outras.

## R8. Guardar ou não guardar

**Decisão:** chave nova `ocr.keep_text`, com os valores `ask` (padrão), `yes` e `no`. A pergunta é
feita **antes** de começar, por quem apresenta:
- a janela mostra o aviso antes de iniciar a busca ou o preparo de uma pasta;
- o terminal pergunta se a entrada e a saída de erro são um terminal; senão, não guarda e avisa.

Os pipelines recebem só o resultado (`keep_text`, sim ou não). Com "não", o banco não é criado; o
texto que já existir continua sendo aproveitado até a pessoa apagar.

**Motivo:** a resposta tem três saídas (guardar, não guardar, desistir), e as perguntas da 012 são de
sim ou não, no meio da execução. Perguntar antes não muda os eventos nem os pipelines.

**Preço aceito:** a pergunta aparece na primeira busca com a leitura de páginas escaneadas ligada,
mesmo que a pasta não tenha nenhuma.

## R9. WebView2 quieto

**Decisão:** no `spdf.gui.app`, o único módulo que importa o `webview`, uma classe derivada do
controle do WebView2 cria o ambiente com `IsCustomCrashReportingEnabled` e, antes da primeira página,
desliga `IsReputationCheckingRequired`, `IsGeneralAutofillEnabled` e `IsPasswordAutosaveEnabled`.

**Motivo:** o pywebview 6.2.1 não oferece essas opções. Testado: com a classe, os processos do
WebView2 sobem com `--edge-webview-disable-crash-reporting=1`; sem ela, não. Só os argumentos
`--disable-breakpad` e `--disable-crash-reporter` não mostraram esse efeito. A abertura não ficou
mais lenta (0,69 s contra 0,95 s e 0,61 s dos outros modos, uma medida de cada).

**O preenchimento automático** entra porque o WebView2 pode guardar o que é digitado em formulários
no perfil dele, fora da nossa proteção. Ainda não foi medido se isso acontece na janela; o teste do
SC-002 procura os termos nessa pasta.

**Risco:** depende de detalhes internos do pywebview. Um teste confere as quatro opções na janela
real, e a versão fica presa pelo `uv.lock`. Se a classe falhar, a janela abre como hoje e o teste
reprova a versão.

**Não dá para desligar:** os dados técnicos obrigatórios do WebView2 (declarados na política).

## R10. Textos que dependem da forma de instalação

**Decisão:** a dica sobre outros motores deixa de falar em "executável" e passa a falar em "esta
instalação". No app da Store, o `SetCurrentProcessExplicitAppUserModelID` não é chamado: o pacote já
tem identidade, e outra separaria a janela do ícone do menu Iniciar.

## R11. Política e site

**Decisão:** GitHub Pages a partir da pasta `docs/`, publicando **só** a política, em
`https://luanvelloza.github.io/SearchPDF/privacidade`. Os endereços públicos ficam num módulo só
(`spdf.shared.links`). A tela pede ao Python para abrir um link pelo nome; nenhum endereço entra em
`web/`, e o teste de "nenhum endereço externo" continua valendo.

**Alternativas:** site próprio na dynamai (mais uma coisa para manter); política só no README (sem
endereço estável próprio).

## R12. Versão

**Decisão:** 1.0.0 no programa, na tag e na Store (`1.0.0.0` no pacote). Durante o desenvolvimento,
o `build_msix.py` aceita qualquer versão para teste local, mas recusa gerar o pacote de envio fora de
uma tag ou com versão 0.x.

**Consequência:** a partir daqui, mudança incompatível em comandos, opções, códigos de saída, pasta
de resultado ou relatório exige a 2.0.0 (constituição).

## R13. A janela que não fechou no teste

**Situação:** aconteceu uma vez no app instalado, 5 s depois do `spdf gui`. Com o executável real, oito
aberturas com pedido imediato ou após 0,3 s fecharam todas; a primeira, com perfil novo, levou mais de
3 s. No ambiente de desenvolvimento o mesmo teste falhou sempre, mas porque o `spdf-gui.exe` de lá é
um lançador, e o pedido ia para a janela errada.

**Decisão:** causa **desconhecida**. Um script abre e fecha o app instalado 50 vezes, metade pelo
menu Iniciar e metade pelo `spdf gui`, e guarda título, classe da janela e processos quando falhar
(SC-009). Se falhar, a causa é corrigida antes do envio.

## R14. Versão mínima do Windows

**Decisão:** `MinVersion` 10.0.19041 (Windows 10 2004), **se** o pacote passar no roteiro num Windows
10. Sem esse teste até o envio, 10.0.22000 (Windows 11), e a página da Store diz isso.

**Revisão (2026-12-24, decisão do autor):** fica 10.0.19041. O executável, que é o mesmo programa do
pacote, funcionou num Windows 10 sem rede; o pacote da Store não foi testado nele. O risco aceito é
o da parte que só o pacote tem: ícone, alias, pasta própria e identidade. Um defeito dela no Windows
10 é corrigido numa versão seguinte.

## R15. Varredura antes de abrir o repositório

**Decisão:** uma passada do `gitleaks` (MIT, só na máquina do autor) em todo o histórico, mais uma
busca por CPF, e-mail e caminhos de pessoas reais, com cada achado conferido à mão. Uma amostra já
feita não achou PDFs, planilhas nem bancos de dados no histórico. O Gmail do autor é aceito.

## R16. Governança

- **Constituição 2.5.0 (MINOR):** o Princípio II ganha a proteção dos dados guardados, a escolha de
  guardar e a pasta própria do app da Store. Nenhum princípio muda de sentido.
- **ADR 0020:** pacote e lugar dos dados na Store; substitui a parte da Store na ADR 0016.
- **ADR 0021:** proteção dos dados guardados e escolha de guardar; revê o "sem cifragem" da ADR 0011.
- **Nota na ADR 0019:** o WebView2 quieto (R9).
