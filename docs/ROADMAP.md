# SearchPDF — Roadmap

Cada funcionalidade é pequena, utilizável sozinha e passa pelo ciclo completo do Spec Kit (`/speckit-specify` → `/speckit-clarify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`).

O bloco **"Entrada para o `/speckit-specify`"** de cada item é o texto a usar quando chegar a vez dela.

| # | Funcionalidade | Estado | Spec |
|---|---|---|---|
| 001 | Extrair páginas por termo (MVP) | ✅ Implementada (v0.1.0; OneDrive validado manualmente, Q8) | [specs/001-extract-pages](../specs/001-extract-pages/spec.md) |
| 002 | OCR plugável + cache | ✅ Implementada (v0.3.0) | [specs/002-ocr-cache](../specs/002-ocr-cache/spec.md) |
| 003 | Busca aproximada | ✅ Implementada (v0.5.0; aprovada em casos reais) | [specs/003-fuzzy-search](../specs/003-fuzzy-search/spec.md) |
| 004 | Arquivos só na nuvem (OneDrive) | ✅ Incorporada à 001 | [specs/001-extract-pages](../specs/001-extract-pages/spec.md) |
| 005 | Instalação e empacotamento | ✅ Implementada (v0.9.0) | [specs/005-install-packaging](../specs/005-install-packaging/spec.md) |
| 006 | Índice de busca | ❔ Só se a medição justificar | — |
| 007 | Modo pesquisa (`spdf find`) | ✅ Implementada (v0.6.0) | [specs/007-find](../specs/007-find/spec.md) |
| 008 | Apelidos de subcomandos (`spdf e`; `f` e `i` reservados) | ✅ Implementada (v0.2.0) | [specs/008-command-aliases](../specs/008-command-aliases/spec.md) |
| 009 | Configuração permanente (`spdf config`) | ✅ Implementada (v0.4.0) | [specs/009-config](../specs/009-config/spec.md) |
| 010 | Extrair a partir da lista do `find` (`spdf extract --from-csv`) | ✅ Implementada (v0.7.0) | [specs/010-extract-from-csv](../specs/010-extract-from-csv/spec.md) |
| 011 | Comando `spdf ocr` (motores, cache e preenchimento do cache) | ✅ Implementada (v0.8.0) | [specs/011-ocr-command](../specs/011-ocr-command/spec.md) |
| 012 | Eventos e cancelamento nos pipelines | ✅ Implementada (v0.10.0) | [specs/012-pipeline-events](../specs/012-pipeline-events/spec.md) |
| 013 | Interface de janela (`spdf gui`) | ✅ Implementada (v0.11.0; falta o teste com colegas) | [specs/013-gui](../specs/013-gui/spec.md) |
| 014 | Projeto público: Microsoft Store, dados protegidos e repositório aberto | ⏳ Pronta para publicar (1.0.0) | [specs/014-microsoft-store](../specs/014-microsoft-store/spec.md) |
| 015 | Versão em inglês | ⏳ Planejada | — |

**Próxima:** 015 (versão em inglês), depois da publicação da 014.

Melhorias sem número ainda:
- vários `--target` na mesma execução;
- incluir a página seguinte quando um funcionário ocupa duas páginas;
- `--merge`: um único PDF com todas as páginas encontradas e marcadores indicando a origem de cada uma;
- guia de exemplos (`docs/EXEMPLOS.md`): comandos básicos do dia a dia num só lugar (`extract`, `config`, `spdf ocr`, `spdf ocr clear`, `spdf ocr fill`), organizados por situação ("deixar o OCR sempre ligado", "fixar a orientação", "trocar o motor"...). O `--help` lista os comandos, mas não mostra as chaves do `spdf config` nem os valores aceitos.

---

## 001 — Extrair páginas por termo (MVP)

**Escopo:** subcomando `spdf extract` sem OCR. Busca recursiva, um PDF novo por PDF de origem, pasta de entrada somente leitura, `--dry-run`, `relatorio.csv`, filtros de caminho, `--exact`/`--regex`, `--per-page`. Resultado numa pasta única, com arquivos `<nome original>-<termo>.pdf` e ` (2)` para nomes repetidos. Arquivos só na nuvem do OneDrive são baixados por padrão, com aviso de volume (`--skip-cloud` pula). Páginas sem texto são contadas.

**Opções:** `--target`, `--input`, `--output`, `--no-recursive`, `--include`, `--exclude`, `--skip-cloud`, `--exact`, `--regex`, `--per-page`, `--no-report`, `--dry-run`, `--workers`, `--quiet`, `--verbose`, `--log`, `--version`, `--help`.

**Spec:** [specs/001-extract-pages/spec.md](../specs/001-extract-pages/spec.md)

---

## 002 — OCR plugável + cache

**Entregue na 0.3.0** ([spec](../specs/002-ocr-cache/spec.md), [ADR 0011](adr/0011-ocr-plugins-windows-padrao.md)):
- `--ocr` lê páginas sem texto ou com menos de 50 caracteres; `--ocr-force` inclui as que são ≥ 80% imagem.
- Motores como plugins: `windows` (padrão, ~2 MB) e `rapidocr` (alternativa, ~287 MB). Tesseract descartado.
- Cache SQLite no perfil, por motor, com teto de 1 GB; `--no-cache`, `spdf check-ocr` e `spdf clear-cache` (desde 0.8.0: `spdf ocr` e `spdf ocr clear`).
- Coluna `via_ocr` no relatório.

- Orientação automática do conteúdo (`--ocr-rotate`), acrescentada após a 1ª rodada do teste de aprovação.

**Teste de aprovação com páginas reais:** ✅ `windows` 9 de 9 (100%), 0,28 s/página ([validação](../specs/002-ocr-cache/checklists/validation.md)). O `--ocr-lang` ficou fora (o idioma é sempre português).

**Entrada original para o `/speckit-specify`** (histórico):
> Adicionar OCR opcional ao `spdf extract`. Desligado por padrão; com `--ocr`, aplicar OCR apenas às páginas sem texto, com menos de N caracteres (`--ocr-min-chars`, padrão 50) ou que sejam majoritariamente imagem. Quando a página tiver camada de texto e OCR, a página entra se qualquer um dos dois contiver o termo. Motor de OCR selecionável (`--ocr-engine`: windows, rapidocr, tesseract), idioma e DPI configuráveis. O texto obtido por OCR é guardado em cache local no perfil do usuário, nunca na entrada, invalidado quando caminho, tamanho ou data de modificação mudam; `--no-cache` ignora o cache. Novos subcomandos `spdf check-ocr` (lista motores e se funcionam) e `spdf clear-cache`. Se o motor não estiver instalado, mensagem clara só quando `--ocr` for usado. O relatório passa a indicar se a página foi encontrada via OCR.

---

## 003 — Busca aproximada

**Entregue na 0.5.0** ([spec](../specs/003-fuzzy-search/spec.md), [ADR 0013](adr/0013-algoritmo-da-busca-aproximada.md)):
- `--fuzzy`, `--no-fuzzy`, `--fuzzy-threshold` e as chaves `fuzzy.enabled` e `fuzzy.threshold`.
- Exato antes de aproximado; cada palavra com no máximo 1 ou 2 letras diferentes; números sempre exatos; espaços e conectivos tolerados (100%, mas aproximados).
- Subpasta `aproximados\`, colunas `tipo` e `similaridade` no fim do relatório e linha de revisão no resumo.
- Aprovada pelo usuário em casos reais do escritório (avaliação manual, 2026-12-05); `scripts/fuzzy_approval.py` segue disponível para medir os limiares.

**Escopo original:** `--fuzzy` tolera erros de digitação e de OCR em palavras com letras; números sempre exatos; tolera espaços quebrados pelo OCR. Resultados aproximados vão para `aproximados\` e aparecem no relatório com o trecho e a porcentagem.

**Opções:** `--fuzzy`, `--fuzzy-threshold` (padrão 85). Colunas `tipo` e `similaridade` no relatório.

**Entrada para o `/speckit-specify`:**
> Adicionar busca aproximada ao `spdf extract` com `--fuzzy` (desligado por padrão) e `--fuzzy-threshold N` (0–100, padrão 85). A tolerância vale apenas para palavras com letras; sequências numéricas (CPF, matrícula) exigem correspondência exata. Diferenças de espaçamento causadas por OCR ("Ma ria", "MariaJose") devem ser toleradas. Páginas encontradas só de forma aproximada vão para a subpasta `aproximados\` do resultado, com a mesma regra de nomes da pasta principal (`<nome original>-<termo>.pdf`); um mesmo PDF pode gerar um arquivo de exatas e outro de aproximadas. O relatório indica tipo (exato/aproximado), trecho encontrado e porcentagem de similaridade. O resumo destaca a quantidade de aproximados e recomenda revisão.

---

## 004 — Arquivos só na nuvem (OneDrive) ✅ incorporada à 001

Em 2026-11-24 ficou decidido que o padrão é **baixar** os arquivos só na nuvem (ver [ADR 0008](adr/0008-onedrive-baixar-por-padrao.md) e a constituição 2.0.0). Como o comportamento padrão precisa existir desde o MVP, todo o escopo desta etapa (download, aviso de volume, `--skip-cloud`, falhas de download) passou para a spec da 001. O número 004 fica reservado para não renumerar as demais etapas.

---

## 005 — Instalação e empacotamento

**Entregue na 0.9.0** ([spec](../specs/005-install-packaging/spec.md), [guia](INSTALACAO.md), ADRs [0015](adr/0015-empacotamento-e-distribuicao.md), [0016](adr/0016-lugar-dos-dados-e-msix.md) e [0017](adr/0017-dependencias-travadas.md)):
- Instalação pelo Python com um comando (`uv tool install` a partir de uma tag; o uv instala o Python 3.14 se faltar).
- Executável em pasta (cx_Freeze), só com o motor do Windows: `.zip` com `instalar.cmd` e `remover.cmd`, sem administrador, e o `.sha256` para conferir.
- `uv.lock` com hashes, faixas testadas no `pyproject.toml`, atualização com quarentena de 7 dias, verificação de vulnerabilidades e lista de licenças.
- Configuração e cache nas mesmas pastas em todas as formas; o plano para a Store (014) está na ADR 0016.
- Validada num computador de terceiro, sem Python ([validação](../specs/005-install-packaging/checklists/validation.md)).

O texto abaixo é o planejamento original.

**Origem:** planejada desde o início; foco revisto em 2026-12-07, com o plano de publicar uma versão com interface na Microsoft Store (013, 014).

**Escopo:**
- `spdf` como comando em qualquer terminal (PATH), instalado e atualizado com um comando (`pipx`/`uv tool`); guia de instalação, atualização e remoção; caso da pasta de scripts fora do PATH.
- Executável empacotado (Python embutido) para máquinas sem Python, com os motores de OCR dentro.
- Lista de licenças das dependências (publicação open source). `LICENSE` (MIT) e `README.md` ✅ já existem.
- Versões das dependências travadas e testadas (arquivo de lock com hashes), atualizadas só de propósito.

**Pontos já levantados:**
- **Pastas de dados e MSIX:** apps da Store têm as gravações em `%APPDATA%` e `%LOCALAPPDATA%` redirecionadas para uma pasta privada do pacote. Um `spdf` instalado por `pip` não veria a configuração nem o cache do app da Store. Decidir aqui como a CLI e a futura janela compartilham os dados (provável: a CLI vai no mesmo pacote, por um alias de execução). Mudar a pasta depois exige migração.
- **Executável em pasta, não arquivo único:** o arquivo único se descompacta no Temp a cada execução (partida lenta, mais desconfiança de antivírus, sobras ao interromper); a pasta também é o formato do MSIX.
- **Motores no executável:** a descoberta por entry points (`spdf.ocr_engines`) lê os metadados do pacote, que os empacotadores não copiam por padrão; os imports dos motores são feitos só na hora do uso e precisam ser declarados. Plugins de terceiros só na instalação por Python.
- **Workers:** o `ProcessPoolExecutor` relança o próprio executável; exige `multiprocessing.freeze_support()` na entrada e teste com `-w` no executável real.
- **Tamanho:** o RapidOCR soma ~287 MB; decidir se o executável leva os dois motores, só o do Windows, ou se há duas versões.
- **Sem assinatura:** o SmartScreen avisa na primeira execução; documentar. A Store resolve na 014 (assinatura e atualização).
- **Dependências (decidido em 2026-12-08):** hoje o `pyproject.toml` só tem mínimos (`>=`) e não há lock, então cada instalação pega a versão mais nova de tudo, inclusive das dependências indiretas.
  - **Lock com hashes** (versões exatas de todas as bibliotecas, diretas e indiretas) para o desenvolvimento, os testes e a geração do executável; o executável leva exatamente o que foi testado.
  - **Tetos no `pyproject.toml`** para quem instala pelo Python (que não lê o lock); o `typer` (0.x, com partes internas usadas pelo spdf), o `pypdfium2` e os motores de OCR são os mais sensíveis.
  - **Atualização deliberada:** um commit próprio que muda o lock, validado pelos testes; de preferência só versões publicadas há alguns dias.
  - **Auditoria** de vulnerabilidades conhecidas (ex.: `pip-audit`) e conferência de nome, autor e origem antes de aceitar qualquer dependência nova (inclusive sugerida por IA).
- **Espaço para a janela:** prever desde já um segundo ponto de entrada "sem console" (script de janela), para o atalho do menu Iniciar da 013.
- **Validação só com a CLI,** num Windows sem Python (máquina virtual ou Windows Sandbox); se der, um primeiro MSIX de teste instalado localmente, sem publicar.

**Entrada para o `/speckit-specify`:**
> Permitir que o `spdf` seja instalado e atualizado com um único comando em uma máquina Windows, ficando disponível como `spdf` em qualquer terminal, e gerar um executável empacotado que funcione sem Python instalado, com os motores de OCR incluídos. Incluir guia de instalação, atualização e remoção e o tratamento da pasta de scripts fora do PATH. Definir onde ficam a configuração e o cache de forma compatível com um futuro pacote MSIX da Microsoft Store, em que a linha de comando e uma interface de janela compartilhem os mesmos dados. Travar as versões de todas as dependências, diretas e indiretas, em versões exatas e conferidas, usadas no desenvolvimento, nos testes e no executável, com limites seguros para quem instala pelo Python; atualizar as dependências deve ser uma ação deliberada, validada pelos testes e com verificação de vulnerabilidades conhecidas. Gerar a lista de licenças das dependências.

---

## 006 — Índice de busca *(condicional)*

**Gatilho:** só entra se a medição da 001/002 mostrar que buscas repetidas são lentas demais para o uso real. Ver [ADR 0005](adr/0005-sem-indice-no-mvp.md).

**Escopo:** subcomando `spdf index` que guarda o texto de todas as páginas num índice local (evolução do cache de OCR da 002), com atualização incremental. O `extract` e o `find` consultam o índice para filtrar candidatos e confirmam com a mesma regra de comparação, para que o resultado seja idêntico com ou sem índice. Antes de cada busca, uma verificação rápida indexa arquivos novos. O índice contém dados pessoais: fica no perfil do usuário e pode ser apagado por comando.

---

## 007 — Modo pesquisa (`spdf find`)

**Entregue na 0.6.0** ([spec](../specs/007-find/spec.md)):
- `spdf find` / `spdf f`: tabela com uma linha por página (arquivo e página), sem gerar PDFs; mesmas opções e configuração do `extract`.
- Contagem ao vivo durante a busca; Ctrl+C mantém o que foi encontrado.
- `--csv ARQUIVO`: lista estável, lida pelo `extract --from-csv` (010), nunca sobrescreve (`lista (2).csv`).
- `--files-only`: uma linha por PDF, parando na 1ª página encontrada.
- Diferenças em relação ao texto original: **sem contagem de ocorrências** (decidido retirar).

**Escopo original:** novo subcomando que percorre os PDFs e **lista** os arquivos e páginas que contêm o termo, sem gerar PDFs. Reaproveita `discovery`, `extraction` e `matching` sem alterações; só muda o consumidor final (ver [ARQUITETURA §6](ARQUITETURA.md#6-um-pipeline-por-subcomando)).

**Entrada para o `/speckit-specify`:**
> Adicionar o subcomando `spdf find`, que aceita as mesmas opções de origem, busca, OCR e busca aproximada do `extract`, mas não gera PDFs nem exige pasta de saída. Exibe no console uma tabela com os PDFs que contêm o termo, as páginas e a quantidade de ocorrências, e opcionalmente grava o resultado em CSV. Uma opção permite listar apenas os arquivos (parando no primeiro resultado de cada PDF, para ser mais rápido). Mesmos códigos de saída do `extract`.

---

## 009 — Configuração permanente (`spdf config`)

**Entregue na 0.4.0** ([spec](../specs/009-config/spec.md), [ADR 0012](adr/0012-configuracao-permanente.md)):
- `spdf config` para listar, `get`, `set`, `reset` e `reset --all`; arquivo `%APPDATA%\spdf\config.toml`.
- Chaves `ocr.enabled` (OCR sempre ligado, desligado por padrão), `ocr.engine`, `ocr.dpi`, `ocr.rotate`, `ocr.min_chars` e `ocr.cache_max`; `--no-ocr` desliga o OCR numa busca.
- As regras ficam em `search/config_admin.py`, para que uma futura interface de janela use as mesmas funções.

**Origem:** adiada na 002 ([spec](../specs/002-ocr-cache/spec.md)): a escolha do motor de OCR é só por execução e o teto do cache é fixo em 1 GB.

**Escopo:** arquivo de configuração no perfil do usuário (`%APPDATA%\spdf\config.toml`) e subcomando `spdf config` para ver, alterar e voltar ao padrão. Começa com as opções que já existem (motor de OCR padrão, teto do cache); cada etapa seguinte, como a 003 (`--fuzzy-threshold`), acrescenta as suas chaves. A opção na linha de comando sempre vence a configuração.

**Entrada para o `/speckit-specify`:**
> Adicionar configuração permanente ao `spdf`. As preferências ficam num arquivo TOML no perfil do usuário (`%APPDATA%\spdf\config.toml`), nunca na entrada. Novo subcomando `spdf config` para listar a configuração em vigor (indicando o que é padrão e o que foi alterado), ler e alterar uma chave e voltar uma chave ou tudo ao padrão. Chaves iniciais: motor de OCR padrão (`windows`/`rapidocr`) e teto do cache de OCR (padrão 1 GB). A ordem de prioridade é: opção na linha de comando, depois a configuração, depois o padrão do programa. Valores inválidos são recusados com mensagem clara ao alterar; um arquivo corrompido ou com chave desconhecida gera aviso e o programa segue com os padrões, sem travar. Novas etapas devem poder registrar suas próprias chaves sem mudar o mecanismo.

---

## 010 — Extrair a partir da lista do `find` (`spdf extract --from-csv`)

**Entregue na 0.7.0** ([spec](../specs/010-extract-from-csv/spec.md)):
- `spdf extract --from-csv LISTA`: extrai só as páginas listadas, sem varrer pastas; termo, PDFs e modo vêm da lista. Mesmas regras de nomes, `aproximados\`, relatório e códigos do `extract`.
- Reconferência de cada página no modo da lista, com OCR forçado nas linhas com motor em `via_ocr` (com o mesmo motor que leu a página no `find`) e busca aproximada nas `aproximado`; página que não confere mais é pulada e avisada (código 3).
- Lista editada à mão: Excel em português (Windows-1252, `;` ou `,`), colunas pelo nome, linhas inválidas puladas com o número da linha, repetidas uma vez, linha acrescentada só com `termo`, `arquivo` e `pagina`. Mais de um termo ou modo: recusado.
- O `find --csv` ganhou a coluna `modo` (no fim, contrato mantido).
- A trava da entrada protege a pasta de cada PDF listado; a lista é só lida.

**Origem:** decidida em 2026-12-04, na conversa da 007. O `find` gera um CSV com uma linha por página encontrada. A ideia é poder **revisar a lista** (por exemplo, apagar no Excel as linhas de aproximados que não são a pessoa certa) e depois **extrair só essas páginas**, sem vasculhar as pastas de novo. Ficou para uma etapa própria para a 007 sair menor, mas a 007 já define o formato do CSV pensando nesta.

**Escopo:** `spdf extract --from-csv <lista.csv> -o <saída>` lê o CSV do `find` (ou um editado à mão) e gera os PDFs só com as páginas listadas, com as mesmas regras de nomes, pasta `aproximados\` e relatório do `extract`.

**Pontos já levantados:**
- **PDF alterado depois do `find`:** reconferir o termo nas páginas listadas (é rápido) e avisar se não estiver mais lá, em vez de extrair às cegas (Princípio III).
- **Linhas inválidas** (arquivo inexistente, página fora do PDF, coluna faltando): pular com aviso e contar no resumo, como os arquivos não verificados.
- **Entrada somente leitura:** os caminhos do CSV são os PDFs de origem; a saída continua não podendo ficar dentro da pasta deles.

**Entrada para o `/speckit-specify`:**
> Adicionar `spdf extract --from-csv ARQUIVO`, que lê a lista gerada pelo `spdf find --csv` (colunas `termo`, `arquivo`, `pagina` e as opcionais `tipo`, `similaridade`, `via_ocr`), possivelmente editada à mão, e gera os PDFs só com as páginas listadas, sem varrer pastas. Antes de extrair, reconfere o termo em cada página listada e avisa as que não conferem mais; linhas inválidas são puladas e contadas no resumo. Mantém as regras do `extract`: nomes, subpasta `aproximados\`, relatório, nunca sobrescrever, saída fora das pastas de origem e os mesmos códigos de saída.

---

## 011 — Comando `spdf ocr` (motores, cache e preenchimento do cache)

**Entregue na 0.8.0** ([spec](../specs/011-ocr-command/spec.md), [ADR 0014](adr/0014-comando-ocr.md)):
- `spdf ocr` (era `check-ocr`): motores, padrão e uso do texto guardado, agora também por motor (inclusive motores desinstalados).
- `spdf ocr clear` (era `clear-cache`): apaga tudo; com `--ocr-engine`, só o texto de um motor, compactando o arquivo. Funciona com o cache aberto por outra execução.
- `spdf ocr fill`: levantamento sem OCR, estimativa de volume (recusa acima de 90% do teto), amostra de tempo (o texto dela fica guardado), barra por página com o tempo restante e `--dry-run`. Ctrl+C mantém o que foi lido. Um segundo `fill` só faz o levantamento.
- Os nomes antigos saíram sem apelidos.

**Origem:** decidida em 2026-12-05, depois dos testes locais da 003 e da 007; ampliada em 2026-12-07, depois dos testes da 010 com dois motores. Três ideias numa etapa só:
- **Preencher o cache com antecedência:** passar o OCR nas páginas escaneadas quando houver tempo, para que as buscas seguintes só usem o texto guardado (o OCR é a parte demorada).
- **Agrupar os utilitários do OCR:** `check-ocr` e `clear-cache` viram subcomandos de `spdf ocr`, no mesmo padrão do `spdf config`. O `--help` principal fica com quatro comandos grandes (`extract`, `find`, `config`, `ocr`).
- **Cache por motor visível e administrável:** o cache já guarda um texto por motor (arquivo + página + motor), mas hoje não dá para ver quanto é de cada um nem apagar só um deles.

**Escopo:**

```powershell
spdf ocr                 # motores e uso do cache, com as páginas de cada motor (hoje: spdf check-ocr)
spdf ocr clear           # apaga o texto guardado (hoje: spdf clear-cache)
spdf ocr clear --ocr-engine rapidocr   # apaga só o texto desse motor
spdf ocr fill -i D:\RH   # passa o OCR nas páginas escaneadas e só grava no cache
```

**Decisões já tomadas:**
- **Nome `ocr`, não `cache`:** o cache guarda só texto de OCR.
- **Sem apelidos para `check-ocr` e `clear-cache`:** o programa ainda não foi publicado, então os nomes antigos simplesmente saem (README, `CLI.md` e mensagens do programa passam a citar os novos).
- **Subcomandos em inglês**, como os demais (`clear`, `fill`).
- **`ocr clear`** sem opção mantém exatamente o comportamento do `clear-cache` (apaga tudo, o certo para privacidade).
- **Opção `--ocr-engine`** no `ocr clear`, com o mesmo nome do `extract`, do `find` e do `fill`.

**Pontos já levantados para o `fill`:**
- **Mesmas opções de origem e de OCR** do `extract` e do `find` (`-i`, `--include`, `--exclude`, `-n`, `--skip-cloud`, motor, DPI, rotação, `--ocr-force`, `--ocr-min-chars`), lidas da mesma configuração. Sem termo e sem gravar nada além do cache.
- **Teto do cache:** estimar antes de começar se `ocr.cache_max` comporta o volume e avisar; senão, as últimas pastas apagam as primeiras.
- **Validade:** o resumo deve lembrar que o texto guardado vale enquanto o arquivo, o caminho, o motor, o DPI e a rotação não mudarem.
- **Ctrl+C:** o que já passou pelo OCR fica guardado; rodar de novo continua de onde parou, porque as páginas já guardadas são puladas.
- **Hoje já dá** com um termo que não existe: `spdf find -t "zzqqxx" -i D:\RH --ocr`.

**Pontos já levantados para o uso por motor e o `clear --ocr-engine`:**
- **`spdf ocr`** mostra, abaixo do total, as páginas guardadas (e o espaço, se for barato de medir) de cada motor.
- **Espaço de verdade:** apagar linhas do SQLite não diminui o arquivo; compactar depois de apagar um motor, para o "liberados" ser real.
- **Motivo principal:** atualizar um motor (uma versão nova do RapidOCR, outro pacote de idioma do Windows). A chave do cache não tem a versão do motor, então o texto antigo continua valendo; apagar só aquele motor refaz o OCR dele sem perder o dos outros.
- **Motor desconhecido** no `--ocr-engine`: código 2, como no `extract`. Motor sem nada guardado: "Nenhum texto guardado do motor X".

**Entrada para o `/speckit-specify`:**
> Criar o comando `spdf ocr`, que agrupa os utilitários do OCR no padrão do `spdf config`: `spdf ocr` sozinho mostra os motores e o uso do cache, com as páginas guardadas de cada motor (substitui `check-ocr`), `spdf ocr clear` apaga o texto guardado (substitui `clear-cache`, com o mesmo comportamento) e, com `--ocr-engine MOTOR`, apaga só o texto desse motor, compactando o arquivo para liberar o espaço de fato, e o novo `spdf ocr fill` passa o OCR nas páginas escaneadas das pastas indicadas só para preencher o cache, sem termo e sem gravar nada além dele, com as mesmas opções de origem e de OCR e a mesma configuração do `extract` e do `find`. Os nomes antigos saem sem apelidos (o programa ainda não foi publicado). O `fill` avisa antes de começar se o teto do cache não comporta o volume, mostra quantas páginas passaram pelo OCR e quantas já estavam guardadas, e com Ctrl+C mantém o que já foi feito.

---

## 012 — Eventos e cancelamento nos pipelines

**Entregue na 0.10.0** ([spec](../specs/012-pipeline-events/spec.md), [ADR 0018](adr/0018-eventos-e-cancelamento.md)):
- Os quatro pipelines avisam um ouvinte (`spdf.shared.events`) em vez de escrever no terminal; o terminal virou um desses ouvintes, e a saída da CLI ficou idêntica (teste de ouro com 31 casos da 0.9.0).
- Andamento por página com OCR; cancelar de outra thread; perguntas antes de baixar da nuvem e antes do OCR do `fill`; avisos em JSON.
- Ctrl+C com OCR para depois da página em andamento, e a execução seguinte lê só o que faltou.

O texto abaixo é o planejamento original.

**Origem:** decidida em 2026-12-07, como preparação da interface (013).

**Escopo:** os pipelines (`extract`, `find`, `extract --from-csv`, `ocr fill`) deixam de escrever direto no console e passam a avisar um "ouvinte" (contrato no `shared`): andamento, estimativa, arquivo terminado, resumo. O console atual (no `report`) vira um ouvinte. Duas entradas novas: **cancelar** (o mesmo efeito do Ctrl+C, por um botão) e **confirmar** (ex.: "continuar?" depois da estimativa do `fill`; a CLI responde sim sozinha).

**Decisões já tomadas:**
- **Nenhuma funcionalidade nova:** a saída da CLI continua idêntica, letra por letra (os testes atuais conferem as mensagens).
- **Filtros e regras do `search` não mudam;** muda só a ligação entre o pipeline e o consumidor que apresenta.
- ADR própria.

**Entrada para o `/speckit-specify`:**
> Separar a apresentação dos pipelines: o `extract`, o `find`, o `extract --from-csv` e o `ocr fill` passam a informar o andamento, as estimativas, cada arquivo processado e o resumo a um ouvinte, em vez de escrever direto no console, e aceitam um pedido de cancelamento e uma confirmação antes das etapas longas. O console atual passa a ser um desses ouvintes, e a saída da linha de comando continua exatamente a mesma. Nenhuma funcionalidade nova para o usuário.

---

## 013 — Interface de janela (`spdf gui`)

**Entregue na 0.11.0** ([spec](../specs/013-gui/spec.md), [ADR 0019](adr/0019-janela-pywebview.md)):
- A janela SearchPDF: procurar e extrair, andamento com "Parar", revisar a lista vendo cada página, listas salvas, páginas escaneadas e preferências.
- Feita com pywebview e o WebView2 do Windows, no extra opcional `gui` e no pacote do executável (`spdf-gui.exe`).
- O comando `spdf gui` e a chave `run.workers`; o resto da linha de comando ficou igual (teste de ouro).
- O atalho no menu Iniciar fica para a 014.

O texto abaixo é o planejamento original.

**Origem:** decidida em 2026-12-07: uma opção fácil para colegas que não usam o terminal, convivendo com a CLI.

**Escopo:** uma janela que faz o que a CLI faz (procurar, extrair, revisar a lista, preencher o cache, ver e limpar o OCR, preferências), aberta pelo menu Iniciar ou por `spdf gui`, usando as mesmas funções do `search` e os mesmos dados (configuração e cache).

**Decisões já tomadas:**
- **Segundo cliente, ao lado do `cli`:** pacote `spdf.gui`; `cli` e `gui` não se importam; nenhuma camada de baixo importa `gui`, garantido pelo import-linter. O comando `spdf gui` carrega a janela só quando chamado.
- **Opcional (Princípio IV):** `pip install spdf[gui]`; sem ela, `spdf gui` explica como instalar. A biblioteca gráfica só aparece dentro de `spdf.gui` (teste de arquitetura).
- **Emenda na constituição e ADR** antes do código.

**Pontos já levantados:**
- Escolha do toolkit (Qt/PySide6, Tkinter, outro): pesa no tamanho do pacote e na licença.
- Depende da 012 (eventos, cancelar, confirmar).

**Entrada para o `/speckit-specify`:**
> Criar uma interface de janela opcional para o `spdf`, aberta pelo menu Iniciar ou pelo comando `spdf gui`, que permita a quem não usa o terminal procurar e extrair páginas, revisar a lista do `find`, preencher e limpar o cache do OCR e ajustar as preferências, com o andamento visível e um botão para parar. A janela usa as mesmas regras, a mesma configuração e o mesmo cache da linha de comando, que continua funcionando igual.

---

## 014 — Projeto público: Microsoft Store, dados protegidos e repositório aberto

**Feita para a 1.0.0** ([spec](../specs/014-microsoft-store/spec.md), [ADR 0020](adr/0020-pacote-e-dados-na-store.md), [ADR 0021](adr/0021-protecao-dos-dados-guardados.md)); falta publicar (passos do autor):
- **Projeto público:** o SearchPDF para qualquer pessoa, gratuito, com o repositório aberto no GitHub (portfólio), não só para os colegas.
- **Microsoft Store:** pacote MSIX com a janela no menu Iniciar e o `spdf` como alias de execução no terminal; os dados do app da Store numa pasta própria, apagada ao desinstalar.
- **Dados protegidos:** o texto lido pelo OCR, o PDF de onde ele veio e o histórico da janela criptografados com a conta do Windows, em todas as formas de instalação; o texto legível das versões anteriores é apagado.
- **Escolha:** guardar ou não o texto lido (`ocr.keep_text`), perguntado antes da primeira leitura, no terminal e na janela.
- **Privacidade:** SmartScreen, preenchimento automático, senhas e relatórios de falha do WebView2 desligados; política de privacidade no GitHub Pages, ligada no grupo "Sobre" das Preferências; nenhum texto promete mais do que o programa garante (FR-022).
- **Instalação pelo GitHub:** executável com a impressão digital na página de versões e instalação pelo uv, para quem não usa a Store.
- **1.0.0:** a primeira versão pública, a mesma nas três formas; a partir dela, mudança incompatível na linha de comando exige a 2.0.0.

**Origem:** decidida em 2026-12-07 como instalação com um clique para os colegas; revista em 2026-12-17 para projeto público.

---

## 015 — Versão em inglês

**Origem:** decidida em 2026-12-17, na conversa da 014: a 1.0.0 sai só em português, e o inglês é a etapa seguinte.

**Pontos a decidir antes do `/speckit-specify`:**
- O que traduzir: a janela, as mensagens do terminal, a página da Store, a política e os guias.
- Como escolher o idioma: o do Windows, uma preferência, ou os dois.
- O que não muda: comandos, opções e chaves do `spdf config` já são em inglês; as colunas do `relatorio.csv` e os nomes da pasta de resultado são compatibilidade da 1.0.0 (mudar exige a 2.0.0).
- Depende da 014 publicada.

**Entrada para o `/speckit-specify`:** a escrever depois da conversa sobre o escopo.
