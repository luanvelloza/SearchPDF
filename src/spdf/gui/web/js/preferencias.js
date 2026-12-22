/*
 * A aba "Preferências" (US6, FR-024, FR-027, FR-032 a FR-034). As chaves de busca são as do mesmo
 * arquivo da linha de comando, conferidas pelo Python; tema, histórico e registros são só da janela.
 */
(function () {
  "use strict";

  const App = window.App;
  const Ponte = window.Ponte;
  const A = App.acoes;
  const T = App.telas;
  const X = window.Textos;
  const G = X.preferencias;
  const W = X.palavras;
  const esc = App.esc;
  const trocar = X.formatar;
  const I = (nome, tamanho) => Icone.svg(nome, tamanho || "");
  const marcado = (v) => (v ? " checked" : "");

  const MB = 1024 * 1024;
  const LIMITES_DO_TEXTO = [500 * MB, 1024 * MB, 2048 * MB, 5120 * MB, 10240 * MB];
  const idDe = (chave) => "pref-" + chave.replace(".", "-");
  const chaveDaTela = (chave) => e().ajustes.settings.find((c) => c.name === chave);
  const e = () => App.estado;

  /* ---------- Desenho ---------- */

  /* Uma chave: rótulo, controle, "padrão" ou "voltar ao padrão", explicação e o erro do valor. */
  function linha(chave, controle, aviso) {
    const c = chaveDaTela(chave);
    const t = G.chaves[chave];
    const erro = e().prefErros[chave];
    const id = idDe(chave);
    return '<div class="pref-linha' + (erro ? " com-erro" : "") + '"><label class="rotulo" for="' + id + '">' + t[0] + "</label>" +
      '<div class="controle">' + controle(c, id, erro) + '<span class="estado-valor">' +
      (c.changed ? G.alterado + ' · <button class="botao texto" data-acao="voltarPadrao" data-chave="' + chave + '" id="' + id +
        '-padrao" aria-label="' + esc(trocar(G.voltarRotulo, { nome: t[0] })) + '">' + G.voltar + "</button>" : G.padrao) +
      "</span></div>" + '<span class="descricao">' + t[1] + (aviso ? " <b>" + aviso + "</b>" : "") + "</span>" +
      (erro ? App.erroHtml(erro, "erro-" + id) : "") + "</div>";
  }

  const invalido = (id, erro) => (erro ? ' aria-invalid="true" aria-describedby="erro-' + id + '"' : "");

  const interruptor = (c, id) => '<label class="interruptor"><input type="checkbox" role="switch" id="' + id + '" data-pref="' + c.name + '"' +
    marcado(c.value) + '><span class="estado">' + (c.value ? G.ligado : G.desligado) + "</span></label>";

  const numero = (c, id, erro) => '<input class="entrada curta" id="' + id + '" data-pref="' + c.name + '" inputmode="numeric" autocomplete="off" value="' +
    esc(erro ? e().prefRascunho[c.name] : c.value) + '"' + invalido(id, erro) + ">";

  /* opcoes: [[valor gravado, rótulo, desligada?]]; atual: qual delas é a de agora. */
  const selecao = (opcoes, atual) => (c, id) => '<select class="entrada" id="' + id + '" data-pref="' + c.name + '">' +
    opcoes.map((o) => '<option value="' + esc(o[0]) + '"' + (o[0] === atual ? " selected" : "") + (o[2] ? " disabled" : "") + ">" +
      esc(o[1]) + "</option>").join("") + "</select>";

  function opcoesWorkers(c) {
    const nucleos = e().sistema.nucleos || 1;
    const maior = Math.max(nucleos, c.value === "auto" ? 1 : c.value);
    const lista = [["auto", trocar(G.automatico, { n: App.plural(nucleos, "núcleo", "núcleos") })]];
    for (let n = 1; n <= maior; n++) if (n <= nucleos || n === c.value) lista.push([String(n), n === 1 ? G.umPorVez : String(n)]);
    return lista;
  }

  function opcoesMotor(c) {
    const motores = e().ajustes.engines.map((m) => [m.name, (X.motoresCurtos[m.name] || m.name) + (m.ready ? "" : " (" + G.naoPronto + ")")]);
    if (!motores.some((m) => m[0] === c.value)) motores.unshift([c.value, (X.motoresCurtos[c.value] || c.value) + " (" + X.motores.naoInstalado + ")"]);
    return motores;
  }

  const emMb = (bytes) => Math.round(bytes / MB) + "MB";
  function opcoesLimite(c) {
    const valores = LIMITES_DO_TEXTO.includes(c.value) ? LIMITES_DO_TEXTO : LIMITES_DO_TEXTO.concat(c.value).sort((a, b) => a - b);
    return valores.map((v) => [emMb(v), v % (1024 * MB) ? App.tamanho(v).replace(",0", "") : v / (1024 * MB) + " GB"]);
  }

  /* O arquivo das preferências com problema: o que não valeu e, se nada pôde ser lido, a saída. */
  function avisoDoArquivo(a) {
    if (!a.problem) return "";
    const ilegivel = a.problem === "unreadable";
    const itens = a.warnings.map((w) => (w.kind === "invalid_value" && G.chaves[w.key] ? trocar(G.valorIgnorado, { nome: G.chaves[w.key][0] })
      : w.kind === "unknown_key" ? trocar(G.itemDesconhecido, { nome: esc(w.key) }) : "")).filter(Boolean);
    return '<div class="alerta aviso" id="problema-preferencias">' + I("aviso") + '<div class="titulo">' + (ilegivel ? G.ilegivelTitulo : G.problemaTitulo) +
      '</div><div class="corpo">' + (ilegivel ? G.ilegivelCorpo : G.problemaCorpo) + "</div>" +
      (itens.length ? "<ul>" + itens.map((t) => "<li>" + t + "</li>").join("") + "</ul>" : "") +
      (ilegivel ? '<div class="acoes"><button class="botao primario" data-acao="recomecarPreferencias" id="btn-recomecar-prefs">' + G.recomecar + "</button></div>" : "") + "</div>";
  }

  const cartao = (icone, titulo, linhas) => '<div class="cartao"><div class="cartao-titulo">' + I(icone, "p") + titulo + '</div><div class="pref-lista">' +
    linhas + "</div></div>";

  /* Uma linha só da janela: uma caixa de marcar e um botão de apagar. */
  const linhaDaJanela = (pref, rotulo, botao, descricao) => '<div class="pref-linha"><label class="marcar"><input type="checkbox" id="pref-' + pref +
    '" data-pref="' + pref + '"' + marcado(e().prefs[pref]) + "><span>" + rotulo + '</span></label><div class="controle">' + botao +
    '</div><span class="descricao">' + descricao + "</span></div>";

  T.preferencias = function () {
    const a = e().ajustes;
    const h = e().historico;
    const r = e().registros;
    const tema = e().prefs.tema;
    const botao = (acao, id, rotulo, desligado) => '<button class="botao" data-acao="' + acao + '" id="' + id + '"' + (desligado ? " disabled" : "") + ">" +
      I("lixeira", "p") + rotulo + "</button>";
    const excedente = a && a.cache_bytes > chaveDaTela("ocr.cache_max").value ? trocar(G.excedente, { tamanho: App.tamanho(a.cache_bytes) }) : "";
    const motorPronto = a && a.engines.some((m) => m.ready && m.name === chaveDaTela("ocr.engine").value);

    return '<div class="tela"><div class="tela-corpo" data-rolagem="preferencias"><div class="coluna"><h1>' + G.titulo + "</h1>" + (a ? avisoDoArquivo(a) : "") +
      cartao("sol", G.aparencia, '<div class="pref-linha"><span class="rotulo" id="rotulo-tema">' + G.tema + '</span><div class="controle">' +
        '<div class="segmentos" role="group" aria-labelledby="rotulo-tema">' + G.temas.map((o) => '<button data-acao="tema" data-valor="' + o[0] + '" id="tema-' +
          o[0] + '" aria-pressed="' + (tema === o[0]) + '">' + o[1] + "</button>").join("") + "</div></div>" +
        '<span class="descricao">' + G.temaDescricao + "</span></div>") +

      (!a ? '<p class="muted" role="status">' + G.carregando + "</p>" :
        cartao("busca", G.emTodaBusca, linha("ocr.enabled", interruptor) + linha("fuzzy.enabled", interruptor) + linha("fuzzy.threshold", numero) +
          linha("run.workers", selecao(opcoesWorkers(chaveDaTela("run.workers")), String(chaveDaTela("run.workers").value)))) +
        cartao("escaneada", G.cartaoOcr, linha("ocr.engine", selecao(opcoesMotor(chaveDaTela("ocr.engine")), chaveDaTela("ocr.engine").value),
          motorPronto ? "" : G.motorNaoPronto + " " + X.comoInstalar(chaveDaTela("ocr.engine").value)) +
          linha("ocr.rotate", selecao(X.rotacoes, chaveDaTela("ocr.rotate").value)) + linha("ocr.dpi", numero) + linha("ocr.min_chars", numero) +
          linha("ocr.cache_max", selecao(opcoesLimite(chaveDaTela("ocr.cache_max")), emMb(chaveDaTela("ocr.cache_max").value)), excedente) +
          linha("ocr.keep_text", selecao(G.guardarOpcoes, chaveDaTela("ocr.keep_text").value)))) +

      cartao("historico", G.historico, linhaDaJanela("lembrarTermos", G.lembrarTermos,
        botao("apagarHistorico", "btn-apagar-historico", X.procurar.apagarHistorico, !(h.pastas.length + h.destinos.length + h.termos.length)),
        trocar(G.historicoDescricao, { pastas: App.contar(h.pastas.length + h.destinos.length, W.pasta), termos: App.contar(h.termos.length, W.termo) }))) +

      cartao("documento", G.registros, linhaDaJanela("log", G.gravarLog, botao("apagarRegistros", "btn-apagar-registros", G.apagarRegistros, !r || !r.files),
        G.logDescricao + " " + (r && r.files ? trocar(G.registrosOcupam, { tamanho: App.tamanho(r.bytes), arquivos: App.contar(r.files, W.arquivo) }) : G.semRegistros))) +
      sobre() + "</div></div></div>";
  };

  /* "Sobre": a versão e os dois links públicos. A tela só sabe o nome do link; o endereço vem
     do Python e aparece só se o navegador não abrir, para copiar (contracts/janela.md §2). */
  const NOMES_DOS_LINKS = { privacy: () => G.politica, project: () => G.projeto };
  function sobre() {
    const app = e().app;
    const link = (nome) => '<button class="botao texto" data-acao="abrirLink" data-link="' + nome + '" id="link-' + nome + '">' +
      NOMES_DOS_LINKS[nome]() + "</button>";
    const naoAbriu = e().linkNaoAbriu;
    return cartao("info", G.sobre,
      '<div class="pref-linha"><span class="rotulo">' + G.versao + '</span><div class="controle"><span id="versao-app">' +
        esc(trocar(G.versaoDe, { versao: app.versao, edicao: app.edicao })) + "</span></div></div>" +
      '<div class="pref-linha"><span class="rotulo">' + G.links + '</span><div class="controle links-sobre">' + link("privacy") + link("project") +
        '</div><span class="descricao">' + G.linksDescricao + "</span>" +
        (naoAbriu ? '<div class="endereco-link" role="status"><span>' + G.linkNaoAbriu + '</span><input class="entrada mono" id="endereco-link" readonly value="' +
          esc(naoAbriu.endereco) + '" aria-label="' + esc(trocar(G.enderecoRotulo, { nome: NOMES_DOS_LINKS[naoAbriu.nome]() })) + '"></div>' : "") + "</div>");
  }

  /* O aviso na tela Procurar, para quem não abriu as Preferências (US6, cenário 3). */
  T.avisoDasPreferencias = function () {
    const problema = e().problemaConfig;
    if (!problema || e().avisoConfigVisto) return "";
    return '<div class="alerta aviso" id="aviso-preferencias">' + I("aviso") + '<div class="titulo">' +
      (problema === "unreadable" ? G.ilegivelTitulo : G.problemaTitulo) + '</div><div class="corpo">' +
      (problema === "unreadable" ? G.avisoIlegivel : G.avisoProblema) + '</div><div class="acoes">' +
      '<button class="botao" data-acao="verPreferencias" id="btn-ver-preferencias">' + G.abrir + "</button>" +
      '<button class="botao texto" data-acao="fecharAvisoPreferencias" id="btn-fechar-aviso-prefs">' + G.fecharAviso + "</button></div></div>";
  };

  /* O texto legível da versão anterior, apagado nesta abertura: dito uma vez (014 FR-012). */
  T.avisoDoTextoAntigo = function () {
    if (!e().textoAntigo || e().avisoAntigoVisto) return "";
    return '<div class="alerta info" id="aviso-texto-antigo">' + I("info") + '<div class="titulo">' + G.antigoTitulo +
      '</div><div class="corpo">' + G.antigoCorpo + '</div><div class="acoes">' +
      '<button class="botao" data-acao="fecharAvisoTextoAntigo" id="btn-entendi-texto-antigo">' + G.entendi + "</button></div></div>";
  };

  /* ---------- Ações ---------- */

  A.abrirPreferencias = async function () {
    e().prefErros = {};
    const [a, r] = await Promise.all([Ponte.chamar("settings"), Ponte.chamar("records")]);
    if (a.error) return App.erroInesperado(a.error);
    e().registros = r.error ? null : r;
    await receber(a);
  };

  /* Os valores de agora, na tela e no formulário da busca, que segue as preferências. */
  async function receber(ajustes) {
    const estado = e();
    estado.ajustes = ajustes;
    const o = await Ponte.chamar("options");
    if (!o.error) App.aplicarOpcoes(o);
    if (estado.tela === "preferencias" && !estado.dialogo) App.render();
  }

  function valorInvalido(erro) {
    const p = erro.params;
    const texto = p.max !== null ? G.invalidoFaixa : p.min !== null ? G.invalidoMinimo : G.invalido;
    return trocar(texto, { min: App.num(p.min), max: App.num(p.max) });
  }

  async function mudar(chave, valor) {
    const r = await Ponte.chamar("update_setting", chave, valor);
    if (!r.error) {
      delete e().prefErros[chave];
      return receber(r);
    }
    if (r.error.code === "invalid_value") {
      e().prefErros[chave] = valorInvalido(r.error);
      e().prefRascunho[chave] = valor;
      return App.render();
    }
    App.erroInesperado(r.error); // a tela é desenhada de novo com o valor que vale
  }

  async function mudarDaJanela(mudanca) {
    const r = await Ponte.chamar("window_prefs", mudanca);
    if (r.error) return App.erroInesperado(r.error);
    const p = e().prefs;
    Object.assign(p, { tema: r.tema, lembrarTermos: r.lembrar_termos, log: r.log_completo });
    if (!p.lembrarTermos) e().historico.termos = []; // o Python apagou os guardados (FR-027)
    App.aplicarTema();
    App.render();
  }

  const DA_JANELA = { lembrarTermos: "lembrar_termos", log: "log_completo" };

  /* A escolha de guardar o texto lido (014): da tela Procurar, ao começar, e daqui. Devolve a resposta da ponte. */
  App.gravarGuardar = async function (valor, apagar) {
    const r = await Ponte.chamar("set_keep_text", valor, apagar);
    if (r.error) return r;
    e().guardarTexto = r.keep_text;
    e().paginasGuardadas = r.kept_pages;
    if (e().ajustes) e().ajustes = r; // as Preferências mostram o valor novo
    return r;
  };

  /* Passar a "Não" com texto guardado: apagar também, ou manter (contracts/janela.md §2). Esc desiste da mudança. */
  async function mudarGuardar(valor, el) {
    const paginas = e().paginasGuardadas;
    let apagar = false;
    if (valor === "no" && paginas > 0) {
      const escolha = await new Promise((resolve) => App.abrirDialogo({
        icone: "lixeira", tom: "aviso", titulo: trocar(G.apagarGuardadoTitulo, { paginas: App.contar(paginas, W.pagina) }),
        corpo: "<p>" + G.apagarGuardadoCorpo + "</p>", aoEsc: () => resolve(null),
        botoes: [{ rotulo: G.manter, padrao: true, aoClicar: () => resolve("manter") }, { rotulo: G.apagar, primario: true, aoClicar: () => resolve("apagar") }],
      }));
      App.fecharDialogo();
      App.focar = el.id;
      if (!escolha) return App.render(); // o valor de antes continua
      apagar = escolha === "apagar";
    }
    const r = await App.gravarGuardar(valor, apagar);
    App.focar = el.id;
    if (r.error) return App.erroInesperado(r.error);
    await receber(r);
    if (apagar) App.mensagem(trocar(G.guardadoApagado, { paginas: App.contar(r.cleared_pages, W.pagina) }));
  }

  A.pref = function (el, ev) {
    if (ev.type !== "change") return; // um número só é conferido ao sair do campo, ou com Enter
    const chave = el.dataset.pref;
    if (DA_JANELA[chave]) return mudarDaJanela({ [DA_JANELA[chave]]: el.checked });
    if (chave === "ocr.keep_text") return mudarGuardar(el.value, el);
    mudar(chave, el.type === "checkbox" ? String(el.checked) : el.value.trim());
  };

  A.tema = (el) => mudarDaJanela({ tema: el.dataset.valor });

  A.abrirLink = async function (el) {
    const nome = el.dataset.link;
    const r = await Ponte.chamar("open_link", nome);
    if (r.error) return App.erroInesperado(r.error);
    e().linkNaoAbriu = r.opened ? null : { nome: nome, endereco: r.address };
    App.focar = r.opened ? el.id : "endereco-link";
    App.render();
    if (!r.opened) {
      const campo = document.getElementById("endereco-link");
      if (campo) campo.select();
    }
  };

  A.voltarPadrao = async function (el) {
    const chave = el.dataset.chave;
    const r = await Ponte.chamar("reset_setting", chave);
    if (r.error) return App.erroInesperado(r.error);
    delete e().prefErros[chave];
    App.focar = idDe(chave); // o botão some
    receber(r);
  };

  A.recomecarPreferencias = async function () {
    const r = await Ponte.chamar("reset_settings");
    if (r.error) return App.erroInesperado(r.error);
    await receber(r);
    App.mensagem(G.recomecado);
  };

  A.verPreferencias = () => A.aba({ id: "aba-preferencias", dataset: { aba: "preferencias" } });
  A.fecharAvisoPreferencias = function () {
    e().avisoConfigVisto = true;
    App.focar = "termo";
    App.render();
  };

  A.fecharAvisoTextoAntigo = function () {
    e().avisoAntigoVisto = true;
    App.focar = "termo";
    App.render();
  };

  function confirmar(titulo, corpo, rotulo, voltarPara, aoConfirmar) {
    const cancelar = () => {
      App.fecharDialogo();
      App.focar = voltarPara;
      App.render();
    };
    App.abrirDialogo({ icone: "lixeira", tom: "aviso", titulo, corpo: "<p>" + corpo + "</p>",
      botoes: [{ rotulo: G.cancelar, padrao: true, aoClicar: cancelar },
        { rotulo, primario: true, aoClicar: () => { App.fecharDialogo(); aoConfirmar(); } }],
      aoEsc: cancelar });
  }

  /* Também no fim da lista de sugestões da tela Procurar. */
  A.apagarHistorico = function (el) {
    confirmar(G.apagarHistoricoTitulo, G.apagarHistoricoCorpo, X.procurar.apagarHistorico, el.id, async () => {
      const r = await Ponte.chamar("clear_history");
      if (r.error) return App.erroInesperado(r.error);
      e().historico = { termos: [], pastas: [], destinos: [] };
      e().sugestao = null;
      App.focar = e().tela === "preferencias" ? "pref-lembrarTermos" : "termo";
      App.mensagem(G.historicoApagado);
    });
  };

  A.apagarRegistros = function (el) {
    confirmar(G.apagarRegistrosTitulo, G.apagarRegistrosCorpo, G.apagarRegistros, el.id, async () => {
      const antes = e().registros.bytes;
      const r = await Ponte.chamar("clear_records");
      if (r.error) return App.erroInesperado(r.error);
      e().registros = r;
      App.focar = "pref-log";
      App.mensagem(trocar(G.registrosApagados, { tamanho: App.tamanho(antes - r.bytes) }));
    });
  };
})();
