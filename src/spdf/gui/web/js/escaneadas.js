/*
 * A aba "Páginas escaneadas" (US5, FR-022 e FR-023): preparar uma pasta (contar, medir o tempo,
 * perguntar, ler) e o texto já lido, por motor, com o apagar.
 */
(function () {
  "use strict";

  const App = window.App;
  const Ponte = window.Ponte;
  const A = App.acoes;
  const T = App.telas;
  const X = window.Textos;
  const S = X.escaneadas;
  const W = X.palavras;
  const esc = App.esc;
  const num = App.num;
  const trocar = X.formatar;
  const I = (nome, tamanho) => Icone.svg(nome, tamanho || "");
  const nomeDoMotor = (nome) => X.motoresCurtos[nome] || nome;

  /* ---------- Desenho ---------- */

  /* O que a última preparação fez (o FillReport), e o que falta. */
  function blocoResultado(s) {
    const r = s.resultado;
    if (!r) return "";
    const est = r.estimate;
    const faltam = est ? Math.max(0, est.pages_to_read - r.pages_done) : 0;
    const bloco = (tom, icone, titulo, corpo, botao) => '<div class="alerta ' + tom + '" id="resultado-preparo" role="status">' + I(icone) +
      '<div class="titulo">' + titulo + "</div>" + '<div class="corpo">' + corpo + "</div>" +
      (botao ? '<div class="acoes"><button class="botao primario" data-acao="preparar" id="btn-continuar-preparo">' + botao + "</button></div>" : "") + "</div>";
    const problemas = App.avisosDePdfs({
      naoVerificados: r.failures.map((f) => ({ arquivo: f.relative_path, motivo: X.motivos[f.reason] })),
      falhasOcr: r.ocr_failures.map((f) => ({ arquivo: f.relative_path, pagina: f.page_number })),
    }, S.naoLidosCorpo, S.falhasCorpo);

    let html;
    if (!r.files_found) {
      html = bloco("info", "info", X.resumo.semPdfs, s.subpastas ? S.semPdfs : S.semPdfsSubpastas);
    } else if (r.interrupted) {
      html = bloco("aviso", "aviso", trocar(S.parado, { lidas: App.contar(r.pages_done, W.paginaLida) }),
        r.interrupted_in_survey ? S.paradoNaContagem : S.paradoCorpo, S.continuarPreparo);
    } else if (r.declined) {
      html = bloco("info", "info", trocar(S.adiado, { faltam: App.contar(faltam, W.paginaALer) }),
        r.pages_done ? trocar(S.adiadoCorpo, { lidas: App.contar(r.pages_done, W.paginaLida) }) : S.adiadoNada, S.prepararAgora);
    } else if (!est.pages_to_read) {
      html = problemas ? "" : est.pages_stored
        ? bloco("ok", "certoCirculo", S.pronta, trocar(S.jaLida, { paginas: App.contar(est.pages_stored, W.paginaEscaneada) }))
        : bloco("ok", "certoCirculo", S.semEscaneadas, S.semEscaneadasCorpo);
    } else {
      const lidas = { lidas: App.contar(r.pages_done, W.paginaLida) };
      html = problemas ? bloco("aviso", "aviso", trocar(S.comProblemas, lidas), S.comProblemasCorpo)
        : bloco("ok", "certoCirculo", S.pronta, trocar(S.prontaCorpo, lidas));
    }
    if (r.evicted_from_run) html += '<div class="alerta aviso">' + I("aviso") + '<div class="corpo">' +
      trocar(S.naoCouberam, { paginas: App.contar(r.evicted_from_run, W.paginaLida) }) + "</div></div>";
    return html + problemas;
  }

  /* Uma linha por motor: os instalados, o escolhido nas Preferências e os que têm texto guardado. */
  function motoresDaTabela(o) {
    const nomes = o.engines.map((m) => m.name);
    [o.engine].concat(o.usage.map((u) => u.engine)).forEach((n) => { if (!nomes.includes(n)) nomes.push(n); });
    return nomes.map((nome) => {
      const motor = o.engines.find((m) => m.name === nome);
      const uso = o.usage.find((u) => u.engine === nome);
      const emUso = nome === o.engine;
      const situacao = !motor ? S.naoInstalado : !motor.ready ? S.naoPronto : emUso ? "" : S.motorPronto;
      return { nome, uso, situacao: [emUso ? S.emUso : "", situacao].filter(Boolean).join(" · "), fraco: !motor || !motor.ready };
    });
  }

  function cartaoTexto(o) {
    if (!o) return '<p class="muted">' + S.carregando + "</p>";
    return '<div class="tabela-simples"><table class="tabela" id="tabela-motores"><thead><tr><th>' + S.motor + "</th><th>" + S.situacao +
      '</th><th class="num">' + S.paginas + '</th><th class="num">' + S.espaco + "</th></tr></thead><tbody>" +
      motoresDaTabela(o).map((m) => "<tr><td>" + esc(nomeDoMotor(m.nome)) + "</td><td" + (m.fraco ? ' class="fraco"' : "") + ">" + m.situacao +
        '</td><td class="num">' + (m.uso ? num(m.uso.pages) : "0") + '</td><td class="num">' +
        (m.uso ? App.tamanho(m.uso.approx_bytes) : S.vazio) + "</td></tr>").join("") + "</tbody></table></div>" +
      '<p class="dica" id="uso-do-texto">' + trocar(S.ocupa, { usado: App.tamanho(o.size_bytes), limite: App.tamanho(o.limit_bytes) }) + " " + S.privado + "</p>";
  }

  T.escaneadas = function () {
    const s = App.estado.escaneadas;
    const o = s.situacao;
    return '<div class="tela"><div class="tela-corpo" data-rolagem="escaneadas"><div class="coluna">' +
      '<div class="andamento-topo"><h1>' + S.titulo + '</h1><p class="muted">' + S.explicacao + "</p></div>" +
      '<div class="cartao preparo"><div class="campo' + (s.erro ? " com-erro" : "") + '"><label for="pasta-escaneadas">' + X.procurar.pasta + '</label><div class="linha-entrada">' +
      '<input id="pasta-escaneadas" class="entrada" data-local="pastaEscaneadas" autocomplete="off" spellcheck="false" value="' + esc(s.pasta) + '"' +
      (s.erro ? ' aria-invalid="true" aria-describedby="erro-pasta-escaneadas"' : "") + ">" +
      '<button class="botao" data-acao="escolherPasta" data-alvo="escaneadas" id="btn-escolher-escaneadas">' + I("pasta") + X.procurar.escolher + "</button></div>" +
      App.erro(s.erro, "erro-pasta-escaneadas") +
      '<label class="marcar"><input type="checkbox" id="subpastas-escaneadas" data-local="subpastasEscaneadas"' + (s.subpastas ? " checked" : "") +
      "><span>" + S.subpastas + "</span></label></div>" +
      '<div class="acoes-preparo"><button class="botao primario" data-acao="preparar" id="btn-preparar">' + I("escaneada") + S.preparar + '</button><span class="dica">' +
      S.prepararDica + "</span></div></div>" + blocoResultado(s) +
      '<div class="cartao"><div class="cartao-titulo entre"><span>' + I("documento", "p") + S.textoGuardado + "</span>" +
      '<button class="botao" data-acao="apagarCache" id="btn-apagar-cache"' + (o && o.usage.length ? "" : " disabled") + ">" + I("lixeira", "p") +
      S.apagar + "</button></div>" + cartaoTexto(o) + "</div></div></div></div>";
  };

  /* ---------- Ações ---------- */

  /* Ao abrir a aba e depois de mudar o texto guardado. */
  A.lerSituacao = async function () {
    const o = await Ponte.chamar("ocr_status");
    if (o.error) return App.erroInesperado(o.error);
    App.estado.escaneadas.situacao = o;
    if (App.estado.tela === "escaneadas" && !App.estado.dialogo) App.render();
  };

  A.abrirEscaneadas = function () {
    const e = App.estado;
    const s = e.escaneadas;
    if (!s.pasta) s.pasta = e.form.pasta || e.historico.pastas[0] || "";
    A.lerSituacao();
  };

  A.local = function (el) {
    const s = App.estado.escaneadas;
    if (el.dataset.local === "subpastasEscaneadas") {
      s.subpastas = el.checked;
      return;
    }
    if (s.pasta === el.value) return;
    s.pasta = el.value;
    if (s.erro || s.resultado) { // o resultado era de outra pasta
      s.erro = "";
      s.resultado = null;
      App.render();
    }
  };

  A.porPastaEscaneadas = function (caminho) {
    Object.assign(App.estado.escaneadas, { pasta: caminho, erro: "", resultado: null });
    App.focar = "btn-preparar";
    App.render();
  };

  A.preparar = async function () {
    const s = App.estado.escaneadas;
    const pedido = { input_dir: s.pasta, recursive: s.subpastas, include: "", exclude: "", skip_cloud: false };
    const erro = await App.comecar("fill", pedido, App.novaExecucao("preparar", { pasta: s.pasta }));
    if (erro) App.preparoNaoTerminou(erro);
  };

  /* Não começou, ou foi recusada: junto da pasta, ou numa caixa. */
  App.preparoNaoTerminou = function (erro) {
    const e = App.estado;
    e.escaneadas.resultado = null;
    e.escaneadas.erro = erro.field === "input_dir" ? esc(X.erro(erro)) : "";
    App.focar = e.escaneadas.erro ? "pasta-escaneadas" : "btn-preparar";
    App.irPara("escaneadas", "escaneadas");
    if (!e.escaneadas.erro) App.erroInesperado(erro);
  };

  App.terminarPreparo = function (x) {
    const s = App.estado.escaneadas;
    s.erro = "";
    s.resultado = x.relatorio;
    App.irPara("escaneadas", "escaneadas");
    const alvo = document.getElementById("btn-continuar-preparo") || document.getElementById("btn-preparar");
    alvo.focus({ preventScroll: true });
    A.lerSituacao();
  };

  /* A pergunta depois da amostra de tempo: "Agora não" vale como parar na estimativa. */
  App.perguntarOcr = function (x, m) {
    const q = m.question;
    const sai = x.estimativa ? x.estimativa.bytes_to_evict : 0;
    const responder = (sim) => () => {
      App.fecharDialogo();
      App.focar = "btn-parar";
      App.render();
      Ponte.chamar("answer", m.question_id, sim);
    };
    App.abrirDialogo({
      icone: "escaneada",
      titulo: trocar(S.perguntaTitulo, { paginas: App.contar(q.pages, W.paginaEscaneada) }),
      corpo: "<p>" + (q.seconds === null ? S.perguntaSemTempo : trocar(S.perguntaTempo, { tempo: App.tempoAproximado(q.seconds) })) + "</p>" +
        (sai ? "<p>" + trocar(S.perguntaSai, { tamanho: App.tamanho(sai) }) + "</p>" : "") +
        '<p class="pequeno muted">' + S.perguntaDica + "</p>",
      botoes: [
        { rotulo: S.agoraNao, aoClicar: responder(false) },
        { rotulo: S.continuar, primario: true, padrao: true, aoClicar: responder(true) },
      ],
      aoEsc: responder(false),
    });
  };

  /* Apagar o texto de um motor ou de todos, com confirmação (FR-022). */
  A.apagarCache = function (el) {
    const o = App.estado.escaneadas.situacao;
    const cancelar = () => {
      App.fecharDialogo();
      App.focar = el.id;
      App.render();
    };
    const opcao = (valor, rotulo, marcada) => '<label class="marcar"><input type="radio" name="motor-apagar" value="' + esc(valor) + '" id="apagar-' +
      esc(valor || "todos") + '"' + (marcada ? " checked" : "") + "><span>" + rotulo + "</span></label>";
    const deUm = (u) => esc(nomeDoMotor(u.engine)) + " · " + App.contar(u.pages, W.pagina) + " · " + App.tamanho(u.approx_bytes);
    const varios = o.usage.length > 1;
    App.abrirDialogo({
      icone: "lixeira",
      tom: "aviso",
      titulo: S.apagarTitulo,
      corpo: (varios ? '<div class="lista-escolha" role="radiogroup" aria-label="' + S.apagarQual + '">' +
        o.usage.map((u, i) => opcao(u.engine, deUm(u), i === 0)).join("") + opcao("", S.todosOsMotores, false) + "</div>"
        : "<p><b>" + deUm(o.usage[0]) + "</b></p>") + "<p>" + S.apagarCorpo + "</p>",
      botoes: [
        { rotulo: S.cancelar, padrao: true, aoClicar: cancelar },
        { rotulo: S.apagarAgora, primario: true, aoClicar: apagar },
      ],
      aoEsc: cancelar,
    });
    async function apagar() {
      const escolhido = document.querySelector('[name="motor-apagar"]:checked');
      App.fecharDialogo();
      App.focar = "btn-preparar";
      const r = await Ponte.chamar("clear_ocr", escolhido && escolhido.value ? escolhido.value : null);
      if (r.error) return App.erroInesperado(r.error);
      App.estado.escaneadas.resultado = null; // "Pasta pronta" não vale mais
      App.mensagem(trocar(r.compacted ? S.apagado : S.apagadoDepois,
        { paginas: App.contar(r.pages, W.pagina), tamanho: App.tamanho(r.freed_bytes) }));
      A.lerSituacao();
    }
  };
})();
