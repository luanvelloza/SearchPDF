# Ícone do aplicativo

Fonte única do ícone: a janela (013), o executável e o pacote da loja (014) usam estes arquivos.
Para mudar o ícone, troque os arquivos aqui. Há uma cópia só, do `SearchPDF.ico`, em
`src/spdf/gui/web/img/`, porque a janela aberta pelo Python precisa do ícone dentro do pacote; um
teste confere se as duas são iguais. Não crie outras cópias.

| Arquivo | Uso |
|---|---|
| `SearchPDF.svg` | Desenho original (256×256), com degradês e sombras |
| `SearchPDF-small.svg` | Versão simplificada para tamanhos muito pequenos (16 a 32 px): sem sombras, sem linhas de texto, traços mais grossos |
| `SearchPDF-1024.png` | Imagem grande, para documentação e geração de outros tamanhos |
| `SearchPDF.ico` | Ícone do Windows (16, 20, 24, 32, 40, 48, 64, 96 e 256 px): executável e janela |
| `StoreListing-300x300.png` | Página do aplicativo na Microsoft Store (014) |
| `msix/` | Imagens do pacote MSIX (blocos, logo da loja, ícone da barra de tarefas em cada escala), com os nomes que o manifesto espera (014) |

## Cores

Todos os degradês são lineares.

| Parte | Cores |
|---|---|
| Fundo (diagonal, do canto superior esquerdo ao inferior direito) | `#FF5A4E` vermelho-coral (0%) → `#E5232B` vermelho principal (55%) → `#A8101E` vinho (100%) |
| Folha da frente (vertical) | `#FFFFFF` → `#F3ECEC` branco levemente rosado |
| Folhas de trás (vertical) | `#FFD9D6` → `#F5B3AF`; a do fundo com 75% de opacidade |
| Lente da lupa (diagonal) | `#FFE3E1` → `#FFFFFF` |
| Dobra da folha | `#F2B8B5` |
| Linhas de texto | `#E5232B` com 28% de opacidade |
| Destaque da palavra encontrada | `#E5232B` |
| Aro e cabo da lupa | `#3A0A0E`, quase preto avermelhado |
| Reflexo na lente | `#FFFFFF` com 90% de opacidade |
| Sombra | `#5A0008` com 35% de opacidade, 4 px para baixo, desfoque 5 |

Sugestão para a interface: `#E5232B` como cor principal e `#A8101E` como a versão mais escura
(passar o mouse, tema escuro). Contraste com texto branco: `#E5232B` 4,56:1 (passa no WCAG AA
para texto normal, por pouco), `#A8101E` 7,61:1, `#3A0A0E` 17,08:1.

A paleta da janela é derivada destas cores no sistema visual da 013
(`specs/013-gui/design/`).
