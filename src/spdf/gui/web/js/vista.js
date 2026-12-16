/*
 * A página encontrada na tela (FR-020, research R8): a imagem desenhada pelo Python, o termo
 * destacado por cima, o zoom e o arrastar. Duas vistas mostram a mesma página: "previa", ao lado
 * da lista, e "ampliada". O zoom muda o tamanho na hora; a imagem na nova resolução chega depois.
 */
(function () {
  "use strict";

  const App = window.App;
  const Ponte = window.Ponte;
  const X = window.Textos;
  const V = X.vista;
  const esc = App.esc;

  // 100% = o papel A4 no tamanho de uma tela de 96 pontos por polegada, em pé ou deitado.
  const LARGURA_EM_PE = 794;
  const LARGURA_DEITADA = 1123;
  const PASSOS = [25, 33, 50, 67, 75, 100, 125, 150, 200, 300, 400];
  const ESPERA_DO_ZOOM = 200; // ms depois do último passo, para pedir a imagem mais nítida
  const ESPERA_AO_ANDAR = 40; // ms: quem segura a seta não pede todas as páginas do caminho
  const MAIOR_LADO = 4096; // o limite do Python
  const GUARDADAS = 8; // páginas na memória, para voltar sem pedir de novo

  const caixas = () => Array.from(document.querySelectorAll(".vista-caixa[data-vista]"));
  const caixaDe = (vista) => document.querySelector('.vista-caixa[data-vista="' + vista + '"]');
  const chaveZoom = (vista) => (vista === "ampliada" ? "zoomAmpliada" : "zoom");

  /* ---------- As páginas recebidas (só na memória) ---------- */

  const paginas = new Map(); // "caminho|página" → PageViewResult
  let pedidos = 0;
  let espera = null;

  const chaveDe = (a) => a.caminho + "|" + a.pagina;
  function atual() {
    const l = App.estado.tela === "lista" ? App.estado.lista : null;
    return l && l.itens[l.atual];
  }

  function guardar(chave, p) {
    paginas.delete(chave);
    paginas.set(chave, p);
    while (paginas.size > GUARDADAS) paginas.delete(paginas.keys().next().value);
  }

  /* A regra da busca que achou a página; uma aproximada pode ter ficado abaixo do limiar. */
  function destaqueDe(l, a) {
    const r = l.resultado && l.resultado.regra;
    return r ? { term: r.term, mode: r.mode, threshold: a.tipo === "aprox" ? Math.min(r.threshold, a.sim) : null } : null;
  }

  /* A vista em uso: a ampliada cobre a outra. Numa janela estreita, a do lado não aparece. */
  function vistaEmUso() {
    const c = App.estado.lista.ampliada ? caixaDe("ampliada") : caixaDe("previa");
    return c && c.clientWidth ? c : null;
  }

  function pedir(aPedir) {
    clearTimeout(espera);
    espera = setTimeout(async () => {
      const l = App.estado.lista;
      const a = atual();
      const caixa = a && vistaEmUso();
      if (!caixa) return;
      const tem = paginas.get(chaveDe(a));
      const largura = Math.ceil(larguraDaImagem(caixa, tem) * (window.devicePixelRatio || 1));
      if (tem && (tem.status !== "ok" || !faltaNitidez(tem, largura))) return;
      pedidos += 1;
      const r = await Ponte.chamar("render_page", { path: a.caminho, page: a.pagina, width_px: largura,
        highlight: destaqueDe(l, a), request_id: pedidos });
      if (r.status === "stale") return;
      guardar(chaveDe(a), r.error ? { status: "erro", erro: r.error } : r);
      if (App.estado.lista !== l || atual() !== a) return;
      if (tem && r.status === "ok") trocarImagem(r);
      else App.vistas.redesenhar();
    }, aPedir);
  }

  const faltaNitidez = (p, largura) => largura > p.width * 1.1 && Math.max(p.width, p.height) < MAIOR_LADO - 2;

  /* A mesma página em outra resolução: só a imagem muda; a rolagem e o foco ficam. */
  function trocarImagem(p) {
    document.querySelectorAll(".folha img").forEach((img) => { img.src = p.image; });
  }

  /* ---------- Tamanho na tela ---------- */

  /* O giro vale para o PDF inteiro, enquanto a lista está aberta: um PDF escaneado de lado costuma
     ter todas as páginas assim. Só muda o que aparece na tela, nunca o PDF. */
  const giroDe = (a) => (a && App.estado.lista && (App.estado.lista.giros || {})[a.caminho]) || 0;
  const deLado = (a) => giroDe(a) % 180 !== 0;

  const deitada = (p) => !!p && p.status === "ok" && (p.width > p.height) !== deLado(atual());
  const base = (p) => (deitada(p) ? LARGURA_DEITADA : LARGURA_EM_PE);
  const limitar = (pct) => Math.min(PASSOS[PASSOS.length - 1], Math.max(PASSOS[0], pct));

  function pctDe(caixa, p) {
    const valor = App.estado.lista[chaveZoom(caixa.dataset.vista)];
    if (typeof valor === "number") return valor;
    const cs = getComputedStyle(caixa);
    const livre = caixa.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    return limitar((livre / base(p)) * 100);
  }
  const larguraNaTela = (caixa, p) => (pctDe(caixa, p) / 100) * base(p);
  /* A largura da imagem antes de girar: de lado, ela é a altura do papel na tela. */
  const larguraDaImagem = (caixa, p) => larguraNaTela(caixa, p) * (p && p.status === "ok" && deLado(atual()) ? p.width / p.height : 1);

  /* ---------- A divisória entre a lista e a página (FR-020) ---------- */

  const MAIOR_PREVIA = 50; // % da janela, como no store.py e no CSS
  const PASSO_DA_DIVISORIA = 2;
  const ESPERA_PARA_GUARDAR = 400; // ms depois da última seta
  let esperaGuardar = null;
  let guardada = null;

  const divisao = () => document.querySelector(".divisao");

  /* A menor largura é a original, em rem no CSS: acompanha o tamanho do texto do Windows. */
  function menorPrevia(area) {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    return (parseFloat(getComputedStyle(area).getPropertyValue("--previa-menor")) * rem / area.clientWidth) * 100;
  }

  /* O ponto que fica parado enquanto a página cresce: o termo, se estiver à vista, ou o meio. */
  function pontoFixo() {
    const caixa = caixaDe("previa");
    const c = caixa.getBoundingClientRect();
    const marca = Array.from(caixa.querySelectorAll(".destaque")).map((d) => d.getBoundingClientRect())
      .find((m) => m.top >= c.top && m.bottom <= c.bottom);
    const y = marca ? marca.top + marca.height / 2 - c.top : caixa.clientHeight / 2;
    return { y, fracao: (caixa.scrollTop + y) / caixa.scrollHeight };
  }

  App.divisoria = {
    /* A largura na tela agora, em % da janela. */
    valor() {
      return Math.min(MAIOR_PREVIA, Math.max(menorPrevia(divisao()), App.estado.prefs.previa));
    },

    mudar(pct, ponto) {
      const area = divisao();
      const prefs = App.estado.prefs;
      const fixo = ponto || pontoFixo();
      if (guardada === null) guardada = prefs.previa;
      prefs.previa = pct <= menorPrevia(area) ? 0 : Math.min(MAIOR_PREVIA, Math.round(pct * 10) / 10);
      area.style.setProperty("--previa", prefs.previa + "%");
      App.vistas.aoRedimensionar();
      const caixa = caixaDe("previa");
      caixa.scrollTop = fixo.fracao * caixa.scrollHeight - fixo.y;
      App.linhas.desenhar();
    },

    /* A largura escolhida vale também na próxima vez que a janela abrir. */
    guardar() {
      clearTimeout(esperaGuardar);
      const largura = App.estado.prefs.previa;
      if (guardada === null || guardada === largura) return;
      guardada = largura;
      Ponte.chamar("window_prefs", { previa_largura: largura });
    },

    voltar() {
      App.divisoria.mudar(0);
      App.divisoria.guardar();
    },

    /* ← alarga a página e → estreita, como a linha andaria; Home e End vão aos limites. */
    tecla(ev) {
      const agora = App.divisoria.valor();
      const novo = { ArrowLeft: agora + PASSO_DA_DIVISORIA, ArrowRight: agora - PASSO_DA_DIVISORIA,
        Home: 0, End: MAIOR_PREVIA }[ev.key];
      if (novo === undefined) return;
      ev.preventDefault();
      App.divisoria.mudar(novo);
      clearTimeout(esperaGuardar);
      esperaGuardar = setTimeout(App.divisoria.guardar, ESPERA_PARA_GUARDAR);
    },

    /* Começa a arrastar: devolve o que fazer ao mover e ao soltar. */
    apertar(ev) {
      const alca = document.getElementById("divisoria");
      const area = divisao().getBoundingClientRect();
      const folga = document.getElementById("previa").getBoundingClientRect().left - ev.clientX;
      const ponto = pontoFixo();
      alca.classList.add("arrastando");
      return {
        mover(mv) {
          if (mv.clientX === ev.clientX && !alca.dataset.andou) return; // um clique não muda nada
          alca.dataset.andou = "1";
          App.divisoria.mudar(((area.right - mv.clientX - folga) / area.width) * 100, ponto);
        },
        soltar() {
          alca.classList.remove("arrastando");
          delete alca.dataset.andou;
          App.divisoria.guardar();
        },
      };
    },

    /* O que o leitor de tela diz da divisória. */
    descrever() {
      const alca = document.getElementById("divisoria");
      if (!alca) return;
      const valor = Math.round(App.divisoria.valor());
      alca.setAttribute("aria-valuemin", Math.round(menorPrevia(divisao())));
      alca.setAttribute("aria-valuemax", MAIOR_PREVIA);
      alca.setAttribute("aria-valuenow", valor);
      alca.setAttribute("aria-valuetext", X.formatar(V.divisoriaValor, { n: valor }));
    },
  };

  App.vistas = {
    /* A página na vista: a imagem com os destaques, "Abrindo…" ou por que não dá para ver. */
    html(a) {
      const p = paginas.get(chaveDe(a));
      if (!p) return '<div class="vista-aviso" role="status">' + Icone.svg("carregando", "girando") + "<span>" + V.abrindo + "</span></div>";
      if (p.status !== "ok") {
        const texto = p.status === "missing" ? V.sumiu : p.status === "unreadable" ? V.ilegivel : esc(X.erro(p.erro));
        return '<div class="vista-aviso" role="alert">' + Icone.svg("aviso", "g") + "<span>" + texto + "</span></div>";
      }
      const pct = (n) => (n * 100).toFixed(3) + "%";
      const giro = giroDe(a);
      const lado = giro % 180 !== 0;
      const papel = lado ? p.height + "/" + p.width : p.width + "/" + p.height;
      return '<div class="folha" style="aspect-ratio:' + papel + '"><div class="giro" style="aspect-ratio:' + p.width + "/" + p.height +
        (lado ? ";width:" + pct(p.width / p.height) : "") + (giro ? ";transform:translate(-50%,-50%) rotate(" + giro + "deg)" : "") +
        '"><img draggable="false" alt="' +
        esc(X.formatar(V.descricao, { n: a.pagina, arquivo: App.nomeArquivo(a.arquivo) })) + '" src="' + p.image + '">' +
        p.highlights.map((d) => '<i class="destaque" style="left:' + pct(d[0]) + ";top:" + pct(d[1]) + ";width:" +
          pct(d[2] - d[0]) + ";height:" + pct(d[3] - d[1]) + '"></i>').join("") + "</div></div>";
    },

    /* O trecho lido, quando ele não aparece destacado na página. */
    nota(a) {
      const p = paginas.get(chaveDe(a));
      const texto = a.ocr ? V.semDestaqueOcr : p && p.status === "ok" && !p.highlights.length ? V.semDestaque : "";
      return texto ? '<div class="vista-nota">' + texto + " <span>" + V.trechoLido + ' <span class="mono">' + esc(a.trecho) + "</span></span></div>" : "";
    },

    /* Outra página escolhida: troca só o que está ao lado (ou a ampliada, por cima). */
    redesenhar() {
      const l = App.estado.lista;
      const lado = document.getElementById("previa");
      if (!l || App.estado.tela !== "lista") return;
      l.centrar = true;
      if (l.ampliada || !lado) return App.render();
      const foco = document.activeElement && lado.contains(document.activeElement) ? document.activeElement.id : null;
      lado.outerHTML = App.telas.previa(l);
      if (foco) {
        const el = document.getElementById(foco);
        // No fim da lista o botão usado fica desligado: o foco vai para a página.
        (el && !el.disabled ? el : document.getElementById("vista-previa")).focus({ preventScroll: true });
      }
      App.vistas.depoisDeDesenhar();
    },

    depoisDeDesenhar() {
      const l = App.estado.lista;
      App.vistas.ajustar();
      if (l.centrar) {
        l.centrar = false;
        App.vistas.centrar("previa");
        App.vistas.centrar("ampliada");
      }
      if (atual()) pedir(ESPERA_AO_ANDAR);
    },

    /* Aplica o zoom em cada vista e acerta o valor, os limites e "Ajustar à largura". */
    ajustar() {
      const l = App.estado.lista;
      const a = atual();
      if (!l || !a) return;
      const p = paginas.get(chaveDe(a));
      App.divisoria.descrever();
      caixas().forEach((caixa) => {
        const vista = caixa.dataset.vista;
        const pct = pctDe(caixa, p);
        const folha = caixa.querySelector(".folha");
        if (folha) folha.style.width = larguraNaTela(caixa, p) + "px";
        const sel = '[data-vista="' + vista + '"]';
        document.querySelectorAll(".zoom-valor" + sel).forEach((o) => { o.textContent = Math.round(pct) + "%"; });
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

    /* A janela mudou de tamanho: "Ajustar à largura" acompanha. */
    aoRedimensionar() {
      App.vistas.ajustar();
      if (atual()) pedir(ESPERA_DO_ZOOM);
    },

    /* Um passo de zoom, mantendo parado o ponto sob o ponteiro (ou o meio da vista). */
    mudar(vista, passo, ancora) {
      const l = App.estado.lista;
      const caixa = caixaDe(vista);
      const a = atual();
      if (!caixa || !a) return;
      const agora = Math.round(pctDe(caixa, paginas.get(chaveDe(a))));
      const novo = passo > 0 ? PASSOS.find((p) => p > agora) : PASSOS.slice().reverse().find((p) => p < agora);
      if (novo == null) return;
      const ax = ancora ? ancora.x : caixa.clientWidth / 2;
      const ay = ancora ? ancora.y : caixa.clientHeight / 2;
      const rx = (caixa.scrollLeft + ax) / caixa.scrollWidth;
      const ry = (caixa.scrollTop + ay) / caixa.scrollHeight;
      l[chaveZoom(vista)] = novo;
      App.vistas.ajustar();
      caixa.scrollLeft = rx * caixa.scrollWidth - ax;
      caixa.scrollTop = ry * caixa.scrollHeight - ay;
      pedir(ESPERA_DO_ZOOM);
    },

    /* 90° para a direita, nas duas vistas; a página volta ajustada à largura, com o termo à vista. */
    girar() {
      const l = App.estado.lista;
      const a = atual();
      const p = a && paginas.get(chaveDe(a));
      if (!p || p.status !== "ok") return;
      l.giros = l.giros || {};
      l.giros[a.caminho] = (giroDe(a) + 90) % 360;
      l.zoom = l.zoomAmpliada = "ajustar";
      App.vistas.redesenhar();
    },

    ajustarLargura(vista) {
      const l = App.estado.lista;
      if (!l) return;
      l[chaveZoom(vista)] = "ajustar";
      App.vistas.ajustar();
      App.vistas.centrar(vista);
      pedir(ESPERA_DO_ZOOM);
    },

    /* Põe o termo destacado no meio da vista; sem destaque, a página começa no topo. */
    centrar(vista) {
      const caixa = caixaDe(vista);
      if (!caixa) return;
      const marca = caixa.querySelector(".destaque");
      caixa.scrollTop = 0;
      caixa.scrollLeft = 0;
      if (!marca) return;
      const c = caixa.getBoundingClientRect();
      const m = marca.getBoundingClientRect();
      caixa.scrollLeft += m.left + m.width / 2 - (c.left + caixa.clientLeft + caixa.clientWidth / 2);
      caixa.scrollTop += m.top + m.height / 2 - (c.top + caixa.clientTop + caixa.clientHeight / 2);
    },
  };
})();
