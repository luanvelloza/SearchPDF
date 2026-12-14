/*
 * Ícones de linha (24 × 24, traço na cor do texto), desenhados para o SearchPDF.
 * Nada vem da internet (FR-031). Uso: Icone.pasta ou Icone.svg("pasta", "p").
 */
(function () {
  "use strict";

  const caminhos = {
    busca: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    pasta: '<path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2.2h7a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    pastaAbrir: '<path d="M3.5 17V7.5a2 2 0 0 1 2-2h4l2 2.2h6a2 2 0 0 1 2 2V11"/><path d="M3.5 17.5 6 11.8a1.5 1.5 0 0 1 1.4-.9h13a1 1 0 0 1 .9 1.4L19 17.6a2 2 0 0 1-1.8 1.1H5.1a1.6 1.6 0 0 1-1.6-1.2z"/>',
    escaneada: '<path d="M6 7.5V3.5h8l4 4v0M18 16.5v4H6v-4"/><path d="M14 3.5v4h4"/><path d="M3 12h18"/>',
    preferencias: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    certo: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    certoCirculo: '<circle cx="12" cy="12" r="8.5"/><path d="m8.3 12.3 2.6 2.6 5-5.3"/>',
    aviso: '<path d="M12 4.2 2.9 19.5h18.2z"/><path d="M12 10v4.2"/><circle cx="12" cy="16.9" r=".6" fill="currentColor"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="8" r=".6" fill="currentColor"/>',
    erro: '<circle cx="12" cy="12" r="8.5"/><path d="m9 9 6 6M15 9l-6 6"/>',
    fechar: '<path d="m6 6 12 12M18 6 6 18"/>',
    seta: '<path d="m9.5 6 6 6-6 6"/>',
    setaEsq: '<path d="m14.5 6-6 6 6 6"/>',
    setaBaixo: '<path d="m6 9.5 6 6 6-6"/>',
    documento: '<path d="M6.5 3.5h7.5l4 4v12.5a.5.5 0 0 1-.5.5h-11a.5.5 0 0 1-.5-.5V4a.5.5 0 0 1 .5-.5z"/><path d="M13.5 3.5V8h4.5M9 12.5h6M9 16h4"/>',
    abrir: '<path d="M13.5 4.5h6v6M19.5 4.5 11 13"/><path d="M17.5 13.5v5a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1v-11a1 1 0 0 1 1-1h5"/>',
    parar: '<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
    lista: '<path d="M9 7h11M9 12h11M9 17h11"/><path d="m3.5 7 1 1 2-2M3.5 12l1 1 2-2M3.5 17l1 1 2-2"/>',
    nuvem: '<path d="M7 18.5a4.5 4.5 0 0 1-.6-9 6 6 0 0 1 11.5 1.7A3.7 3.7 0 0 1 17.5 18.5z"/>',
    relogio: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    lixeira: '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5a1 1 0 0 0 1 .9h7a1 1 0 0 0 1-.9l1-12.5"/>',
    historico: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3"/><path d="M4 4.5v3.5h3.5"/><path d="M12 8v4.3l2.8 1.7"/>',
    salvar: '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5"/><path d="M5 19.5h14"/>',
    girar: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4.5V9h-4.5"/>',
    carregando: '<path d="M12 3.5a8.5 8.5 0 1 1-8.5 8.5" />',
    sol: '<circle cx="12" cy="12" r="3.5"/><path d="M12 3.5v2M12 18.5v2M3.5 12h2M18.5 12h2M6 6l1.4 1.4M16.6 16.6 18 18M6 18l1.4-1.4M16.6 7.4 18 6"/>',
    chave: '<circle cx="8" cy="15" r="4"/><path d="m11 12 8.5-8.5M16.5 6.5l2.5 2.5"/>',
    mais: '<path d="M12 5.5v13M5.5 12h13"/>',
    menos: '<path d="M5.5 12h13"/>',
    ajustar: '<path d="M3.5 12h17M7 8.5 3.5 12 7 15.5M17 8.5l3.5 3.5-3.5 3.5"/>',
    ampliar: '<path d="M14 4.5h5.5V10M19.5 4.5 13.5 10.5M10 19.5H4.5V14M4.5 19.5l6-6"/>',
  };

  function svg(nome, tamanho) {
    const classe = tamanho ? "icone " + tamanho : "icone";
    return (
      '<svg class="' + classe + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      (caminhos[nome] || "") + "</svg>"
    );
  }

  const Icone = { svg };
  Object.keys(caminhos).forEach((nome) => {
    Icone[nome] = svg(nome);
  });
  window.Icone = Icone;
})();
