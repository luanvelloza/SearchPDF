/*
 * O que cada clique e cada tecla faz. As ações recebem o elemento clicado (com os data-*).
 */
(function () {
  "use strict";

  const App = window.App;
  const D = App.D;
  const A = App.acoes;
  const esc = App.esc;

  /* ---------- Campos da tela Procurar ---------- */

  A.campo = function (el, ev) {
    const e = App.estado;
    const campo = el.dataset.campo;
    const valor = el.type === "checkbox" ? el.checked : el.value;
    e.form[campo] = valor;
    if (e.erros[campo]) {
      delete e.erros[campo];
      if (ev.type === "change" || el.type === "checkbox" || el.type === "radio") App.render();
      else {
        const caixa = el.closest(".campo");
        if (caixa) {
          caixa.classList.remove("com-erro");
          const msg = caixa.querySelector(".mensagem-erro");
          if (msg) msg.remove();
        }
      }
    }
    if (campo === "termo" || campo === "pasta") {
      if (ev.type === "input") abrirSugestoes(campo, valor);
      return;
    }
    if (el.type === "checkbox" || el.type === "radio" || el.tagName === "SELECT") App.render();
  };

  function abrirSugestoes(campo, valor) {
    const e = App.estado;
    const fonte = campo === "termo" ? (e.prefs.lembrarTermos ? e.historico.termos : []) : e.historico.pastas;
    const v = D.normalizar(valor);
    const itens = fonte.filter((t) => !v || D.normalizar(t).includes(v)).filter((t) => D.normalizar(t) !== v).slice(0, 10);
    e.sugestao = itens.length ? { campo, itens, indice: -1 } : null;
    App.telas.sugestoes();
  }

  function fecharSugestoes() {
    if (!App.estado.sugestao) return;
    App.estado.sugestao = null;
    App.telas.sugestoes();
  }

  A.ultimasPastas = function () {
    const e = App.estado;
    if (e.sugestao && e.sugestao.campo === "pasta") return fecharSugestoes();
    e.sugestao = { campo: "pasta", itens: e.historico.pastas.slice(), indice: -1 };
    App.telas.sugestoes();
  };

  A.escolherSugestao = function (el) {
    const e = App.estado;
    const s = e.sugestao;
    const item = s && s.itens[Number(el.dataset.i)];
    if (!item) return;
    if (s.campo === "pasta" && !App.pastaExiste(item)) return;
    // O campo recebe o valor antes de ser redesenhado: ao sair do foco, o navegador manda um
    // "change" com o valor que estiver nele.
    const entrada = document.getElementById(s.campo);
    if (entrada) entrada.value = item;
    e.form[s.campo] = item;
    delete e.erros[s.campo];
    e.sugestao = null;
    App.focar = s.campo;
    App.render();
  };

  document.addEventListener("click", (ev) => {
    if (!App.estado.sugestao) return;
    if (ev.target.closest(".ancora")) return;
    fecharSugestoes();
  });

  A.maisOpcoes = function () {
    App.estado.maisOpcoes = !App.estado.maisOpcoes;
    App.focar = "btn-mais";
    App.render();
  };

  /* ---------- Validação e começo ---------- */

  function validar() {
    const e = App.estado;
    const f = e.form;
    const erros = {};
    if (!f.termo.trim()) erros.termo = "Digite o que procurar: um nome, CPF ou matrícula.";
    else if (f.modo === "regex") {
      try { new RegExp(f.termo); } catch (err) {
        erros.termo = "A expressão regular tem um erro. Confira, ou escolha a comparação tolerante em Mais opções.";
      }
    }
    if (!f.pasta.trim()) erros.pasta = "Escolha a pasta onde estão os PDFs.";
    else if (!App.pastaExiste(f.pasta)) {
      erros.pasta = "Esta pasta não existe ou não está acessível: <span class=\"mono\">" + esc(f.pasta) + "</span>. Confira o caminho ou use “Escolher…”.";
    }
    if (!f.destino.trim()) erros.destino = "Escolha onde salvar o resultado.";
    else if (f.pasta.trim() && !erros.pasta && App.dentroDe(f.destino, f.pasta)) {
      erros.destino = "<b>Esta pasta fica dentro da pasta dos PDFs.</b> O SearchPDF nunca grava onde estão os originais. " +
        "Escolha outra pasta, por exemplo a Área de Trabalho.";
    }
    if (f.aproximada && f.modo === "tolerante") {
      const n = Number(f.limiar);
      if (!/^\d+$/.test(String(f.limiar).trim()) || n < 0 || n > 100) erros.limiar = "Use um número de 0 a 100.";
      else f.limiar = n;
    }
    e.erros = erros;
    if (erros.limiar) e.maisOpcoes = true;
    const primeiro = ["termo", "pasta", "destino", "limiar"].find((c) => erros[c]);
    if (primeiro) {
      App.focar = primeiro;
      App.render();
      return false;
    }
    return true;
  }

  function lembrar() {
    const e = App.estado;
    const f = e.form;
    const add = (lista, v) => {
      const i = lista.findIndex((x) => D.normalizar(x) === D.normalizar(v));
      if (i >= 0) lista.splice(i, 1);
      lista.unshift(v);
      lista.length = Math.min(lista.length, 10);
    };
    if (e.prefs.lembrarTermos) add(e.historico.termos, f.termo.trim());
    add(e.historico.pastas, f.pasta.trim());
  }

  A.extrair = function () {
    fecharSugestoes();
    if (!validar()) return;
    lembrar();
    App.sim.buscar("extrair");
  };

  A.revisar = function () {
    fecharSugestoes();
    if (!validar()) return;
    lembrar();
    App.sim.buscar("revisar");
  };

  A.parar = function () {
    App.sim.pedirParada();
  };

  /* ---------- Escolher pasta e arquivo (no aplicativo: as caixas do Windows) ---------- */

  A.escolherPasta = function (el) {
    const alvo = el.dataset.alvo;
    const e = App.estado;
    const atual = alvo === "escaneadas" ? e.escaneadas.pasta : e.form[alvo];
    const opcoes = D.pastasExistentes;
    const sel = opcoes.find((p) => App.mesmaPasta(p, atual || "")) || opcoes[0];
    App.abrirDialogo({
      icone: "pasta",
      titulo: alvo === "destino" ? "Onde salvar o resultado" : "Escolher a pasta dos PDFs",
      corpo: '<p class="dica">No aplicativo, aqui abre a caixa de pastas do Windows, começando em ' + esc(atual || "Documentos") + ".</p>" +
        '<div class="lista-escolha" role="radiogroup">' + opcoes.map((p, i) =>
          '<label class="marcar"><input type="radio" name="escolha-pasta" value="' + esc(p) + '" id="escolha-' + i + '"' +
          (p === sel ? " checked" : "") + '><span class="mono">' + esc(p) + "</span></label>").join("") + "</div>",
      foco: "escolha-" + opcoes.indexOf(sel),
      botoes: [
        { rotulo: "Cancelar", aoClicar: fechar },
        { rotulo: "Selecionar pasta", primario: true, padrao: true, aoClicar: escolher },
      ],
      aoEsc: fechar,
    });
    function fechar() {
      App.fecharDialogo();
      App.focar = el.id;
      App.render();
    }
    function escolher() {
      const marcada = document.querySelector('input[name="escolha-pasta"]:checked');
      App.fecharDialogo();
      if (marcada) {
        if (alvo === "escaneadas") {
          e.escaneadas.pasta = marcada.value;
          A.calcularEstimativa();
        } else {
          e.form[alvo] = marcada.value;
          delete e.erros[alvo];
        }
      }
      App.focar = el.id;
      App.render();
    }
  };

  A.abrirLista = function (el) {
    const e = App.estado;
    App.abrirDialogo({
      icone: "documento",
      titulo: "Abrir uma lista salva",
      corpo: '<p class="dica">No aplicativo, aqui abre a caixa de arquivos do Windows (arquivos .csv).</p>' +
        '<div class="lista-escolha" role="radiogroup">' + e.listasSalvas.map((n, i) =>
          '<label class="marcar"><input type="radio" name="escolha-lista" value="' + esc(n) + '" id="lista-' + i + '"' +
          (i === 0 ? " checked" : "") + '><span class="mono">' + esc(D.DOCUMENTOS + "\\" + n) + "</span></label>").join("") + "</div>" +
        '<p class="pequeno muted">As páginas da lista são conferidas agora, antes de extrair: o que não confere mais é avisado e fica de fora.</p>',
      foco: "lista-0",
      botoes: [
        { rotulo: "Cancelar", aoClicar: fechar },
        { rotulo: "Abrir e conferir", primario: true, padrao: true, aoClicar: abrir },
      ],
      aoEsc: fechar,
    });
    function fechar() {
      App.fecharDialogo();
      App.focar = el && el.id;
      App.render();
    }
    function abrir() {
      const marcada = document.querySelector('input[name="escolha-lista"]:checked');
      App.fecharDialogo();
      const lista = D.listaDoExcel();
      if (marcada) lista.nome = marcada.value;
      App.estado.ultimaBusca = null;
      App.sim.conferir(lista);
    }
  };

  /* ---------- Resumo ---------- */

  A.abrirPastaResultado = () => App.mensagem("No aplicativo, abre a pasta do resultado no Explorador de Arquivos.");
  A.abrirRelatorio = () => App.mensagem("No aplicativo, abre o relatorio.csv no Excel.");
  A.verDetalhesErro = () => App.mensagem("No aplicativo, abre o arquivo com o detalhe técnico do erro.");
  A.verTodosNaoVerificados = function () {
    App.estado.resumoVerTodos = true;
    App.render();
  };

  A.novaBusca = function () {
    const e = App.estado;
    e.resultado = null;
    e.lista = null;
    App.focar = "termo";
    App.irPara("procurar", "procurar");
    const t = document.getElementById("termo");
    if (t) t.select();
  };

  A.deNovoComOcr = function () {
    App.estado.form = Object.assign({}, App.estado.resultado.form, { ocr: true });
    App.sim.buscar("extrair");
  };

  A.deNovoComSubpastas = function () {
    App.estado.form = Object.assign({}, App.estado.resultado.form, { subpastas: true });
    App.sim.buscar("extrair");
  };

  A.verPaginas = function (el) {
    const r = App.estado.resultado;
    A.mostrarLista({ modo: "ver", termo: r.form.termo, itens: r.encontradas, filtro: el.dataset.filtro });
  };

  A.voltarResumo = function () {
    App.estado.lista = null;
    App.focar = "btn-abrir-pasta";
    App.irPara("resumo", "procurar");
  };

  A.listaParcial = function () {
    const r = App.estado.resultado;
    A.mostrarLista({ modo: "revisar", termo: r.form.termo, itens: r.encontradas });
  };

  /* ---------- Lista ---------- */

  A.mostrarLista = function (opcoes) {
    const e = App.estado;
    const itens = opcoes.itens.map((a) => Object.assign({}, a, { marcada: true }));
    const filtro = opcoes.filtro === "aprox" ? "aprox" : "todas";
    const visiveis = itens.map((a, i) => ({ a, i })).filter((x) => filtro !== "aprox" || x.a.tipo === "aprox");
    e.lista = Object.assign({
      filtro, atual: visiveis.length ? visiveis[0].i : 0, salva: false,
      zoom: "ajustar", zoomAmpliada: "ajustar", ampliada: false, centrar: true,
    }, opcoes, { itens, filtro });
    e.tela = "lista";
    e.aba = "procurar";
    App.focar = "lista-tabela";
    App.render();
  };

  function irParaLinha(i) {
    const l = App.estado.lista;
    l.atual = i;
    l.centrar = true;
    if (!l.ampliada) App.focar = "lista-tabela";
    App.render();
    const linha = document.getElementById("linha-" + i);
    if (linha) linha.scrollIntoView({ block: "nearest" });
    // Na página ampliada o foco fica nela; se o botão usado ficou desligado (fim da lista), vai para a página.
    if (l.ampliada && (!document.activeElement || document.activeElement === document.body)) {
      document.getElementById("vista-ampliada").focus();
    }
  }

  A.linha = (el) => irParaLinha(Number(el.dataset.i));

  A.marcarLinha = function (el) {
    const l = App.estado.lista;
    const i = Number(el.dataset.i);
    l.itens[i].marcada = !l.itens[i].marcada;
    l.atual = i;
    App.focar = l.ampliada ? "amp-marcar" : "lista-tabela";
    App.render();
  };

  A.filtro = function (el) {
    const l = App.estado.lista;
    l.filtro = el.dataset.filtro;
    const vis = App.telas.itensVisiveis(l);
    if (!vis.some((x) => x.i === l.atual) && vis.length) l.atual = vis[0].i;
    App.focar = el.id;
    App.render();
  };

  A.marcarTodas = function (el) {
    App.estado.lista.itens.forEach((a) => { a.marcada = true; });
    App.focar = el.id;
    App.render();
  };
  A.desmarcarTodas = function (el) {
    App.estado.lista.itens.forEach((a) => { a.marcada = false; });
    App.focar = el.id;
    App.render();
  };
  A.desmarcarAprox = function (el) {
    App.estado.lista.itens.forEach((a) => { if (a.tipo === "aprox") a.marcada = false; });
    App.focar = el.id;
    App.render();
  };

  function andarNaPrevia(passo) {
    const l = App.estado.lista;
    const vis = App.telas.itensVisiveis(l).map((x) => x.i);
    const pos = vis.indexOf(l.atual);
    const novo = vis[Math.max(0, Math.min(vis.length - 1, pos + passo))];
    if (novo != null) irParaLinha(novo);
  }
  A.previaAnterior = () => andarNaPrevia(-1);
  A.previaProxima = () => andarNaPrevia(1);

  /* ---------- Zoom e página ampliada ---------- */

  A.zoom = (el) => App.vistas.mudar(el.dataset.vista, Number(el.dataset.passo));
  A.zoomAjustar = (el) => App.vistas.ajustarLargura(el.dataset.vista);

  A.ampliar = function () {
    const l = App.estado.lista;
    if (!l || !l.itens[l.atual] || l.ampliada) return;
    const ativo = document.activeElement && document.activeElement.id;
    l.ampliarDe = ativo || "lista-tabela";
    l.ampliada = true;
    l.centrar = true;
    App.focar = "vista-ampliada";
    App.render();
  };

  A.fecharAmpliada = function () {
    const l = App.estado.lista;
    if (!l || !l.ampliada) return;
    l.ampliada = false;
    l.centrar = true;
    App.focar = l.ampliarDe || "lista-tabela";
    App.render();
  };

  /* Teclas da página: + e − mudam o zoom, 0 ajusta à largura (com ou sem Ctrl). */
  function teclaDeZoom(ev, vista) {
    if (ev.altKey) return false;
    if (ev.key === "+" || ev.key === "=") App.vistas.mudar(vista, 1);
    else if (ev.key === "-" || ev.key === "_") App.vistas.mudar(vista, -1);
    else if (ev.key === "0") App.vistas.ajustarLargura(vista);
    else return false;
    ev.preventDefault();
    return true;
  }

  function teclaAmpliada(ev) {
    const alvo = ev.target;
    if (ev.key === "Escape") {
      ev.preventDefault();
      A.fecharAmpliada();
      return;
    }
    if (ev.key === "Tab") {
      // O foco circula só dentro da página ampliada.
      const caixa = document.querySelector(".visualizador");
      const itens = Array.from(caixa.querySelectorAll("button:not([disabled]), input, [tabindex='0']"));
      const pos = itens.indexOf(alvo);
      const novo = ev.shiftKey ? (pos <= 0 ? itens.length - 1 : pos - 1) : (pos === itens.length - 1 ? 0 : pos + 1);
      ev.preventDefault();
      itens[novo].focus();
      return;
    }
    if (alvo.tagName === "INPUT" || (alvo.tagName === "BUTTON" && (ev.key === "Enter" || ev.key === " "))) return;
    if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
      ev.preventDefault();
      andarNaPrevia(ev.key === "ArrowRight" ? 1 : -1);
      return;
    }
    teclaDeZoom(ev, "ampliada");
  }

  A.abrirPdf = function () {
    const l = App.estado.lista;
    const a = l.itens[l.atual];
    App.mensagem("No aplicativo, abre " + esc(App.nomeArquivo(a.arquivo)) + " no leitor de PDF.");
  };

  A.extrairMarcadas = function (el) {
    const e = App.estado;
    const l = e.lista;
    const marcadas = l.itens.filter((a) => a.marcada);
    if (!marcadas.length) {
      App.mensagem("Marque ao menos uma página para extrair.");
      return;
    }
    const f = e.form;
    const base = e.ultimaBusca ? e.ultimaBusca.form : f;
    if (base.pasta && App.dentroDe(f.destino, base.pasta)) {
      App.mensagem("O destino fica dentro da pasta dos PDFs. Troque “Onde salvar o resultado” na tela Procurar.");
      return;
    }
    if (l.modo === "excel" && !e.ultimaBusca) {
      e.ultimaBusca = {
        form: Object.assign({}, f, { termo: l.termo, pasta: "(lista " + l.nome + ")", ocr: true }),
        pdfs: new Set(l.itens.map((a) => a.arquivo)).size, paginas: l.itens.length, semTexto: 0, arquivosSemTexto: 0,
        ocrLidas: 0, ocrCache: l.itens.filter((a) => a.ocr).length, naoVerificados: [], duracao: 6, encontradas: [],
      };
    }
    App.sim.gravar(marcadas.map((a) => Object.assign({}, a)), l.itens.length - marcadas.length);
  };

  A.salvarLista = function (el) {
    const e = App.estado;
    const l = e.lista;
    const marcadas = l.itens.filter((a) => a.marcada).length;
    if (!marcadas) return;
    const sugestao = "lista_" + D.normalizar(l.termo).split(" ")[0] + ".csv";
    abrirSalvar(sugestao, "");
    function abrirSalvar(nome, erro) {
      App.abrirDialogo({
        icone: "salvar",
        titulo: "Salvar a lista",
        corpo: '<p class="dica">No aplicativo, aqui abre a caixa “Salvar como” do Windows.</p>' +
          '<div class="campo' + (erro ? " com-erro" : "") + '"><label for="nome-lista">Nome do arquivo, em ' + esc(D.DOCUMENTOS) + "</label>" +
          '<input class="entrada mono" id="nome-lista" value="' + esc(nome) + '">' + App.erro(erro, "erro-nome-lista") + "</div>" +
          '<p class="pequeno muted">Só as ' + App.plural(marcadas, "página marcada", "páginas marcadas") +
          ", no formato do <span class=\"mono\">spdf find --csv</span>. Abre no Excel; depois dá para abrir de novo aqui.</p>",
        foco: "nome-lista",
        botoes: [
          { rotulo: "Cancelar", aoClicar: () => { App.fecharDialogo(); App.focar = el.id; App.render(); } },
          { rotulo: "Salvar", primario: true, padrao: true, aoClicar: salvar },
        ],
        aoEsc: () => { App.fecharDialogo(); App.focar = el.id; App.render(); },
      });
    }
    function salvar() {
      let nome = (document.getElementById("nome-lista").value || "").trim();
      if (!nome) return abrirSalvar(nome, "Digite um nome para o arquivo.");
      if (!/\.csv$/i.test(nome)) nome += ".csv";
      if (e.listasSalvas.some((n) => n.toLowerCase() === nome.toLowerCase())) {
        return abrirSalvar(nome, "Já existe um arquivo com esse nome. O SearchPDF nunca grava por cima: escolha outro nome.");
      }
      e.listasSalvas.push(nome);
      l.salva = true;
      App.fecharDialogo();
      App.focar = el.id;
      App.mensagem("Lista salva: " + esc(D.DOCUMENTOS + "\\" + nome) + " (" + App.plural(marcadas, "página", "páginas") + ").");
    }
  };

  A.fecharLista = function (el) {
    const e = App.estado;
    const l = e.lista;
    const sair = () => {
      App.fecharDialogo();
      e.lista = null;
      App.focar = "termo";
      App.irPara("procurar", "procurar");
    };
    if (l.salva) return sair();
    App.abrirDialogo({
      icone: "aviso",
      tom: "aviso",
      titulo: "Fechar a lista sem extrair?",
      corpo: "<p>As páginas marcadas não foram extraídas nem salvas. Para voltar a elas, será preciso procurar de novo.</p>",
      botoes: [
        { rotulo: "Fechar a lista", aoClicar: sair },
        { rotulo: "Continuar na lista", primario: true, padrao: true, aoClicar: () => { App.fecharDialogo(); App.focar = el.id; App.render(); } },
      ],
      aoEsc: () => { App.fecharDialogo(); App.focar = el.id; App.render(); },
    });
  };

  /* ---------- Páginas escaneadas ---------- */

  A.calcularEstimativa = function () {
    const s = App.estado.escaneadas;
    s.estimativa = "calculando";
    App.render();
    clearTimeout(A._estimativa);
    A._estimativa = setTimeout(() => {
      const pasta = s.pasta;
      if (App.mesmaPasta(pasta, D.DOCUMENTOS) || App.mesmaPasta(pasta, D.DESTINO_PADRAO) || /Desktop|Downloads/i.test(pasta)) {
        s.estimativa = { tipo: "nenhuma" };
      } else if (App.sim.pastaPreparada(pasta)) {
        const total = D.arquivosDaPasta().filter((a) => a.tipo === "ponto").reduce((n, a) => n + a.paginas, 0);
        s.estimativa = { tipo: "pronta", total };
      } else if (!App.pastaExiste(pasta)) {
        s.estimativa = null;
      } else {
        const total = D.arquivosDaPasta().filter((a) => a.tipo === "ponto").reduce((n, a) => n + a.paginas, 0);
        const prontas = Math.min(total, s.lidasAntes);
        const faltam = total - prontas;
        s.estimativa = { tipo: "estimativa", faltam, prontas, minutos: Math.max(1, Math.round(faltam * 2.2 / 60)) };
      }
      if (App.estado.tela === "escaneadas") App.render();
    }, 900);
  };

  A.local = function (el, ev) {
    const s = App.estado.escaneadas;
    if (el.dataset.local === "pastaEscaneadas") {
      s.pasta = el.value;
      if (ev.type === "change") A.calcularEstimativa();
    } else if (el.dataset.local === "subpastasEscaneadas") {
      s.subpastas = el.checked;
    }
  };

  A.preparar = function () {
    const s = App.estado.escaneadas;
    const est = s.estimativa;
    if (!est) return;
    const faltam = est.tipo === "parada" ? est.faltavam - est.lidas : est.faltam;
    App.sim.preparar(s.pasta, { faltam, prontas: est.prontas || 0 });
  };

  A.agoraNao = function () {
    const s = App.estado.escaneadas;
    s.estimativa = Object.assign({}, s.estimativa, { adiado: true });
    App.focar = "btn-preparar";
    App.render();
  };

  A.apagarCache = function (el) {
    const s = App.estado.escaneadas;
    App.abrirDialogo({
      icone: "lixeira",
      tom: "aviso",
      titulo: "Apagar o texto já lido?",
      corpo: '<div class="lista-escolha" role="radiogroup">' +
        '<label class="marcar"><input type="radio" name="motor-apagar" id="apagar-windows" checked><span>Windows · ' + Math.round(s.cacheMb) + " MB</span></label>" +
        '<label class="marcar"><input type="radio" name="motor-apagar" disabled><span>RapidOCR · não instalado</span></label>' +
        '<label class="marcar"><input type="radio" name="motor-apagar" id="apagar-todos"><span>Todos os motores</span></label></div>' +
        "<p>As páginas escaneadas vão precisar ser lidas de novo na próxima busca que as incluir.</p>",
      foco: "apagar-windows",
      botoes: [
        { rotulo: "Cancelar", aoClicar: () => { App.fecharDialogo(); App.focar = el.id; App.render(); } },
        { rotulo: "Apagar", primario: true, padrao: false, aoClicar: apagar },
      ],
      aoEsc: () => { App.fecharDialogo(); App.focar = el.id; App.render(); },
    });
    function apagar() {
      const mb = Math.round(s.cacheMb);
      s.cacheMb = 0;
      s.lidasAntes = 0;
      s.preparadas.clear();
      App.fecharDialogo();
      A.calcularEstimativa();
      App.mensagem("Texto apagado: " + mb + " MB liberados.");
    }
  };

  /* ---------- Preferências ---------- */

  const LIMITES = { limiar: [0, 100], dpi: [72, 600], minChars: [0, 100000] };

  A.pref = function (el, ev) {
    const e = App.estado;
    const chave = el.dataset.pref;
    e.prefRascunho = e.prefRascunho || {};
    let valor = el.type === "checkbox" ? el.checked : el.value;
    if (LIMITES[chave]) {
      if (ev.type === "input") return;
      const [min, max] = LIMITES[chave];
      const n = Number(String(valor).trim());
      if (!/^\d+$/.test(String(valor).trim()) || n < min || n > max) {
        e.prefErros[chave] = chave === "dpi" ? "Use um número de 72 a 600. O valor anterior continua valendo."
          : chave === "limiar" ? "Use um número de 0 a 100. O valor anterior continua valendo."
            : "Use um número inteiro, 0 ou mais. O valor anterior continua valendo.";
        e.prefRascunho[chave] = valor;
        App.focar = el.id;
        App.render();
        return;
      }
      valor = n;
    }
    delete e.prefErros[chave];
    e.prefs[chave] = valor;
    aplicarNoForm(chave, valor);
    App.focar = el.id;
    App.render();
  };

  function aplicarNoForm(chave, valor) {
    const f = App.estado.form;
    if (chave in f && ["ocr", "aproximada", "limiar", "motor", "rotate"].includes(chave)) f[chave] = valor;
  }

  A.voltarPadrao = function (el) {
    const e = App.estado;
    const chave = el.dataset.chave;
    e.prefs[chave] = App.PREFS_PADRAO[chave];
    delete e.prefErros[chave];
    aplicarNoForm(chave, e.prefs[chave]);
    if (chave === "tema") {
      App.aplicarTema();
      App.painel.render();
    }
    App.focar = "pref-" + chave;
    App.render();
  };

  A.apagarHistorico = function (el) {
    const e = App.estado;
    App.abrirDialogo({
      icone: "lixeira",
      tom: "aviso",
      titulo: "Apagar o histórico?",
      corpo: "<p>As últimas pastas e os últimos termos procurados deixam de ser sugeridos. Os resultados já gravados não mudam.</p>",
      botoes: [
        { rotulo: "Cancelar", padrao: true, aoClicar: () => { App.fecharDialogo(); App.render(); } },
        { rotulo: "Apagar histórico", primario: true, aoClicar: () => {
          e.historico.termos = [];
          e.historico.pastas = [];
          e.sugestao = null;
          App.fecharDialogo();
          App.mensagem("Histórico apagado.");
        } },
      ],
      aoEsc: () => { App.fecharDialogo(); App.render(); },
    });
  };

  A.apagarRegistros = function () {
    const r = App.estado.registros;
    const kb = r.kb;
    r.kb = 0;
    r.erros = 0;
    r.logs = 0;
    App.mensagem("Registros apagados: " + kb + " KB liberados.");
  };

  A.tema = function (el) {
    App.estado.prefs.tema = el.dataset.valor;
    App.aplicarTema();
    App.focar = el.id;
    App.render();
    App.painel.render();
  };

  /* ---------- Ajuda (?) ---------- */

  A.ajuda = function (el) {
    const e = App.estado;
    e.ajuda = e.ajuda === el.dataset.ajuda ? null : el.dataset.ajuda;
    App.focar = el.id;
    App.render();
  };

  function fecharAjuda(focarBotao) {
    const e = App.estado;
    if (!e.ajuda) return;
    const id = e.ajuda;
    e.ajuda = null;
    if (focarBotao) App.focar = "ajuda-" + id;
    App.render();
  }

  document.addEventListener("click", (ev) => {
    if (App.estado.ajuda && !ev.target.closest(".ajuda-ancora")) fecharAjuda(false);
  });

  /* ---------- Abas, diálogo, janela ---------- */

  A.aba = function (el) {
    const e = App.estado;
    const aba = el.dataset.aba;
    if (e.execucao) return;
    e.ajuda = null;
    e.aba = aba;
    if (aba === "procurar") {
      e.tela = e.lista ? "lista" : e.resultado ? "resumo" : "procurar";
    } else {
      e.tela = aba;
      if (aba === "escaneadas" && !e.escaneadas.estimativa) A.calcularEstimativa();
    }
    App.focar = el.id;
    App.render();
  };

  A.dialogo = function (el) {
    const d = App.estado.dialogo;
    const b = d && d.botoes[Number(el.dataset.i)];
    if (b && b.aoClicar) b.aoClicar();
  };

  A.fecharJanela = function () {
    const e = App.estado;
    if (e.fechada) return;
    if (!e.execucao) {
      e.fechada = true;
      App.render();
      return;
    }
    const x = e.execucao;
    const pausadaAntes = x.pausada;
    App.abrirDialogo({
      icone: "aviso",
      tom: "aviso",
      titulo: x.tipo === "preparar" ? "A pasta está sendo preparada" : "Uma busca está em andamento",
      corpo: "<p>" + (x.tipo === "extrair" ? "Parar a busca e fechar o SearchPDF? O que já terminou fica gravado em <span class=\"mono\">" +
        esc(x.form.destino) + "</span>." : x.tipo === "preparar" ? "Parar e fechar o SearchPDF? O que já foi lido fica guardado." :
        "Parar e fechar o SearchPDF? Nada foi extraído ainda.") + "</p>",
      botoes: [
        { rotulo: "Continuar", padrao: true, aoClicar: () => { App.fecharDialogo(); x.pausada = pausadaAntes; App.render(); } },
        { rotulo: "Parar e fechar", primario: true, aoClicar: () => {
          App.fecharDialogo();
          App.sim.parar();
          e.execucao = null;
          e.fechada = true;
          App.render();
        } },
      ],
      aoEsc: () => { App.fecharDialogo(); x.pausada = pausadaAntes; App.render(); },
    });
  };

  A.reabrir = function () {
    const e = App.estado;
    e.fechada = false;
    e.tela = "procurar";
    e.aba = "procurar";
    e.resultado = null;
    e.lista = null;
    App.focar = "termo";
    App.render();
  };

  /* ---------- Teclado ---------- */

  A.teclaTela = function (ev) {
    const e = App.estado;
    const alvo = ev.target;

    if (e.ajuda && ev.key === "Escape") {
      ev.preventDefault();
      fecharAjuda(true);
      return;
    }

    if (e.tela === "lista" && e.lista && e.lista.ampliada) {
      teclaAmpliada(ev);
      return;
    }
    if (e.tela === "lista" && e.lista && (alvo.id === "lista-tabela" || alvo.id === "vista-previa")) {
      if (teclaDeZoom(ev, "previa")) return;
      if (ev.key === "Enter") {
        ev.preventDefault();
        A.ampliar();
        return;
      }
    }

    if (e.tela === "procurar" && (alvo.id === "termo" || alvo.id === "pasta")) {
      const s = e.sugestao;
      if (s && s.campo === alvo.id) {
        if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
          ev.preventDefault();
          const n = s.itens.length;
          s.indice = ev.key === "ArrowDown" ? (s.indice + 1) % n : (s.indice - 1 + n) % n;
          App.telas.sugestoes();
          return;
        }
        if (ev.key === "Enter" && s.indice >= 0) {
          ev.preventDefault();
          A.escolherSugestao({ dataset: { i: s.indice } });
          return;
        }
        if (ev.key === "Escape") {
          ev.preventDefault();
          fecharSugestoes();
          return;
        }
      } else if (ev.key === "ArrowDown" && alvo.id === "termo") {
        ev.preventDefault();
        abrirSugestoes("termo", alvo.value);
        return;
      }
    }

    if (e.tela === "procurar" && ev.key === "Enter" && alvo.classList.contains("entrada") && alvo.tagName === "INPUT") {
      ev.preventDefault();
      A.extrair();
      return;
    }

    if (e.tela === "lista" && alvo.id === "lista-tabela") {
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        andarNaPrevia(ev.key === "ArrowDown" ? 1 : -1);
      } else if (ev.key === " " && e.lista.modo !== "ver") {
        ev.preventDefault();
        A.marcarLinha({ dataset: { i: e.lista.atual } });
      } else if (ev.key === "Home" || ev.key === "End") {
        ev.preventDefault();
        const vis = App.telas.itensVisiveis(e.lista).map((x) => x.i);
        irParaLinha(ev.key === "Home" ? vis[0] : vis[vis.length - 1]);
      }
    }
  };
})();
