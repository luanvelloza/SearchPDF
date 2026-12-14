/*
 * Núcleo do protótipo: estado, desenho e eventos.
 * As telas ficam em telas.js; a busca simulada em simulacao.js; o painel em painel.js.
 * Sem bibliotecas e sem módulos ES, para abrir com duplo clique (file://).
 */
(function () {
  "use strict";

  const D = window.Dados;
  const ICONE = "../../../../packaging/icon/SearchPDF.svg";
  const ICONE_PEQUENO = "../../../../packaging/icon/SearchPDF-small.svg";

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
      historico: { termos: D.historicoTermos.slice(), pastas: D.historicoPastas.slice() },
      cenario: { nuvem: true, escaneadas: true, erro: false },
      execucao: null,
      resultado: null,
      resumoVerTodos: false,
      lista: null,
      escaneadas: { pasta: "D:\\RH\\2026\\Ponto", subpastas: true, estimativa: null,
        preparadas: new Set(), cacheMb: 312, lidasAntes: 120 },
      registros: { kb: 48, erros: 2, logs: 0 },
      listasSalvas: D.listasSalvas.slice(),
      dialogo: null,
      mensagem: null,
      fechada: false,
      ajuda: null,
      proto: { tamanho: "1024" },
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
  App.nomeArquivo = (caminho) => caminho.split("\\").pop();
  App.pastaDoArquivo = (caminho) => {
    const p = caminho.split("\\");
    p.pop();
    return p.length ? p.join("\\") + "\\" : "";
  };
  App.duracao = function (segundos) {
    const s = Math.round(segundos);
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
  App.erro = function (texto, id) {
    if (!texto) return "";
    return '<div class="mensagem-erro" id="' + id + '" role="alert">' + Icone.svg("aviso", "p") +
      "<span>" + texto + "</span></div>";
  };

  /* ---------- Tema e tamanho (só do protótipo) ---------- */

  const escuroDoSistema = window.matchMedia("(prefers-color-scheme: dark)");
  App.aplicarTema = function () {
    const t = App.estado.prefs.tema;
    const tema = t === "sistema" ? (escuroDoSistema.matches ? "escuro" : "claro") : t;
    document.documentElement.dataset.tema = tema;
  };
  escuroDoSistema.addEventListener("change", App.aplicarTema);

  App.aplicarTamanho = function () {
    const janela = document.getElementById("janela");
    const t = App.estado.proto.tamanho;
    janela.classList.toggle("livre", t === "livre");
    if (t === "livre") {
      janela.style.width = "";
      janela.style.height = "";
    } else if (t === "1366") {
      // 1366 × 768 com escala de 150%, menos a barra de tarefas: cerca de 911 × 480
      janela.style.width = "911px";
      janela.style.height = "480px";
    } else {
      janela.style.width = "1024px";
      janela.style.height = "640px";
    }
  };

  /* ---------- Desenho ---------- */

  App.render = function () {
    const raiz = document.getElementById("app-raiz");
    const ativo = document.activeElement && document.activeElement.id;
    const rolagens = {};
    raiz.querySelectorAll("[data-rolagem]").forEach((el) => {
      rolagens[el.dataset.rolagem] = el.scrollTop;
    });

    const e = App.estado;
    if (e.fechada) {
      raiz.innerHTML =
        '<div class="janela-fechada"><img src="' + ICONE + '" alt=""><p>A janela do SearchPDF foi fechada.</p>' +
        '<button class="botao primario" data-acao="reabrir" id="reabrir">Abrir de novo</button></div>';
    } else {
      raiz.innerHTML =
        '<div class="app">' + App.telas.abas() +
        '<div class="app-tela">' + App.telas[e.tela]() + "</div>" +
        (e.dialogo ? App.telas.dialogo(e.dialogo) : "") +
        (e.mensagem ? '<div class="mensagem-rapida" role="status">' + Icone.svg("info", "p") +
          "<span>" + e.mensagem + "</span></div>" : "") +
        '<div class="so-leitor" aria-live="polite" id="anuncio"></div></div>';
    }

    raiz.querySelectorAll("[data-rolagem]").forEach((el) => {
      if (rolagens[el.dataset.rolagem] != null) el.scrollTop = rolagens[el.dataset.rolagem];
    });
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
    else if (el.dataset.proto) App.acoes.proto(el, ev);
    else if (el.dataset.local) App.acoes.local(el, ev);
  }

  function aoTeclar(ev) {
    const e = App.estado;
    if (e.fechada) return;
    if (e.dialogo) {
      if (ev.key === "Escape") {
        ev.preventDefault();
        const d = e.dialogo;
        if (d.aoEsc) d.aoEsc();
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

  App.iniciar = function () {
    const raiz = document.getElementById("app-raiz");
    raiz.addEventListener("click", aoClicar);
    raiz.addEventListener("input", aoDigitar);
    raiz.addEventListener("change", aoDigitar);
    document.getElementById("barra-titulo").addEventListener("click", aoClicar);
    const painel = document.getElementById("painel");
    painel.addEventListener("click", aoClicar);
    painel.addEventListener("change", aoDigitar);
    document.addEventListener("keydown", aoTeclar);
    document.getElementById("icone-titulo").src = ICONE_PEQUENO;

    App.aplicarTema();
    App.aplicarTamanho();
    App.painel.render();
    App.render();
    App.acoes.porEndereco();
  };

  App.recomecar = function () {
    if (App.sim) App.sim.parar();
    const proto = App.estado.proto;
    const cenario = App.estado.cenario;
    const tema = App.estado.prefs.tema;
    App.estado = estadoInicial();
    App.estado.prefs.tema = tema;
    App.estado.proto = proto;
    App.estado.cenario = cenario;
  };

  App.formInicial = formInicial;

  window.addEventListener("error", (ev) => {
    const raiz = document.getElementById("app-raiz");
    if (raiz) {
      const div = document.createElement("div");
      div.style.cssText = "position:absolute;left:8px;right:8px;bottom:8px;z-index:99;padding:8px;" +
        "background:#ffe;border:1px solid #c00;color:#900;font:12px monospace";
      div.textContent = "Erro no protótipo: " + ev.message + " (" + ev.lineno + ")";
      raiz.appendChild(div);
    }
  });

  document.addEventListener("DOMContentLoaded", App.iniciar);
})();
