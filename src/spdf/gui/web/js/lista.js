/*
 * A lista virtual das páginas encontradas (research R16, SC-005): só as linhas à vista existem
 * na página, todas com a mesma altura, para milhares de páginas rolarem e responderem na hora.
 * O estado fica em App.estado.lista; as ações, em acoes.js; a moldura, em telas.js.
 */
(function () {
  "use strict";

  const App = window.App;
  const X = window.Textos;
  const esc = App.esc;
  const L = X.lista;
  const FOLGA = 8; // linhas desenhadas além das que cabem, para rolar sem falhas

  const caixa = () => document.getElementById("lista-tabela");
  const corpo = () => document.getElementById("lista-corpo");
  /* O cabeçalho tem a altura de uma linha: a medida acompanha o tamanho do texto do Windows. */
  const altura = (c) => c.firstElementChild.getBoundingClientRect().height || 1;

  /* Uma linha do done da ponte (data-model PageRow). */
  function item(linha) {
    return { id: linha.id, tipo: linha.kind === "approximate" ? "aprox" : "exato", arquivo: linha.relative_path,
      caminho: linha.path, pagina: linha.page, sim: linha.similarity, trecho: linha.snippet, ocr: !!linha.via_ocr,
      marcada: linha.marked };
  }

  /* A pasta que contém todos os arquivos: uma lista aberta traz caminhos inteiros. */
  function pastaComum(caminhos) {
    if (!caminhos.length) return "";
    let comum = caminhos[0].split("\\").slice(0, -1);
    caminhos.forEach((c) => {
      const partes = c.split("\\");
      let i = 0;
      while (i < comum.length && i < partes.length - 1 && comum[i].toLowerCase() === partes[i].toLowerCase()) i += 1;
      comum = comum.slice(0, i);
    });
    return comum.join("\\");
  }

  /* As posições mostradas: todas, ou só as aproximadas. */
  function visiveis(l) {
    if (!l.visiveis || l.visiveisDe !== l.filtro) {
      l.visiveis = l.itens.map((_, i) => i).filter((i) => l.filtro !== "aprox" || l.itens[i].tipo === "aprox");
      l.visiveisDe = l.filtro;
    }
    return l.visiveis;
  }

  const etiquetaTipo = (a) =>
    (a.tipo === "aprox" ? '<span class="etiqueta aprox">' + X.formatar(L.aprox, { n: a.sim }) + "</span>"
      : '<span class="etiqueta">' + L.exato + "</span>") +
    (a.ocr ? ' <span class="etiqueta ocr" title="' + L.ocrDica + '">OCR</span>' : "");

  function linha(l, i, pos) {
    const a = l.itens[i];
    const ver = l.modo === "ver";
    const pasta = App.pastaDoArquivo(a.arquivo);
    return '<div role="row" class="linha' + (i === l.atual ? " atual" : "") + (!ver && !a.marcada ? " desmarcada" : "") +
      '" id="linha-' + i + '" data-acao="linha" data-i="' + i + '" aria-rowindex="' + (pos + 2) +
      '" aria-selected="' + (i === l.atual) + '">' +
      (ver ? "" : '<span role="gridcell" class="marcar marca" data-acao="marcarLinha" data-i="' + i + '"><input type="checkbox" tabindex="-1" aria-label="' +
        esc(X.formatar(L.extrairPagina, { n: a.pagina, arquivo: App.nomeArquivo(a.arquivo) })) + '"' + (a.marcada ? " checked" : "") + "></span>") +
      '<span role="gridcell" class="arquivo" title="' + esc(a.caminho) + '"><span class="pasta">' + esc(pasta) + "</span><span>" +
      esc(App.nomeArquivo(a.arquivo)) + "</span></span>" +
      '<span role="gridcell" class="num">' + App.num(a.pagina) + '</span><span role="gridcell">' + etiquetaTipo(a) + "</span>" +
      '<span role="gridcell" class="trecho" title="' + esc(a.trecho) + '">' + esc(a.trecho) + "</span></div>";
  }

  App.linhas = {
    item, pastaComum, visiveis, etiquetaTipo,

    /* A moldura: o cabeçalho e o corpo com a altura de todas as linhas. */
    html(l) {
      const ver = l.modo === "ver";
      const coluna = (texto, classe) => '<span role="columnheader"' + (classe ? ' class="' + classe + '"' : "") + ">" + texto + "</span>";
      return '<div class="lista-tabela' + (ver ? " so-ver" : "") + '" tabindex="0" id="lista-tabela" data-rolagem="lista" role="grid" aria-label="' +
        (ver ? L.tabelaVer : L.tabela) + '" aria-rowcount="' + (visiveis(l).length + 1) + '">' +
        '<div role="row" class="linha cabeca" aria-rowindex="1">' + (ver ? "" : coluna('<span class="so-leitor">' + L.extrair + "</span>")) +
        coluna(L.arquivo) + coluna(L.pagina, "num") + coluna(L.tipo) + coluna(L.trecho) + "</div>" +
        '<div id="lista-corpo" role="rowgroup"></div></div>';
    },

    /* Antes de devolver a rolagem: o corpo precisa já ter a altura certa. */
    medir() {
      const l = App.estado.lista;
      if (l && corpo()) corpo().style.height = visiveis(l).length * altura(caixa()) + "px";
    },

    /* Desenha as linhas à vista. */
    desenhar() {
      const l = App.estado.lista;
      const c = caixa();
      if (!l || !c) return;
      const h = altura(c);
      const vis = visiveis(l);
      const de = Math.max(0, Math.floor(c.scrollTop / h) - FOLGA);
      const ate = Math.min(vis.length, Math.ceil((c.scrollTop + c.clientHeight) / h) + FOLGA);
      let html = '<div style="height:' + de * h + 'px"></div>';
      for (let pos = de; pos < ate; pos += 1) html += linha(l, vis[pos], pos);
      corpo().innerHTML = html;
      if (document.getElementById("linha-" + l.atual)) c.setAttribute("aria-activedescendant", "linha-" + l.atual);
      else c.removeAttribute("aria-activedescendant");
    },

    /* Rola o mínimo para a linha aparecer inteira, abaixo do cabeçalho fixo. */
    mostrar(i) {
      const l = App.estado.lista;
      const c = caixa();
      const pos = c ? visiveis(l).indexOf(i) : -1;
      if (pos < 0) return;
      const h = altura(c);
      if (pos * h < c.scrollTop) c.scrollTop = pos * h;
      else if ((pos + 2) * h > c.scrollTop + c.clientHeight) c.scrollTop = (pos + 2) * h - c.clientHeight;
    },

    /* Quantas linhas cabem (Page Up e Page Down). */
    porPagina() {
      const c = caixa();
      return Math.max(1, Math.floor(c.clientHeight / altura(c)) - 2);
    },
  };

  /* A rolagem não sobe pela página: ouvida na captura, e desenhada uma vez por quadro. */
  let pedida = false;
  document.addEventListener("scroll", (ev) => {
    if (pedida || !ev.target || ev.target.id !== "lista-tabela") return;
    pedida = true;
    requestAnimationFrame(() => {
      pedida = false;
      App.linhas.desenhar();
    });
  }, true);
})();
