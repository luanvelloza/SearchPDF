# Contrato: janela (014)

Só o que muda em relação a `specs/013-gui/contracts/`. Textos na tela, códigos no Python.

## 1. O aviso

Aparece ao clicar em "Extrair páginas", "Revisar antes de extrair", "Procurar de novo incluindo as
escaneadas" ou "Preparar uma pasta", quando a leitura de páginas escaneadas está ligada e a escolha é
`ask`. A busca só começa depois da resposta.

> **Guardar o texto das páginas escaneadas?**
> O texto lido fica guardado neste computador, criptografado, para as próximas buscas serem mais
> rápidas. O SearchPDF não envia seus documentos a ninguém.
> **[Guardar]** **[Não guardar]** · Dá para mudar depois nas Preferências.

- "Guardar" e "Não guardar" têm o mesmo peso visual; nenhum é acionado só com Enter sem foco.
- Esc, o X do aviso e clicar fora desistem: volta ao formulário, sem começar e sem gravar a escolha.
- O foco entra no aviso e volta ao botão de origem; funciona só com o teclado.

## 2. Preferências

No cartão "Páginas escaneadas (OCR)":
- **"Guardar o texto lido"**: Perguntar, Sim ou Não;
- ao mudar para Não com texto guardado: "Apagar também o que já está guardado (N páginas)?", com
  **Apagar** e **Manter**.

No fim da aba, o grupo **"Sobre"**: versão, "Política de privacidade" e "Página do projeto". Os links
abrem no navegador. Se não der, aparece o endereço para copiar.

Na explicação dos registros: "Os registros não são criptografados, para você poder ler. O registro
completo tem também o que você procurou."

## 3. Preparar uma pasta com "Não"

> Preparar uma pasta serve para guardar o texto lido, e você escolheu não guardar.
> **[Passar a guardar]** **[Cancelar]**

## 4. Dados antigos

Faixa na tela Procurar, uma vez: "O texto já lido das páginas escaneadas foi apagado. Ele foi guardado
pela versão anterior e não era criptografado. As páginas escaneadas serão lidas de novo quando forem
necessárias." Botão "Entendi".

## 5. Ponte

| Método ou campo | Mudança |
|---|---|
| `options()` | ganha `keep_text` (`ask`/`yes`/`no`), `kept_pages` e `legacy_pages` (0 se não houve). Não vai no `bootstrap()`, que responde antes de carregar a busca |
| `set_keep_text(value, clear)` | grava a escolha; `clear` apaga o texto guardado |
| `start` e o preparo | com `ask`, devolvem o código `keep_text_needed` em vez de começar |
| `open_link(name)` | `privacy` ou `project`; outro nome é recusado |

O `keep_text_needed` é a garantia do lado do Python: a tela não consegue começar sem a resposta.

## 6. WebView2

Na janela aberta: `IsReputationCheckingRequired`, `IsGeneralAutofillEnabled` e
`IsPasswordAutosaveEnabled` desligados; os processos do WebView2 com
`--edge-webview-disable-crash-reporting=1`.
