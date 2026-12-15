/*
 * O que cada clique e cada tecla faz. As ações recebem o elemento clicado (com os data-*).
 */
(function () {
  "use strict";

  const App = window.App;
  const D = App.D;
  const A = App.acoes;
  const esc = App.esc;
  const X = window.Textos;
  const Ponte = window.Ponte;

  /* ---------- Campos da tela Procurar ---------- */

  /* Os campos do formulário na ponte (contracts/bridge.md §3) e na tela. */
  const CAMPO_DA_PONTE = { term: "termo", input_dir: "pasta", output_dir: "destino",
    fuzzy_threshold: "limiar", ocr: "ocr", ocr_engine: "ocr" };
  const CONFERIDOS = ["termo", "pasta", "destino", "limiar", "ocr"];
  const MODOS = { tolerante: "normalized", exata: "exact", regex: "regex" };

  function paraPonte(f) {
    return {
      term: f.termo, input_dir: f.pasta, output_dir: f.destino, mode: MODOS[f.modo],
      ocr: !!f.ocr, ocr_engine: f.motor, ocr_rotate: f.rotate,
      fuzzy: !!f.aproximada, fuzzy_threshold: f.limiar,
      recursive: !!f.subpastas, download_cloud: !!f.nuvem, include: f.incluir, exclude: f.excluir,
      write_report: !!f.relatorio, per_page: !!f.porPagina,
    };
  }

  /* Mostra ou tira o erro de um campo sem redesenhar a tela: o foco e o clique em curso ficam. */
  function pintarErro(campo, texto) {
    const e = App.estado;
    if (texto) e.erros[campo] = texto;
    else delete e.erros[campo];
    const lugar = document.getElementById("lugar-erro-" + campo);
    const entrada = document.getElementById(campo);
    if (!lugar || !entrada) return;
    lugar.innerHTML = App.erroHtml(texto, "erro-" + campo);
    const caixa = entrada.closest(".campo-ocr, .sub-opcao, .campo");
    if (caixa) caixa.classList.toggle("com-erro", !!texto);
    if (texto) {
      entrada.setAttribute("aria-invalid", "true");
      entrada.setAttribute("aria-describedby", "erro-" + campo);
    } else {
      entrada.removeAttribute("aria-invalid");
      entrada.removeAttribute("aria-describedby");
    }
  }

  A.campo = function (el, ev) {
    const e = App.estado;
    const campo = el.dataset.campo;
    const valor = el.type === "checkbox" ? el.checked : el.value;
    if (el.type === "radio" && !el.checked) return;
    e.form[campo] = valor;
    if (e.erros[campo] && ev.type === "input") pintarErro(campo, "");
    if (SUGERIDOS[campo]) {
      if (ev.type === "input") abrirSugestoes(campo, valor);
      return;
    }
    if (el.type === "checkbox" || el.type === "radio" || el.tagName === "SELECT") {
      if (campo === "modo" && e.erros.termo) delete e.erros.termo;
      if (campo === "aproximada" || campo === "modo") delete e.erros.limiar;
      if (campo === "motor") delete e.erros.ocr;
      App.render();
      if (campo === "ocr" || campo === "motor") conferirCampo("ocr");
    }
  };

  /*
   * Confere um campo ao sair dele (FR-007), pela mesma conferência da busca. Só o erro deste
   * campo aparece: os outros recebem um valor que não barra a conferência, para um campo ainda
   * vazio não esconder o erro deste. Campo vazio só é apontado ao extrair.
   */
  async function conferirCampo(campo) {
    const e = App.estado;
    if (e.tela !== "procurar" || !CONFERIDOS.includes(campo)) return;
    const valor = e.form[campo];
    if (campo === "ocr") return conferirMotor();
    if (!String(valor).trim()) return pintarErro(campo, "");
    const form = paraPonte(e.form);
    if (campo !== "termo") Object.assign(form, { term: "termo", mode: "normalized" });
    if (!form.input_dir.trim()) form.input_dir = "pasta ainda não escolhida";
    if (!form.output_dir.trim()) form.output_dir = "destino ainda não escolhido";
    if (campo !== "limiar") form.fuzzy = false;
    form.ocr = false;
    const r = await Ponte.chamar("validate", form);
    // A pessoa já mudou o campo ou a tela: esta resposta não vale mais.
    if (App.estado !== e || e.tela !== "procurar" || e.form[campo] !== valor) return;
    const erro = r.error && CAMPO_DA_PONTE[r.error.field] === campo ? esc(X.erro(r.error)) : "";
    pintarErro(campo, erro);
  }

  /* O motor escolhido está pronto? Vem do options(), e vale antes de escolher as pastas
     (Princípio IV); o começo da busca confere de novo. */
  function conferirMotor() {
    const e = App.estado;
    const pronto = e.motores.some((m) => m.name === e.form.motor && m.ready);
    const falta = e.form.ocr && e.opcoesLidas && !pronto;
    pintarErro("ocr", falta ? esc(X.erro({ code: "engine_missing",
      params: { engine: e.form.motor } })) : "");
  }

  document.addEventListener("focusout", (ev) => {
    const caixa = ev.target.closest && ev.target.closest(".ancora");
    if (caixa && ev.relatedTarget && !caixa.contains(ev.relatedTarget)) fecharSugestoes();
    const campo = ev.target.dataset && ev.target.dataset.campo;
    if (campo && campo !== "ocr" && ev.target.isConnected) conferirCampo(campo);
  });

  /* Os campos com sugestões do histórico (FR-025), e de onde elas vêm. */
  const SUGERIDOS = {
    termo: (e) => (e.prefs.lembrarTermos ? e.historico.termos : []),
    pasta: (e) => e.historico.pastas,
    destino: (e) => e.historico.destinos,
  };

  function abrirSugestoes(campo, valor) {
    const e = App.estado;
    const v = D.normalizar(valor);
    const itens = SUGERIDOS[campo](e).filter((t) => !v || D.normalizar(t).includes(v))
      .filter((t) => D.normalizar(t) !== v).slice(0, 10);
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
    const entrada = document.getElementById("pasta");
    if (entrada) entrada.focus(); // as setas andam nas sugestões a partir do campo
  };

  A.escolherSugestao = function (el) {
    const e = App.estado;
    const s = e.sugestao;
    const item = s && s.itens[Number(el.dataset.i)];
    if (!item) return;
    if (s.campo !== "termo" && !App.pastaExiste(item)) return;
    e.sugestao = null;
    App.telas.sugestoes();
    porNoCampo(s.campo, item);
  };

  /* Um valor que não foi digitado (sugestão, caixa do Windows, pasta solta). */
  function porNoCampo(campo, valor) {
    const entrada = document.getElementById(campo);
    App.estado.form[campo] = valor;
    if (entrada) {
      entrada.value = valor;
      entrada.focus();
    }
    return conferirCampo(campo);
  }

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

  /* ---------- Soltar uma pasta na janela (FR-005) ---------- */

  function zonaDe(alvo) {
    const zona = alvo && alvo.closest && alvo.closest("[data-soltar]");
    return zona ? zona.dataset.soltar : null;
  }
  function marcarZona(campo) {
    document.querySelectorAll("[data-soltar]").forEach((z) => {
      z.classList.toggle("soltando", z.dataset.soltar === campo);
    });
  }

  document.addEventListener("dragover", (ev) => {
    ev.preventDefault(); // sem isto o navegador não aceita soltar
    const e = App.estado;
    e.soltarEm = zonaDe(ev.target) || "pasta";
    marcarZona(e.tela === "procurar" ? e.soltarEm : null);
  });
  document.addEventListener("dragleave", (ev) => { if (!ev.relatedTarget) marcarZona(null); });
  document.addEventListener("drop", (ev) => { ev.preventDefault(); marcarZona(null); });

  /* Chamado pelo Python com os caminhos do que foi solto ({"paths": [...]}). */
  A.soltar = function (dados) {
    const e = App.estado;
    const caminhos = (dados && dados.paths) || [];
    const campo = e.soltarEm || "pasta";
    e.soltarEm = null;
    if (e.tela !== "procurar" || e.execucao || e.dialogo) return;
    if (caminhos.length === 1) return porNoCampo(campo, caminhos[0]);
    App.mensagem(caminhos.length ? X.soltar.varias : X.soltar.nada);
  };

  /* ---------- Começar uma busca ---------- */

  /* Um erro da ponte: junto do campo, com o foco nele; sem campo, numa caixa. */
  function mostrarErro(erro) {
    const e = App.estado;
    const campo = CAMPO_DA_PONTE[erro.field];
    if (!campo) {
      App.render();
      return App.erroInesperado(erro);
    }
    e.tela = "procurar";
    e.aba = "procurar";
    e.erros = { [campo]: esc(X.erro(erro)) };
    if (campo === "limiar") e.maisOpcoes = true;
    App.focar = campo;
    App.render();
  }

  /* O histórico da tela acompanha o do Python, que grava quando a busca começa de verdade. */
  function lembrar(x) {
    const e = App.estado;
    const f = x.form;
    const busca = x.tipo === "extrair" || x.tipo === "revisar";
    const grava = x.tipo === "extrair" || x.tipo === "gravar";
    const por = (lista, v) => {
      D.pastasExistentes.push(v);
      const i = lista.findIndex((x) => x.toLowerCase() === v.toLowerCase());
      if (i >= 0) lista.splice(i, 1);
      lista.unshift(v);
      lista.length = Math.min(lista.length, 10);
    };
    if (busca && e.prefs.lembrarTermos) por(e.historico.termos, f.termo.trim());
    if (busca) por(e.historico.pastas, f.pasta.trim());
    if (grava) por(e.historico.destinos, f.destino.trim());
  }

  function novaExecucao(tipo, form, mais) {
    return Object.assign({ tipo, form: Object.assign({}, form), etapa: 0, total: 0, feitos: 0, parando: false,
      vias: [], encontradas: [], arquivosSemTexto: 0, relatorio: null, paginasLidas: 0, inicio: null }, mais);
  }

  /* Começa uma execução e a acompanha até o fim. Devolve o erro, se ela nem começou. */
  async function comecar(tipo, pedido, x) {
    const e = App.estado;
    if (e.execucao || e.comecando) return null;
    fecharSugestoes();
    e.comecando = true;
    const r = await Ponte.chamar("start_run", tipo, pedido);
    e.comecando = false;
    if (r.error) return r.error;
    x.runId = r.run_id;
    Object.assign(e, { execucao: x, erros: {}, dialogo: null, resumoVerTodos: {}, tela: "andamento", aba: "procurar" });
    App.focar = "btn-parar";
    App.render();
    Ponte.acompanhar(x.runId, (lote) => aoLote(x, lote)).then((fim) => {
      if (fim.error && e.execucao === x) naoTerminou(x, fim.error);
    });
    return null;
  }

  /* A execução acabou sem resultado: de volta à lista ou ao formulário, com o erro. */
  function naoTerminou(x, erro) {
    const e = App.estado;
    e.execucao = null;
    if (x.tipo === "gravar" && e.lista) {
      App.irPara("lista", "procurar");
      if (erro.field === "output_dir") return trocarDestino(erro);
      return App.erroInesperado(erro);
    }
    e.aba = "procurar";
    e.tela = "procurar";
    return mostrarErro(erro);
  }

  async function buscar(form, tipo) {
    const erro = await comecar(tipo === "revisar" ? "review" : "extract", { form: paraPonte(form) },
      novaExecucao(tipo, form));
    if (erro) mostrarErro(erro);
    else if (App.estado.execucao) App.estado.lista = null; // a lista de antes não vale mais
  }

  A.extrair = () => buscar(App.estado.form, "extrair");
  A.revisar = () => buscar(App.estado.form, "revisar");

  A.parar = function () {
    const x = App.estado.execucao;
    if (!x || x.parando) return;
    x.parando = true; // "Parando…" aparece na hora, antes da resposta do Python (SC-004)
    App.telas.atualizarAndamento(x);
    Ponte.chamar("stop", x.runId);
  };

  /* ---------- Os avisos da execução (012 contracts/events.md) ---------- */

  function aoLote(x, lote) {
    if (App.estado.execucao !== x) return;
    lote.messages.forEach((m) => { if (AVISOS[m.kind]) AVISOS[m.kind](x, m); });
    const e = App.estado;
    if (e.execucao === x && e.tela === "andamento") App.telas.atualizarAndamento(x);
  }

  function pagina(arquivo, m) {
    return { tipo: m.kind === "APPROXIMATE" ? "aprox" : "exato", arquivo: arquivo.relative_path, caminho: arquivo.path,
      pagina: m.page_number, sim: m.similarity, trecho: m.snippet, ocr: m.via_ocr };
  }

  const AVISOS = {
    run_started(x) { lembrar(x); },
    processing_started(x, m) {
      x.total = m.total;
      x.etapa = 1;
      x.inicio = Date.now();
    },
    page_progress(x, m) {
      let via = x.vias.find((v) => v.arquivo.caminho === m.relative_path);
      if (!via) {
        via = { ocr: true, arquivo: { caminho: m.relative_path, paginas: m.total }, pagina: 0 };
        x.vias.push(via);
      }
      x.paginasLidas += Math.max(0, m.done - via.pagina);
      via.pagina = m.done;
    },
    file_finished(x, m) {
      const r = m.result;
      x.feitos += 1;
      x.vias = x.vias.filter((v) => v.arquivo.caminho !== r.file.relative_path);
      if (r.pages_without_text) x.arquivosSemTexto += 1;
      r.matches.forEach((achada) => x.encontradas.push(pagina(r.file, achada)));
    },
    processing_finished(x) {
      x.etapa = 2;
      x.vias = [];
    },
    stopping(x) { x.parando = true; },
    question(x, m) { perguntarNuvem(m); },
    run_finished(x, m) { x.relatorio = m.report; },
    done(x, m) { terminar(x, m); },
    refused(x, m) { naoTerminou(x, m); },
    failed(x, m) { naoTerminou(x, { code: "unexpected", details_file: m.details_file }); },
  };

  /* "Baixar e verificar" é o padrão (Enter); Esc pula (FR-013). */
  function perguntarNuvem(m) {
    const q = m.question;
    const responder = (sim) => () => {
      App.fecharDialogo();
      App.focar = "btn-parar";
      App.render();
      Ponte.chamar("answer", m.question_id, sim);
    };
    App.abrirDialogo({
      icone: "info",
      titulo: X.perguntas.nuvemTitulo,
      corpo: "<p>" + X.formatar(X.perguntas.nuvemCorpo, { n: App.contar(q.count, X.palavras.pdf), tamanho: App.tamanho(q.bytes) }) +
        '</p><p class="pequeno muted">' + X.perguntas.nuvemDica + "</p>",
      botoes: [
        { rotulo: X.perguntas.pular, aoClicar: responder(false) },
        { rotulo: X.perguntas.baixar, primario: true, padrao: true, aoClicar: responder(true) },
      ],
      aoEsc: responder(false),
    });
  }

  /* O resumo sai do RunReport do run_finished (o mesmo do terminal). */
  function resultadoDe(x, fim) {
    const r = x.relatorio;
    const encontradas = r.matches.map((par) => pagina(par[0], par[1]));
    const tipo = r.interrupted ? "interrompida" : !r.files_found ? "semPdfs" : !encontradas.length ? "nada"
      : r.exports.length ? "extracao" : "naoGravou";
    if (x.tipo === "conferir") x.form.termo = fim.rule.term; // numa lista aberta, o termo é o dela
    return {
      tipo, execucao: x.tipo, runId: x.runId, lista: x.lista, linhas: fim.list_rows, avisoLista: fim.notice, regra: fim.rule, form: x.form, encontradas, pdfs: r.files_verified, paginas: r.pages_verified,
      semTexto: r.pages_without_text, arquivosSemTexto: x.arquivosSemTexto,
      ocr: r.ocr_engine !== null, motor: r.ocr_engine, ocrLidas: r.pages_ocr, ocrCache: r.pages_ocr_cached,
      aproxDesligada: r.fuzzy_skipped,
      naoVerificados: r.failures.map((f) => ({ arquivo: f.relative_path, motivo: X.motivos[f.reason] })),
      falhasOcr: r.ocr_failures.map((f) => ({ arquivo: f.relative_path, pagina: f.page_number })),
      gerados: r.exports.map((g) => ({ caminho: g.output_path, nome: App.nomeArquivo(g.output_path), aprox: g.approximate })),
      paginasGravadas: r.exports.reduce((n, g) => n + g.pages.length, 0),
      pdfsGravados: new Set(r.exports.map((g) => g.source)).size,
      duracao: r.elapsed / 1e6, destinoFinal: fim.output_dir, relatorio: fim.report_file,
    };
  }

  function terminar(x, fim) {
    const e = App.estado;
    e.execucao = null;
    e.dialogo = null;
    const resultado = resultadoDe(x, fim);
    // Parada no meio: o resumo diz o que faltou, e a revisão do que foi achado sai dele.
    if (x.tipo === "conferir" && resultado.tipo !== "interrompida") return A.mostrarLista(listaDe(resultado, "excel"));
    if (x.tipo === "revisar" && resultado.tipo !== "interrompida" && resultado.linhas.length) {
      return A.mostrarLista(listaDe(resultado, "revisar"));
    }
    if (x.tipo === "gravar" && e.lista && resultado.gerados.length) e.lista.guardada = true;
    e.resultado = resultado;
    e.tela = "resumo";
    e.aba = "procurar";
    App.render();
    // O foco vai para a ação principal do resumo (SC-011).
    const alvo = ["btn-de-novo-ocr", "btn-subpastas", "btn-abrir-pasta", "btn-lista", "btn-nova"]
      .map((id) => document.getElementById(id)).find(Boolean);
    if (alvo) alvo.focus({ preventScroll: true });
  }

  /* Quanto já foi feito, de 0 a 1: os PDFs prontos mais a parte lida dos que estão no OCR. */
  App.fracao = function (x) {
    if (!x.total) return 0;
    const emLeitura = x.vias.reduce((n, v) => n + v.pagina / v.arquivo.paginas, 0);
    return Math.min(1, (x.feitos + emLeitura) / x.total);
  };

  /* A estimativa, pelo ritmo desta execução: só depois de alguns itens e de alguns segundos,
     para não mostrar um chute. Os avisos da 012 não trazem estimativa. */
  const ITENS_PARA_ESTIMAR = 5;
  const SEGUNDOS_PARA_ESTIMAR = 3;
  App.tempoRestante = function (x) {
    if (x.etapa !== 1) return "";
    const passados = (Date.now() - x.inicio) / 1000;
    const fracao = App.fracao(x);
    if (x.feitos + x.paginasLidas < ITENS_PARA_ESTIMAR || passados < SEGUNDOS_PARA_ESTIMAR || !fracao) {
      return X.andamento.calculando;
    }
    const minutos = Math.round((passados * (1 - fracao)) / fracao / 60);
    if (minutos < 1) return X.andamento.menosDeUmMin;
    if (minutos < 60) return X.formatar(X.andamento.cercaDeMin, { n: minutos });
    return X.formatar(X.andamento.cercaDeHoras, { h: Math.floor(minutos / 60), m: minutos % 60 });
  };

  /* ---------- Caixas do Windows ---------- */

  const PASTA_NA_PONTE = { pasta: "input_dir", destino: "output_dir", escaneadas: "fill_dir" };

  A.escolherPasta = async function (el) {
    const alvo = el.dataset.alvo;
    const e = App.estado;
    const atual = alvo === "escaneadas" ? e.escaneadas.pasta : e.form[alvo];
    const r = await Ponte.chamar("choose_folder", PASTA_NA_PONTE[alvo], atual || null);
    if (r.error) return App.erroInesperado(r.error);
    if (r.cancelled) return false;
    if (alvo === "escaneadas") {
      e.escaneadas.pasta = r.path;
      A.calcularEstimativa();
    } else if (e.tela === "lista") {
      e.form[alvo] = r.path;
      App.focar = "btn-trocar-destino";
      App.render();
    } else porNoCampo(alvo, r.path);
    return true;
  };

  /* "Abrir uma lista salva…": as páginas são conferidas já, antes de extrair (FR-018). */
  A.abrirLista = async function () {
    const escolha = await Ponte.chamar("choose_list");
    if (escolha.error) return App.erroInesperado(escolha.error);
    if (escolha.cancelled) return;
    const nome = App.nomeArquivo(escolha.path);
    const form = Object.assign({}, App.estado.form, { termo: "", pasta: "" });
    const erro = await comecar("check_list", { path: escolha.path }, novaExecucao("conferir", form, { lista: nome }));
    if (erro) App.erroInesperado(erro);
  };

  /* ---------- Resumo ---------- */

  /* Abre com o programa padrão do Windows; o que sumiu vira um aviso, sem caixa. */
  async function abrir(tipo, caminho) {
    const r = await Ponte.chamar("open_path", tipo, caminho);
    if (!r.error) return;
    if (r.error.code === "unexpected") App.erroInesperado(r.error);
    else App.mensagem(esc(X.erro(r.error)));
  }

  A.abrirPastaResultado = () => abrir("folder", App.estado.resultado.destinoFinal);
  A.abrirRelatorio = () => abrir("report", App.estado.resultado.relatorio);
  A.abrirGerado = (el) => abrir("pdf", App.estado.resultado.gerados[Number(el.dataset.i)].caminho);
  A.verTodos = function (el) {
    App.estado.resumoVerTodos[el.dataset.lista] = true;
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

  function deNovo(mudanca) {
    const e = App.estado;
    const r = e.tela === "lista" ? e.lista.resultado : e.resultado;
    e.form = Object.assign({}, r.form, mudanca);
    return buscar(e.form, r.execucao);
  }
  A.deNovoComOcr = () => deNovo({ ocr: true });
  A.deNovoComSubpastas = () => deNovo({ subpastas: true });

  /* As páginas encontradas numa extração, só para ver (FR-020). Uma lista para marcar que
     ainda exista fica guardada, e volta junto com o resumo. */
  A.verPaginas = function (el) {
    const e = App.estado;
    const r = e.resultado;
    A.mostrarLista({ modo: "ver", termo: r.form.termo, filtro: el.dataset.filtro, listaAnterior: e.lista, veioDe: el.id,
      itens: r.encontradas.map((a) => Object.assign({}, a)), resultado: r });
  };

  A.voltarResumo = function () {
    const l = App.estado.lista;
    App.estado.lista = l.listaAnterior;
    App.focar = l.veioDe;
    App.irPara("resumo", "procurar");
  };

  /* ---------- Lista (FR-016 a FR-018) ---------- */

  /* opcoes: { modo: "revisar" | "excel" | "ver", runId, termo, nome, itens, resultado }. */
  A.mostrarLista = function (opcoes) {
    const e = App.estado;
    const l = Object.assign({ filtro: "todas", atual: 0, zoom: "ajustar", zoomAmpliada: "ajustar", ampliada: false, centrar: true }, opcoes);
    // Uma lista aberta já está no disco; uma revisão só existe nesta janela.
    l.guardada = l.modo !== "revisar";
    if (l.modo === "excel") {
      // Caminhos inteiros: a pasta comum vai para o título, e cada linha mostra o resto.
      l.pasta = App.linhas.pastaComum(l.itens.map((a) => a.caminho));
      if (l.pasta) l.itens.forEach((a) => { a.arquivo = a.caminho.slice(l.pasta.length).replace(/^\\/, ""); });
    }
    if (l.filtro === "aprox") l.atual = App.linhas.visiveis(l)[0] || 0;
    e.lista = l;
    e.resumoVerTodos = {};
    e.tela = "lista";
    e.aba = "procurar";
    App.focar = "lista-tabela";
    App.render();
    App.linhas.mostrar(l.atual);
  };

  function listaDe(resultado, modo) {
    return { modo, runId: resultado.runId, termo: resultado.form.termo, nome: resultado.lista,
      itens: resultado.linhas.map(App.linhas.item), resultado };
  }

  /* Uma revisão parada: as páginas achadas até ali. */
  A.listaParcial = function () {
    const r = App.estado.resultado;
    A.mostrarLista(listaDe(r, r.lista ? "excel" : "revisar"));
  };

  A.voltarLista = function () {
    App.focar = "lista-tabela";
    App.irPara("lista", "procurar");
  };

  /* Andar, marcar e desmarcar mudam só as linhas à vista e os números (SC-005). */
  function irParaLinha(i) {
    const l = App.estado.lista;
    l.atual = i;
    App.linhas.mostrar(i);
    App.linhas.desenhar();
    App.vistas.redesenhar();
    // Na ampliada o foco fica nela; no fim da lista, o botão usado fica desligado.
    if (l.ampliada && (!document.activeElement || document.activeElement === document.body)) {
      document.getElementById("vista-ampliada").focus();
    }
  }

  A.linha = function (el) {
    irParaLinha(Number(el.dataset.i));
    document.getElementById("lista-tabela").focus({ preventScroll: true });
  };

  function marcar(mudar) {
    const l = App.estado.lista;
    l.itens.forEach(mudar);
    l.guardada = false;
    App.linhas.desenhar();
    App.telas.atualizarLista();
  }

  A.marcarLinha = function (el) {
    const i = Number(el.dataset.i);
    marcar((a, j) => { if (j === i) a.marcada = !a.marcada; });
    if (App.estado.lista.ampliada) return App.render(); // a marca aparece também na ampliada
    if (i !== App.estado.lista.atual) irParaLinha(i);
    document.getElementById("lista-tabela").focus({ preventScroll: true });
  };
  A.marcarTodas = () => marcar((a) => { a.marcada = true; });
  A.desmarcarTodas = () => marcar((a) => { a.marcada = false; });
  A.desmarcarAprox = () => marcar((a) => { if (a.tipo === "aprox") a.marcada = false; });

  A.filtro = function (el) {
    const l = App.estado.lista;
    l.filtro = el.dataset.filtro;
    const vis = App.linhas.visiveis(l);
    if (!vis.includes(l.atual) && vis.length) l.atual = vis[0];
    App.focar = el.id;
    App.render();
    App.linhas.mostrar(l.atual);
  };

  function andar(passo) {
    const l = App.estado.lista;
    const vis = App.linhas.visiveis(l);
    if (!vis.length) return;
    irParaLinha(vis[Math.max(0, Math.min(vis.length - 1, vis.indexOf(l.atual) + passo))]);
  }
  A.previaAnterior = () => andar(-1);
  A.previaProxima = () => andar(1);

  const marcadasDe = (l) => l.itens.filter((a) => a.marcada).map((a) => a.id);

  /* "Extrair as marcadas": o resultado do extract --from-csv com uma lista só delas. */
  A.extrairMarcadas = async function () {
    const e = App.estado;
    const l = e.lista;
    const ids = marcadasDe(l);
    if (!ids.length) return App.mensagem(X.lista.marqueUma);
    const form = Object.assign({}, l.resultado.form, { destino: e.form.destino,
      relatorio: e.form.relatorio, porPagina: e.form.porPagina });
    const erro = await comecar("extract_marked", { run_id: l.runId, ids, output_dir: form.destino,
      write_report: !!form.relatorio, per_page: !!form.porPagina }, novaExecucao("gravar", form, { marcadas: ids.length, lista: l.nome }));
    if (!erro) return;
    if (erro.field === "output_dir") trocarDestino(erro);
    else App.erroInesperado(erro);
  };

  /* O destino não serve: escolher outra pasta ali mesmo, sem sair da lista, e extrair. */
  function trocarDestino(erro) {
    const voltar = () => {
      App.fecharDialogo();
      App.focar = "btn-extrair-marcadas";
      App.render();
    };
    App.abrirDialogo({
      icone: "pasta",
      titulo: X.lista.destinoTitulo,
      corpo: "<p>" + esc(X.erro(erro)) + "</p>",
      botoes: [
        { rotulo: X.lista.cancelar, aoClicar: voltar },
        { rotulo: X.lista.escolherDestino, primario: true, padrao: true, aoClicar: async () => {
          voltar();
          if (await A.escolherPasta({ dataset: { alvo: "destino" } })) A.extrairMarcadas();
        } },
      ],
      aoEsc: voltar,
    });
  }

  A.salvarLista = async function () {
    const l = App.estado.lista;
    const ids = marcadasDe(l);
    if (!ids.length) return App.mensagem(X.lista.marqueUma);
    const r = await Ponte.chamar("save_list", l.runId, ids);
    if (r.error) return App.erroInesperado(r.error);
    if (r.cancelled) return;
    l.guardada = true;
    App.mensagem(X.formatar(X.lista.salva, { caminho: esc(r.path), paginas: App.contar(ids.length, X.palavras.pagina) }));
  };

  /* Confirma quando fechar perde alguma coisa: uma revisão, ou marcas mudadas. */
  A.fecharLista = function () {
    const e = App.estado;
    const l = e.lista;
    if (l.guardada || !l.itens.length) return A.novaBusca();
    const continuar = () => {
      App.fecharDialogo();
      App.focar = "lista-tabela";
      App.render();
    };
    App.abrirDialogo({
      icone: "aviso",
      tom: "aviso",
      titulo: X.lista.fecharTitulo,
      corpo: "<p>" + (l.modo === "excel" ? X.lista.fecharCorpoLista : X.lista.fecharCorpo) + "</p>",
      botoes: [
        { rotulo: X.lista.fechar, aoClicar: () => { App.fecharDialogo(); A.novaBusca(); } },
        { rotulo: X.lista.continuar, primario: true, padrao: true, aoClicar: continuar },
      ],
      aoEsc: continuar,
    });
  };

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
    App.linhas.mostrar(l.atual); // a página em que estava, se andou com a ampliada aberta
    App.linhas.desenhar();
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
      andar(ev.key === "ArrowRight" ? 1 : -1);
      return;
    }
    teclaDeZoom(ev, "ampliada");
  }

  A.abrirPdf = function () {
    const l = App.estado.lista;
    abrir("pdf", l.itens[l.atual].caminho);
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
        { rotulo: "Apagar histórico", primario: true, aoClicar: async () => {
          const r = await Ponte.chamar("clear_history");
          if (r.error) return App.erroInesperado(r.error);
          e.historico = { termos: [], pastas: [], destinos: [] };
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
    if (e.aba === "procurar") e.telaDaBusca = e.tela; // formulário, resumo ou lista: volta para a mesma
    e.aba = aba;
    if (aba === "procurar") {
      e.tela = e.telaDaBusca || "procurar";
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

  /* ---------- Fechar a janela durante uma execução (FR-014) ---------- */

  /* Chamado pelo Python quando a pessoa fecha a janela com uma execução viva. */
  A.pedirFechar = function () {
    const e = App.estado;
    const x = e.execucao;
    if (e.fechando || (e.dialogo && e.dialogo.deFechar)) return;
    if (!x) return pararEFechar(); // terminou enquanto o pedido chegava
    const anterior = e.dialogo; // uma pergunta pendente volta se a pessoa continuar
    const continuar = () => {
      if (e.execucao === x && anterior) return App.abrirDialogo(anterior);
      App.fecharDialogo();
      App.focar = "btn-parar";
      App.render();
    };
    App.abrirDialogo({
      deFechar: true,
      icone: "aviso",
      tom: "aviso",
      titulo: X.janela.fecharTitulo,
      corpo: "<p>" + (x.tipo === "extrair" || x.tipo === "gravar" ? X.janela.fecharCorpo
        : x.tipo === "preparar" ? X.janela.fecharPreparar : X.janela.fecharNada) + "</p>",
      botoes: [
        { rotulo: X.janela.continuar, padrao: true, aoClicar: continuar },
        { rotulo: X.janela.pararEFechar, primario: true, aoClicar: pararEFechar },
      ],
      aoEsc: continuar,
    });
  };

  function pararEFechar() {
    const e = App.estado;
    e.fechando = true;
    if (e.execucao) e.execucao.parando = true;
    App.abrirDialogo({ deFechar: true, icone: "info", titulo: X.janela.parando,
      corpo: "<p>" + X.janela.parandoCorpo + "</p>", botoes: [] });
    Ponte.chamar("confirm_close");
  }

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
    if (e.tela === "procurar" && SUGERIDOS[alvo.id]) {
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
      } else if (ev.key === "ArrowDown") {
        // Campo preenchido: ↓ mostra o histórico todo, como o botão das últimas pastas.
        ev.preventDefault();
        abrirSugestoes(alvo.id, "");
        return;
      }
    }

    if (e.tela === "procurar" && ev.key === "Enter" && alvo.classList.contains("entrada") && alvo.tagName === "INPUT") {
      ev.preventDefault();
      A.extrair();
      return;
    }

    if (e.tela === "lista" && alvo.id === "lista-tabela") {
      const passos = { ArrowDown: 1, ArrowUp: -1, Home: -Infinity, End: Infinity, PageDown: App.linhas.porPagina(),
        PageUp: -App.linhas.porPagina() };
      if (ev.key in passos) {
        ev.preventDefault();
        andar(passos[ev.key]);
      } else if (ev.key === " " && e.lista.modo !== "ver") {
        ev.preventDefault();
        A.marcarLinha({ dataset: { i: e.lista.atual } });
      }
    }
  };
})();
