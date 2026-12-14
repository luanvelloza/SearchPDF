/*
 * A ponte do lado da tela (specs/013-gui contracts/bridge.md, research R4).
 * Chama window.pywebview.api.<método>(...) depois do evento pywebviewready, e acompanha uma
 * execução pela espera longa: next_events(run_id, after) em laço, um lote desenhado por quadro.
 * O Python nunca empurra avisos; só dois ganchos são chamados por ele, ambos causados pela
 * pessoa: fechar a janela (onCloseRequested) e soltar uma pasta (onDrop).
 */
(function () {
  "use strict";

  const FIM = ["finished", "interrupted", "refused", "failed"];
  const FINAIS = ["done", "refused", "failed"];

  let api = null;
  const pronta = new Promise((resolve) => {
    function achar() {
      if (window.pywebview && window.pywebview.api) {
        api = window.pywebview.api;
        resolve(api);
        return true;
      }
      return false;
    }
    if (!achar()) window.addEventListener("pywebviewready", achar);
  });

  /* Um método da ponte. O valor pode trazer {"error": {...}}: quem chama decide o texto. */
  async function chamar(metodo) {
    const args = Array.prototype.slice.call(arguments, 1);
    const ponte = await pronta;
    try {
      return await ponte[metodo].apply(ponte, args);
    } catch (falha) {
      // A Promise do pywebview só falha se a própria ponte quebrar: vira o erro genérico.
      console.error("ponte", metodo, falha);
      return { error: { code: "unexpected", details_file: null } };
    }
  }

  /* Depois do próximo quadro desenhado. Uma janela escondida (modo de verificação) não
     desenha quadros, então ali vale o próximo giro do laço de eventos. */
  function depoisDoQuadro(f) {
    if (document.hidden) setTimeout(f, 0);
    else requestAnimationFrame(() => requestAnimationFrame(f));
  }

  function proximoQuadro() {
    return new Promise((resolve) => {
      if (document.hidden) setTimeout(resolve, 0);
      else requestAnimationFrame(() => resolve());
    });
  }

  /*
   * Acompanha a execução runId até o fim. aoLote(lote) recebe cada lote (com as mensagens já
   * enxutas pelo Python), no máximo um por quadro. Devolve o último lote.
   */
  async function acompanhar(runId, aoLote) {
    let depois = 0;
    for (;;) {
      const lote = await chamar("next_events", runId, depois);
      if (lote.error) return lote;
      if (lote.run_id !== runId) return lote; // outra execução começou: larga este laço
      depois = lote.last;
      if (lote.messages.length) {
        await proximoQuadro();
        aoLote(lote);
      }
      const terminou = FIM.includes(lote.state) &&
        lote.messages.some((m) => FINAIS.includes(m.kind));
      if (terminou) return lote;
    }
  }

  window.Ponte = { pronta, chamar, acompanhar, depoisDoQuadro };

  /* Ganchos chamados pelo Python (spdf.gui.app). A tela troca as funções quando quiser. */
  window.searchpdf = window.searchpdf || {
    onCloseRequested() {
      if (window.App && App.acoes.pedirFechar) App.acoes.pedirFechar();
    },
    onDrop(dados) {
      if (window.App && App.acoes.soltar) App.acoes.soltar(dados);
    },
  };
})();
