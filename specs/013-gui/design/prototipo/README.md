# Protótipo clicável do SearchPDF (013)

O protótipo é a janela do SearchPDF com as cores do ícone. Funciona no navegador, com dados
fictícios e uma busca simulada. Ele vem depois dos [esboços aprovados](../esbocos.html) e
antes do plano. Serve para conferir o visual com os colegas e para servir de base para a
janela de verdade.

## Como abrir

Dê dois cliques em `index.html`. Ele abre no Edge ou no Chrome, não precisa de internet e
não instala nada.

O painel à esquerda não faz parte do aplicativo. Ele serve para:

- trocar o tema: como o Windows, claro ou escuro;
- trocar o tamanho da janela: o tamanho ao abrir (1024 × 640) ou um notebook com 1366 × 768
  e escala de 150%;
- ligar situações da busca: PDFs só na nuvem, pasta com páginas escaneadas, erro inesperado;
- ir direto para qualquer tela.

O endereço também leva direto a uma tela, por exemplo `index.html#resumo&tema=escuro` ou
`index.html#lista&tamanho=1366`.

## O que é de verdade e o que é simulado

| Funciona como no aplicativo | Simulado no protótipo |
|---|---|
| Campos, validação, sugestões do histórico, teclado (Enter, Esc, setas, espaço) | A busca: tempo acelerado e dados fictícios de `D:\RH\2026` |
| Andamento, Parar, perguntas, resumos, lista com marcar e desmarcar, página ao lado com zoom e "Ampliar" | As caixas do Windows ("Escolher…", "Salvar lista…", "Abrir lista…") viram uma lista simples |
| Preferências com a conferência dos valores e "voltar ao padrão" | "Abrir a pasta", "Abrir o relatório", "Abrir o PDF" só mostram uma mensagem |
| Tema claro e escuro, janela pequena | A barra de título: no aplicativo é a do Windows |
| | A página é um desenho: no aplicativo é a página do PDF, desenhada de novo a cada zoom para ficar nítida |

Na busca simulada, o termo "Mario Silva" não encontra nada (tela de nada encontrado). Qualquer
outro nome encontra páginas fictícias com esse nome.

## Arquivos

| Arquivo | O que é | Vai para a janela? |
|---|---|---|
| `css/tokens.css` | Cores (tema claro e escuro), tipos, espaços, cantos | Sim, como está |
| `css/base.css` | Texto, foco do teclado, ícones | Sim |
| `css/componentes.css` | Botões, campos, interruptor, cartões, avisos, andamento, tabela, diálogo, abas | Sim |
| `css/telas.css` | Disposição de cada tela e das janelas estreitas | Sim |
| `js/icones.js` | Ícones desenhados para o SearchPDF | Sim |
| `js/telas.js`, `js/acoes.js`, `js/app.js` | Telas, cliques e teclado | Sim, como base. A ligação com a busca de verdade é decidida no plano |
| `js/simulacao.js`, `js/dados.js` | Busca simulada e dados fictícios | Não: no aplicativo são os eventos da 012 |
| `css/prototipo.css`, `js/painel.js` | Painel e moldura da janela | Não |
| `verificar.py` | Percorre os fluxos clicando, no Edge (52 conferências) | Não: ferramenta do protótipo |

O protótipo não usa biblioteca nem nada da internet (FR-031). O ícone vem de
[packaging/icon/](../../../../packaging/icon/README.md).

## Sistema visual

**Direção:** colorido, mas sem abusar. O vermelho do ícone marca só o que importa: a ação
principal, a aba atual, o termo encontrado, o andamento e o foco do teclado. O resto da tela
fica em neutros levemente quentes, que puxam para o vinho do ícone. O degradê do ícone aparece
em dois lugares: na barra de andamento e no selo do resumo.

| Papel | Claro | Escuro | Contraste |
|---|---|---|---|
| Cor principal (botão principal) | `#E5232B` | `#E5232B` | 4,56:1 com texto branco |
| Passar o mouse / clicar | `#CC1C24` / `#A8101E` | `#CC1C24` / `#A8101E` | 5,59:1 / 7,61:1 |
| Texto em vermelho (links) | `#C21822` | `#FF8A80` | 6,09:1 / 7,59:1 |
| Fundo da janela | `#F6F1F0` | `#171112` | — |
| Superfície (cartões, campos) | `#FFFFFF` | `#221819` | — |
| Texto | `#2B1A1C` | `#F6EDED` | 16,6:1 / 15,1:1 |
| Texto secundário / dicas | `#5E4A4C` / `#75605F` | `#CDBCBD` / `#AE9D9F` | todos acima de 4,5:1 |

Todos os pares de texto passam no WCAG AA (4,5:1), nos dois temas. Os contornos de campo
passam em 3:1.

**Avisos e erros:** vermelho também quer dizer erro. Por isso, nenhum aviso depende só da cor:
todo aviso tem um ícone, um título e uma borda grossa à esquerda.

| Tipo | Cor | Ícone | Onde aparece |
|---|---|---|---|
| Atenção | âmbar | triângulo | páginas aproximadas, páginas escaneadas que ficaram de fora, linhas da lista que não serão usadas |
| Não verificado / erro | vinho claro, mais apagado que a cor principal | círculo com ✕ | PDFs não verificados, erro num campo |
| Informação | azul | círculo com i | dicas, estimativa do OCR, "parando com segurança" |
| Pronto | verde | círculo com ✓ | pasta preparada |

**Tipos e formas:** a fonte é a do Windows 11 (Segoe UI Variable). Os cantos são de 4 px nos
controles e de 8 px nos cartões, como no Windows 11. Os espaços são múltiplos de 4 px.

## Teste com os colegas (15 minutos)

Na tela principal, peça que a pessoa diga em voz alta o que faria. Não ajude.

1. "Separe as páginas da Maria José da Silva da pasta D:\RH\2026." O que acha das cores e de
   ver o andamento?
2. "Agora revise antes de extrair e tire o Mario, que tem nome parecido." Ela usa as setas e o
   espaço, ou o mouse? A página ao lado ajuda? Ela acha o zoom e o "Ampliar" sozinha?
3. "Faça a mesma busca sem as escaneadas." Ela nota o aviso âmbar do resumo?
4. Troque para o tema escuro e para o tamanho do notebook. Dá para ler tudo? Algo fica
   escondido?
5. Pergunte: o vermelho está na medida, ou ficou forte demais ou apagado demais? Algum aviso
   pareceu erro quando não era?

## Tela mais limpa (teste com os colegas, 2026-12-14)

As explicações que ajudam no primeiro uso, mas depois só ocupam espaço, foram para trás de um
**"?"**. Ele abre com um clique ou com Enter e fecha com Esc, com outro clique ou clicando fora.

- **"Incluir páginas escaneadas (OCR)":** saiu o texto embaixo. O "?" explica o que é o OCR,
  por que a primeira vez é mais lenta e como adiantar preparando a pasta.
- **"Onde salvar o resultado":** saiu o texto embaixo.
- **"Mais opções":** saiu o resumo das opções e o "valem só para esta busca". Para nada ficar
  escondido, aparece só uma etiqueta discreta ("1 alterada") quando alguma opção desta busca
  está diferente das Preferências.
- **"Como comparar":** saíram as explicações de cada opção; um "?" ao lado do título explica as
  três.
- **"Busca aproximada":** o nome ficou curto, com um "?" que explica como funciona, a
  similaridade mínima e a subpasta `aproximados`.
- **Preferências:** novo cartão **Aparência**, com o tema (Como o Windows, Claro, Escuro), que
  muda na hora; e a tela não fala mais do terminal.

## Zoom e página ampliada (2026-12-14)

A página ao lado da lista agora tem zoom, e dá para vê-la grande sem sair da lista.

- **Na lista:** a página começa **ajustada à largura** e centrada no termo destacado. Uma barra
  em cima tem **−**, o valor (ex.: 35%), **+** e **Ajustar à largura** (↔). Também funcionam as
  teclas **+**, **−** e **0** (ajustar) e **Ctrl + roda do mouse**. Quando a página não cabe,
  o cursor vira uma mão e a página pode ser **arrastada**.
- **"Ampliar"** (ou **Enter** na lista, ou **duplo clique** na página) abre a página grande numa
  janela centrada por cima da lista, com o mesmo zoom, **Anterior** e **Próxima** (também **←**
  e **→**), a posição ("3 de 14"), **"Extrair esta página"** e **"Abrir o PDF"**. **Esc**, o ✕ ou
  um clique fora fecham e voltam para a lista no mesmo ponto; desmarcar ali vale para a lista.
- 100% é o tamanho real da página (A4 a 96 dpi); o zoom vai de 25% a 400%. Trocar de página
  mantém o zoom escolhido e centra de novo no termo.
- Na janela estreita (1366 × 768 a 150%), Anterior e Próxima da prévia ficam só com a seta, e
  "Ajustar à largura" vira "Ajustar"; abaixo de 760 px a prévia some, e o Enter continua
  abrindo a página ampliada.

## Novidades em relação aos esboços (para confirmar)

- **"Abrir uma lista salva…"** na tela principal, ao lado dos botões. É a entrada para a lista
  do Excel (FR-018), que nos esboços não tinha lugar na tela.
- **Fechar a lista sem extrair nem salvar pede confirmação**, para não perder a revisão por
  engano.
- **Parar o "Revisar antes de extrair"** leva a um resumo de execução interrompida, com
  "Revisar o que foi encontrado".
- **Preferências completas**, com a resolução do OCR, as páginas com pouco texto e o limite do
  texto guardado, e com "padrão" ou "alterado · voltar ao padrão" em cada linha.
- **Em aberto, como nos esboços:** desligar "Lembrar os últimos termos" apaga os que já estão
  guardados?
