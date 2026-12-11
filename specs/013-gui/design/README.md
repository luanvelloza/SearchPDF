# Design da janela (013)

Materiais de design da [spec](../spec.md), feitos antes do plano e do código.

| Arquivo | O que é | Situação |
|---|---|---|
| [esbocos.html](esbocos.html) | Esboços em preto e branco das telas da US1 a US5 (e um primeiro esboço das Preferências), com notas ligadas aos requisitos, duas variantes da tela principal e o roteiro do teste com colegas | Aprovado no teste com colegas (2026-12-11) |
| [prototipo/](prototipo/README.md) | Protótipo clicável com o sistema visual tirado do ícone: todas as telas, tema claro e escuro, busca simulada | Para o teste visual com colegas |

Os dois abrem no navegador com duplo clique, sem internet. Nomes, arquivos e números são
fictícios.

O que mudar nos testes com os colegas volta para a spec (seção Clarifications). Depois do
teste do protótipo vem o plano (`/speckit-plan`), que parte dele.

## Sistema visual

- **Ponto de partida:** o ícone do aplicativo e as cores dele, em
  [packaging/icon/](../../../packaging/icon/README.md).
- **Direção:** um aplicativo com vida, colorido, mas sem abusar das cores. O vermelho do ícone
  (`#E5232B`, e `#A8101E` mais escuro) é a cor principal; o resto da tela fica em tons neutros
  levemente quentes, para que o vermelho marque o que importa (a ação principal, o termo
  encontrado).
- **A cuidar:** vermelho também costuma significar erro. Avisos e erros se distinguem da cor
  principal por mais do que a cor (ícone, título e borda).
- **Detalhes:** as cores dos dois temas, os contrastes e as regras de uso estão no
  [README do protótipo](prototipo/README.md#sistema-visual).
