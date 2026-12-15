/*
 * Núcleo da tela do SearchPDF: estado, desenho e eventos (veio do protótipo aprovado).
 * As telas ficam em telas.js, as ações em acoes.js, os textos em textos.js e as chamadas ao
 * Python em ponte.js. Sem bibliotecas e sem módulos ES (a página abre por file://).
 */
(function () {
  "use strict";

  /* O que a tela sabe do computador, preenchido pelo bootstrap() (antes, dados.js). */
  const D = {
    DESTINO_PADRAO: "",
    DOCUMENTOS: "",
    historicoTermos: [],
    historicoPastas: [],
    historicoDestinos: [],
    pastasExistentes: [],
    /* Comparação das sugestões: sem acentos, sem maiúsculas, espaços simples. */
    normalizar(t) {
      return String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
        .replace(/\s+/g, " ").trim();
    },
  };
  const ICONE = "img/SearchPDF.svg";
  const ICONE_PEQUENO = "img/SearchPDF-small.svg";

  const PREFS_PADRAO = {
    ocr: false, aproximada: false, limiar: 85, workers: "auto", motor: "windows", rotate: "auto",
    dpi: 300, minChars: 50, cacheMax: "1 GB", lembrarTermos: true, log: false, tema: "sistema",
  };

  function formInicial(prefs) {
    return {
      termo: "", pasta: "", destino: D.DESTINO_PADRAO, ocr: prefs.ocr,
      modo: "tolerante", aproximada: prefs.aproximada, limiar: prefs.limiar,
      subpastas: true, nuvem: true, incluir: "", excluir: "", motor: prefs.motor, rotate: prefs.rotate,
      relatorio: true, porPagina: false,
    };
  }

  function estadoInicial() {
    const prefs = Object.assign({}, PREFS_PADRAO);
    return {
      aba: "procurar",
      tela: "procurar",
      form: formInicial(prefs),
      erros: {},
      maisOpcoes: false,
      sugestao: null,
      prefs,
      prefErros: {},
      prefRascunho: {},
      historico: { termos: D.historicoTermos.slice(), pastas: D.historicoPastas.slice(),
        destinos: D.historicoDestinos.slice() },
      execucao: null,
      resultado: null,
      resumoVerTodos: {},
      lista: null,
      escaneadas: { pasta: "D:\\RH\\2026\\Ponto", subpastas: true, estimativa: null,
        preparadas: new Set(), cacheMb: 312, lidasAntes: 120 },
      registros: { kb: 48, erros: 2, logs: 0 },
      dialogo: null,
      mensagem: null,
      fechando: false,
      ajuda: null,
      sistema: { escuro: false, escala: 1, nucleos: 1 },
      motores: [],
      opcoesLidas: false,
      app: { nome: "SearchPDF", versao: "", edicao: "" },
    };
  }

  const App = {
    D, ICONE, ICONE_PEQUENO, PREFS_PADRAO,
    estado: estadoInicial(),
    telas: {},
    acoes: {},
  };
  window.App = App;

  /* ---------- Utilitários ---------- */

  App.esc = function (t) {
    return String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  };
  App.num = (n) => Number(n).toLocaleString("pt-BR");
  App.plural = (n, um, varios) => App.num(n) + " " + (n === 1 ? um : varios);
  /* Um número com a palavra de textos.js: App.contar(3, X.palavras.pdf) = "3 PDFs". */
  App.contar = (n, par) => App.plural(n, par[0], par[1]);
  /* Tamanho com vírgula decimal, como no terminal: 2,3 GB. */
  App.tamanho = function (bytes) {
    let n = Number(bytes) || 0;
    for (const unidade of ["B", "KB", "MB", "GB"]) {
      if (n < 1024 || unidade === "GB") {
        return (unidade === "B" ? n.toFixed(0) : n.toFixed(1)).replace(".", ",") + " " + unidade;
      }
      n /= 1024;
    }
    return "";
  };
  App.nomeArquivo = (caminho) => String(caminho).split("\\").pop();
  App.pastaDoArquivo = (caminho) => {
    const p = caminho.split("\\");
    p.pop();
    return p.length ? p.join("\\") + "\\" : "";
  };
  App.duracao = function (segundos) {
    const s = Math.round(segundos);
    if (s < 1) return "menos de 1 s";
    if (s < 60) return s + " s";
    const m = Math.floor(s / 60);
    return m + " min " + (s % 60) + " s";
  };
  App.mesmaPasta = (a, b) => a.replace(/\\+$/, "").toLowerCase() === b.replace(/\\+$/, "").toLowerCase();
  App.dentroDe = function (filha, mae) {
    const f = filha.replace(/\\+$/, "").toLowerCase();
    const m = mae.replace(/\\+$/, "").toLowerCase();
    return f === m || f.startsWith(m + "\\");
  };
  App.pastaExiste = (p) => D.pastasExistentes.some((x) => App.mesmaPasta(x, p));
  App.erroHtml = function (texto, id) {
    if (!texto) return "";
    return '<div class="mensagem-erro" id="' + id + '" role="alert">' + Icone.svg("aviso", "p") +
      "<span>" + texto + "</span></div>";
  };
  /* O lugar do erro de um campo: acoes.js troca só o conteúdo, sem redesenhar a tela. */
  App.erro = (texto, id) => '<div class="lugar-erro" id="lugar-' + id + '">' + App.erroHtml(texto, id) + "</div>";

  /* ---------- Tema e tamanho do texto ---------- */

  const escuroDoSistema = window.matchMedia("(prefers-color-scheme: dark)");
  App.aplicarTema = function () {
    const t = App.estado.prefs.tema;
    const tema = t === "sistema" ? (escuroDoSistema.matches ? "escuro" : "claro") : t;
    document.documentElement.dataset.tema = tema;
  };
  escuroDoSistema.addEventListener("change", App.aplicarTema);

  /* Acessibilidade > Tamanho do texto do Windows (100 a 225%) na fonte da raiz (FR-030). */
  App.aplicarEscala = function () {
    const escala = App.estado.sistema.escala || 1;
    document.documentElement.style.fontSize = escala === 1 ? "" : (escala * 100).toFixed(0) + "%";
  };

  /* ---------- Vista da página: zoom, centrar no termo ---------- */

  // 100% = página A4 a 96 dpi (794 px de largura); a página desenhada tem 236 px.
  // No aplicativo, a página é desenhada de novo na resolução do zoom, para continuar nítida.
  const PAGINA_PX = 236;
  const A4_PX = 794;
  const PASSOS = [25, 33, 50, 67, 75, 100, 125, 150, 200, 300, 400];
  const fatorDe = (pct) => ((pct / 100) * A4_PX) / PAGINA_PX;
  const pctDe = (fator) => Math.round(((fator * PAGINA_PX) / A4_PX) * 100);
  const chaveZoom = (vista) => (vista === "ampliada" ? "zoomAmpliada" : "zoom");
  const caixaDe = (vista) => document.querySelector('.vista-caixa[data-vista="' + vista + '"]');

  function fatorDaLargura(caixa) {
    const cs = getComputedStyle(caixa);
    const livre = caixa.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 6;
    return Math.min(fatorDe(PASSOS[PASSOS.length - 1]), Math.max(fatorDe(PASSOS[0]), livre / PAGINA_PX));
  }
  function fatorAtual(caixa) {
    const valor = App.estado.lista && App.estado.lista[chaveZoom(caixa.dataset.vista)];
    return typeof valor === "number" ? fatorDe(valor) : fatorDaLargura(caixa);
  }

  App.vistas = {
    /* Aplica o zoom guardado em cada vista desenhada e acerta o valor, os limites e "Ajustar". */
    ajustar() {
      const l = App.estado.lista;
      if (!l) return;
      document.querySelectorAll(".vista-caixa[data-vista]").forEach((caixa) => {
        const vista = caixa.dataset.vista;
        const fator = fatorAtual(caixa);
        const alvo = caixa.querySelector(".zoom-alvo");
        if (alvo) alvo.style.zoom = fator;
        const pct = pctDe(fator);
        const sel = '[data-vista="' + vista + '"]';
        document.querySelectorAll(".zoom-valor" + sel).forEach((o) => { o.textContent = pct + "%"; });
        document.querySelectorAll('[data-acao="zoom"]' + sel).forEach((b) => {
          const limite = Number(b.dataset.passo) < 0 ? pct <= PASSOS[0] : pct >= PASSOS[PASSOS.length - 1];
          if (limite) b.setAttribute("aria-disabled", "true");
          else b.removeAttribute("aria-disabled");
        });
        document.querySelectorAll('[data-acao="zoomAjustar"]' + sel).forEach((b) => {
          b.setAttribute("aria-pressed", String(typeof l[chaveZoom(vista)] !== "number"));
        });
        caixa.classList.toggle("pode-arrastar",
          caixa.scrollWidth > caixa.clientWidth + 1 || caixa.scrollHeight > caixa.clientHeight + 1);
      });
    },

    /* Um passo de zoom, mantendo parado o ponto sob o ponteiro (ou o meio da vista). */
    mudar(vista, passo, ancora) {
      const l = App.estado.lista;
      const caixa = caixaDe(vista);
      if (!l || !caixa) return;
      const atual = pctDe(fatorAtual(caixa));
      const novo = passo > 0 ? PASSOS.find((p) => p > atual) : PASSOS.slice().reverse().find((p) => p < atual);
      if (novo == null) return;
      const ax = ancora ? ancora.x : caixa.clientWidth / 2;
      const ay = ancora ? ancora.y : caixa.clientHeight / 2;
      const rx = (caixa.scrollLeft + ax) / caixa.scrollWidth;
      const ry = (caixa.scrollTop + ay) / caixa.scrollHeight;
      l[chaveZoom(vista)] = novo;
      App.vistas.ajustar();
      caixa.scrollLeft = rx * caixa.scrollWidth - ax;
      caixa.scrollTop = ry * caixa.scrollHeight - ay;
    },

    ajustarLargura(vista) {
      const l = App.estado.lista;
      if (!l) return;
      l[chaveZoom(vista)] = "ajustar";
      App.vistas.ajustar();
      App.vistas.centrar(vista);
    },

    /* Põe o termo destacado no meio da vista. */
    centrar(vista) {
      const caixa = caixaDe(vista);
      const marca = caixa && caixa.querySelector("mark");
      if (!marca) return;
      const c = caixa.getBoundingClientRect();
      const m = marca.getBoundingClientRect();
      caixa.scrollLeft += m.left + m.width / 2 - (c.left + caixa.clientLeft + caixa.clientWidth / 2);
      caixa.scrollTop += m.top + m.height / 2 - (c.top + caixa.clientTop + caixa.clientHeight / 2);
    },
  };

  /* ---------- Desenho ---------- */

  App.render = function () {
    const raiz = document.getElementById("app-raiz");
    const ativo = document.activeElement && document.activeElement.id;
    const rolagens = {};
    raiz.querySelectorAll("[data-rolagem]").forEach((el) => {
      rolagens[el.dataset.rolagem] = [el.scrollTop, el.scrollLeft];
    });

    const e = App.estado;
    const ampliada = e.tela === "lista" && e.lista && e.lista.ampliada;
    raiz.innerHTML =
      '<div class="app">' + App.telas.abas() +
      '<div class="app-tela">' + App.telas[e.tela]() + "</div>" +
      (ampliada ? App.telas.ampliada() : "") +
      (e.dialogo ? App.telas.dialogo(e.dialogo) : "") +
      (e.mensagem ? '<div class="mensagem-rapida" role="status">' + Icone.svg("info", "p") +
        "<span>" + e.mensagem + "</span></div>" : "") +
      '<div class="so-leitor" aria-live="polite" id="anuncio"></div></div>';

    // Com a página ampliada ou uma caixa aberta, o que está atrás não recebe foco nem cliques.
    if (ampliada || e.dialogo) {
      raiz.querySelectorAll(".app > .abas, .app > .app-tela" + (e.dialogo ? ", .app > .veu-vista" : ""))
        .forEach((el) => { el.inert = true; });
    }

    const lista = e.tela === "lista" && e.lista;
    App.vistas.ajustar();
    if (lista) App.linhas.medir();
    raiz.querySelectorAll("[data-rolagem]").forEach((el) => {
      const r = rolagens[el.dataset.rolagem];
      if (r) [el.scrollTop, el.scrollLeft] = r;
    });
    if (lista) {
      App.linhas.desenhar();
      App.telas.atualizarLista();
    }
    if (lista && e.lista.centrar) {
      e.lista.centrar = false;
      App.vistas.centrar("previa");
      App.vistas.centrar("ampliada");
    }
    if (e.sugestao) App.telas.sugestoes(); // abertas antes do redesenho: continuam abertas
    const alvo = App.focar || ativo;
    App.focar = null;
    if (alvo) {
      const el = document.getElementById(alvo);
      if (el) el.focus({ preventScroll: false });
    }
    if (App.depoisDeDesenhar) {
      const f = App.depoisDeDesenhar;
      App.depoisDeDesenhar = null;
      f();
    }
  };

  App.mensagem = function (texto) {
    App.estado.mensagem = texto;
    App.render();
    clearTimeout(App._mensagemTimer);
    App._mensagemTimer = setTimeout(() => {
      App.estado.mensagem = null;
      const el = document.querySelector(".mensagem-rapida");
      if (el) el.remove();
    }, 3800);
  };

  App.abrirDialogo = function (d) {
    App.estado.dialogo = d;
    App.focar = d.foco || "dialogo-b" + (d.botoes.findIndex((b) => b.padrao) >= 0
      ? d.botoes.findIndex((b) => b.padrao) : d.botoes.length - 1);
    App.render();
  };
  App.fecharDialogo = function () {
    App.estado.dialogo = null;
  };

  App.irPara = function (tela, aba) {
    App.estado.tela = tela;
    if (aba) App.estado.aba = aba;
    App.estado.sugestao = null;
    App.render();
  };

  /* ---------- Eventos ---------- */

  function aoClicar(ev) {
    // Clique no fundo escurecido fecha a página ampliada.
    if (ev.target.classList && ev.target.classList.contains("veu-vista")) {
      App.acoes.fecharAmpliada();
      return;
    }
    const el = ev.target.closest("[data-acao]");
    if (!el || el.disabled) return;
    const nome = el.dataset.acao;
    const acao = App.acoes[nome];
    if (acao) {
      ev.preventDefault();
      acao(el, ev);
    }
  }

  function aoDigitar(ev) {
    const el = ev.target;
    if (el.dataset.campo) App.acoes.campo(el, ev);
    else if (el.dataset.pref) App.acoes.pref(el, ev);
    else if (el.dataset.local) App.acoes.local(el, ev);
  }

  function aoTeclar(ev) {
    const e = App.estado;
    if (e.dialogo) {
      if (ev.key === "Escape") {
        ev.preventDefault();
        const d = e.dialogo;
        if (d.aoEsc) d.aoEsc();
      } else if (ev.key === "Tab") {
        // O foco circula só dentro da caixa.
        ev.preventDefault();
        const itens = Array.from(document.querySelectorAll(
          ".dialogo button:not([disabled]), .dialogo input:not([disabled])"));
        if (!itens.length) return;
        const pos = itens.indexOf(document.activeElement);
        const passo = ev.shiftKey ? -1 : 1;
        itens[(pos + passo + itens.length) % itens.length].focus();
      }
      return;
    }
    if (ev.key === "Escape" && e.tela === "andamento" && e.execucao && !e.execucao.parando) {
      ev.preventDefault();
      App.acoes.parar();
      return;
    }
    if (App.acoes.teclaTela) App.acoes.teclaTela(ev);
  }

  /* Ctrl + roda do mouse: zoom na vista sob o ponteiro. */
  let rodaAcumulada = 0;
  function aoRolar(ev) {
    const caixa = ev.target.closest(".vista-caixa");
    if (!caixa || !ev.ctrlKey) return;
    ev.preventDefault();
    rodaAcumulada += ev.deltaY;
    if (Math.abs(rodaAcumulada) < 40) return;
    const r = caixa.getBoundingClientRect();
    App.vistas.mudar(caixa.dataset.vista, rodaAcumulada < 0 ? 1 : -1,
      { x: ev.clientX - r.left - caixa.clientLeft, y: ev.clientY - r.top - caixa.clientTop });
    rodaAcumulada = 0;
  }

  /* Arrastar a página com o mouse quando ela não cabe na vista. */
  let arrasto = null;
  function aoApertar(ev) {
    const caixa = ev.target.closest(".vista-caixa.pode-arrastar");
    if (!caixa || ev.button !== 0 || ev.pointerType === "touch") return;
    ev.preventDefault();
    caixa.focus({ preventScroll: true });
    caixa.setPointerCapture(ev.pointerId);
    caixa.classList.add("arrastando");
    arrasto = { caixa, x: ev.clientX, y: ev.clientY, esq: caixa.scrollLeft, topo: caixa.scrollTop };
  }
  function aoMover(ev) {
    if (!arrasto) return;
    arrasto.caixa.scrollLeft = arrasto.esq - (ev.clientX - arrasto.x);
    arrasto.caixa.scrollTop = arrasto.topo - (ev.clientY - arrasto.y);
  }
  function aoSoltar() {
    if (!arrasto) return;
    arrasto.caixa.classList.remove("arrastando");
    arrasto = null;
  }

  /* As preferências de busca (o mesmo config.toml da linha de comando), pelo options().
     As opções do formulário que a pessoa ainda não mexeu passam a seguir as preferências. */
  App.aplicarOpcoes = function (o) {
    const e = App.estado;
    const antes = formInicial(e.prefs);
    Object.assign(e.prefs, {
      ocr: !!o.ocr, aproximada: !!o.fuzzy, limiar: o.fuzzy_threshold, motor: o.ocr_engine,
      rotate: o.ocr_rotate, dpi: o.ocr_dpi, minChars: o.ocr_min_chars, workers: String(o.workers),
    });
    e.motores = o.engines || [];
    e.opcoesLidas = true;
    const depois = formInicial(e.prefs);
    ["ocr", "aproximada", "limiar", "motor", "rotate"].forEach((c) => {
      if (String(e.form[c]) === String(antes[c])) e.form[c] = depois[c];
    });
  };

  /* Põe na tela o que o bootstrap() mandou (preferências da janela, sistema, histórico). */
  App.aplicarBootstrap = function (b) {
    const e = App.estado;
    e.app = { nome: b.app, versao: b.version, edicao: b.edition };
    e.sistema = { escuro: b.system.dark, escala: b.system.text_scale, nucleos: b.system.cpu_count };
    e.prefs.tema = b.prefs.tema;
    e.prefs.lembrarTermos = b.prefs.lembrar_termos;
    e.prefs.log = b.prefs.log_completo;
    D.DESTINO_PADRAO = b.defaults.output_dir || "";
    D.historicoTermos = b.history.termos.slice();
    D.historicoPastas = b.history.pastas_pdf.map((p) => p.path);
    D.historicoDestinos = b.history.pastas_destino.map((p) => p.path);
    D.pastasExistentes = b.history.pastas_pdf.concat(b.history.pastas_destino)
      .filter((p) => p.available).map((p) => p.path);
    e.historico = { termos: D.historicoTermos.slice(), pastas: D.historicoPastas.slice(),
      destinos: D.historicoDestinos.slice() };
    e.form = formInicial(e.prefs);
    if (b.defaults.input_dir) e.form.pasta = b.defaults.input_dir;
  };

  App.iniciar = async function () {
    const raiz = document.getElementById("app-raiz");
    raiz.addEventListener("click", aoClicar);
    raiz.addEventListener("wheel", aoRolar, { passive: false });
    raiz.addEventListener("pointerdown", aoApertar);
    raiz.addEventListener("pointermove", aoMover);
    raiz.addEventListener("pointerup", aoSoltar);
    raiz.addEventListener("pointercancel", aoSoltar);
    // Duplo clique na prévia abre a página ampliada.
    raiz.addEventListener("dblclick", (ev) => {
      if (ev.target.closest('.vista-caixa[data-vista="previa"]')) App.acoes.ampliar();
    });
    // "Ajustar à largura" acompanha o tamanho da janela.
    new ResizeObserver(() => {
      App.vistas.ajustar();
      App.linhas.desenhar();
    }).observe(raiz);
    raiz.addEventListener("input", aoDigitar);
    raiz.addEventListener("change", aoDigitar);
    document.addEventListener("keydown", aoTeclar);

    const b = await window.Ponte.chamar("bootstrap");
    if (!b.error) App.aplicarBootstrap(b);
    App.aplicarTema();
    App.aplicarEscala();
    App.render();
    if (b.error) App.erroInesperado(b.error);
    // Depois do primeiro desenho: o Python começa a carregar a busca por trás (R15).
    window.Ponte.depoisDoQuadro(async () => {
      await window.Ponte.chamar("ready");
      const o = await window.Ponte.chamar("options");
      if (o.error) return;
      App.aplicarOpcoes(o);
      if (!App.estado.execucao) App.render();
    });
  };

  /* Erro inesperado: a mensagem simples e, se houver, o link "Ver detalhes" (FR-028). */
  App.erroInesperado = function (erro) {
    const X = window.Textos;
    const detalhes = erro && erro.details_file;
    App.abrirDialogo({
      icone: "erro",
      tom: "aviso",
      titulo: !erro || !X.erros[erro.code] || erro.code === "unexpected" ? X.janela.erroTitulo
        : X.titulos[erro.code] || X.titulos.outro,
      corpo: "<p>" + App.esc(X.erro(erro)) + "</p>",
      botoes: (detalhes ? [{ rotulo: X.janela.verDetalhes, aoClicar: () => {
        window.Ponte.chamar("open_path", "details", detalhes);
      } }] : []).concat([{ rotulo: "OK", primario: true, padrao: true,
        aoClicar: () => { App.fecharDialogo(); App.render(); } }]),
      aoEsc: () => { App.fecharDialogo(); App.render(); },
    });
  };

  App.recomecar = function () {
    const anterior = App.estado;
    App.estado = estadoInicial();
    App.estado.prefs = anterior.prefs;
    App.estado.sistema = anterior.sistema;
    App.estado.app = anterior.app;
    App.estado.motores = anterior.motores;
    App.estado.opcoesLidas = anterior.opcoesLidas;
    App.estado.historico = anterior.historico;
    App.estado.form = formInicial(anterior.prefs);
  };

  App.formInicial = formInicial;

  window.addEventListener("error", (ev) => {
    console.error("tela", ev.message, ev.filename, ev.lineno);
  });

  document.addEventListener("DOMContentLoaded", App.iniciar);
})();
