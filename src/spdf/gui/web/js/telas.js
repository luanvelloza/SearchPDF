/*
 * As telas do SearchPDF. Cada função devolve o HTML de uma tela a partir do estado.
 * Os textos seguem a spec (specs/013-gui/spec.md) e os esboços aprovados (esbocos.html).
 */
(function () {
  "use strict";

  const App = window.App;
  const D = App.D;
  const T = App.telas;
  const X = window.Textos;
  const esc = App.esc;
  const num = App.num;
  const I = (nome, tam) => Icone.svg(nome, tam);
  const W = X.palavras;
  const trocar = X.formatar;

  const marcado = (v) => (v ? " checked" : "");
  const desligado = (v) => (v ? " disabled" : "");

  /* ---------- Abas ---------- */

  T.abas = function () {
    const e = App.estado;
    const ocupada = !!e.execucao;
    const aba = (id, icone, rotulo) =>
      '<button role="tab" id="aba-' + id + '" data-acao="aba" data-aba="' + id + '" aria-selected="' +
      (e.aba === id) + '"' + (ocupada && e.aba !== id ? ' disabled title="' + X.abas.ocupada + '"' : "") +
      ">" + I(icone, "p") + rotulo + "</button>";
    return '<nav class="abas" role="tablist" aria-label="' + X.abas.rotulo + '">' +
      aba("procurar", "busca", X.abas.procurar) +
      aba("escaneadas", "escaneada", X.abas.escaneadas) +
      aba("preferencias", "preferencias", X.abas.preferencias) + "</nav>";
  };

  /* ---------- Ajuda (?) ----------
   * As explicações ficam atrás de um "?", para não ocupar a tela de quem já sabe.
   * Abre com clique ou Enter; fecha com Esc, com outro clique no "?" ou clicando fora.
   */

  const AJUDAS = X.ajudas;

  T.ajuda = function (id, acima) {
    const aberta = App.estado.ajuda === id;
    const a = AJUDAS[id];
    return '<span class="ajuda-ancora"><button type="button" class="ajuda" id="ajuda-' + id + '" data-acao="ajuda" data-ajuda="' + id +
      '" aria-expanded="' + aberta + '" aria-controls="balao-' + id + '" aria-label="O que é ' + esc(a[0]) + '?" title="O que é isto?">?</button>' +
      (aberta ? '<div class="balao' + (acima ? " acima" : "") + '" id="balao-' + id + '" role="note"><div class="balao-titulo">' + esc(a[0]) + "</div>" + a[1] + "</div>" : "") +
      "</span>";
  };

  /* ---------- Procurar ---------- */

  const P = X.procurar;

  /* Quantas opções desta busca estão diferentes das preferências (para nada ficar escondido) */
  function opcoesAlteradas(f) {
    const base = App.formInicial(App.estado.prefs);
    return ["modo", "aproximada", "limiar", "subpastas", "nuvem", "incluir", "excluir", "motor", "rotate", "relatorio", "porPagina"]
      .filter((c) => String(f[c]) !== String(base[c])).length;
  }

  function campoTermo(f, erros) {
    return '<div class="campo' + (erros.termo ? " com-erro" : "") + '">' +
      '<label for="termo">' + P.termo + "</label>" +
      '<div class="ancora"><input id="termo" class="entrada" data-campo="termo" autocomplete="off" ' +
      'role="combobox" aria-autocomplete="list" aria-controls="sug-termo" aria-expanded="false" ' +
      (erros.termo ? 'aria-invalid="true" aria-describedby="erro-termo" ' : "") +
      'placeholder="' + esc(P.termoExemplo) + '" value="' + esc(f.termo) + '">' +
      '<div id="sug-termo-raiz"></div></div>' + App.erro(erros.termo, "erro-termo") + "</div>";
  }

  function campoPasta(f, erros) {
    return '<div class="campo' + (erros.pasta ? " com-erro" : "") + '" data-soltar="pasta">' +
      '<label for="pasta">' + P.pasta + "</label>" +
      '<div class="ancora"><div class="linha-entrada">' +
      '<input id="pasta" class="entrada" data-campo="pasta" autocomplete="off" ' +
      (erros.pasta ? 'aria-invalid="true" aria-describedby="erro-pasta" ' : "") +
      'placeholder="' + esc(P.pastaExemplo) + '" value="' + esc(f.pasta) + '">' +
      '<button class="botao so-icone" id="btn-ultimas-pastas" data-acao="ultimasPastas" title="' + P.ultimasPastas + '" ' +
      'aria-label="' + P.ultimasPastas + '">' + I("historico") + "</button>" +
      '<button class="botao" id="btn-escolher-pasta" data-acao="escolherPasta" data-alvo="pasta">' + I("pasta") +
      P.escolher + "</button></div>" +
      '<div id="sug-pasta-raiz"></div></div>' + App.erro(erros.pasta, "erro-pasta") + "</div>";
  }

  function campoDestino(f, erros) {
    return '<div class="campo' + (erros.destino ? " com-erro" : "") + '" data-soltar="destino">' +
      '<label for="destino">' + P.destino + "</label>" +
      '<div class="ancora"><div class="linha-entrada"><input id="destino" class="entrada" data-campo="destino" autocomplete="off" ' +
      (erros.destino ? 'aria-invalid="true" aria-describedby="erro-destino" ' : "") +
      'value="' + esc(f.destino) + '">' +
      '<button class="botao" id="btn-escolher-destino" data-acao="escolherPasta" data-alvo="destino">' + I("pasta") +
      (erros.destino ? P.escolherOutra : P.escolher) + '</button></div><div id="sug-destino-raiz"></div></div>' +
      App.erro(erros.destino, "erro-destino") + "</div>";
  }

  function campoOcr(f, erros) {
    return '<div class="campo-ocr' + (f.ocr ? " ligado" : "") + (erros.ocr ? " com-erro" : "") + '">' +
      '<label class="interruptor"><input type="checkbox" role="switch" id="ocr" data-campo="ocr"' + marcado(f.ocr) +
      (erros.ocr ? ' aria-invalid="true" aria-describedby="erro-ocr"' : "") + ">" +
      '<span class="forte">' + P.ocr + "</span></label>" + T.ajuda("ocr", true) + "</div>" +
      App.erro(erros.ocr, "erro-ocr");
  }

  /* Os motores instalados (options()); um motor que não está pronto aparece desligado. */
  function opcoesMotor(valor) {
    const motores = App.estado.motores.length ? App.estado.motores : [{ name: valor, ready: true }];
    return motores.map((m) => {
      const nome = X.motores[m.name] || m.name;
      return '<option value="' + esc(m.name) + '"' + (m.name === valor ? " selected" : "") + (m.ready ? "" : " disabled") + ">" +
        esc(m.ready ? nome : nome + " (" + X.motores.naoInstalado + ")") + "</option>";
    }).join("");
  }

  function maisOpcoes(f, aberto, erros) {
    const alteradas = opcoesAlteradas(f);
    let html = '<div><button class="divulgar" id="btn-mais" data-acao="maisOpcoes" aria-expanded="' + aberto +
      '" aria-controls="mais-opcoes">' + I("seta", "p") + P.maisOpcoes + "</button>" +
      (alteradas ? ' <span class="etiqueta" title="' + P.alteradasDica + '">' +
        App.contar(alteradas, X.palavras.alterada) + "</span>" : "") + "</div>";
    if (!aberto) return html;

    const aproxDesligada = f.modo !== "tolerante";
    const radio = (valor, rotulo) =>
      '<label class="marcar"><input type="radio" name="modo" id="modo-' + valor + '" data-campo="modo" value="' + valor +
      '"' + marcado(f.modo === valor) + "><span>" + rotulo + "</span></label>";
    const caixa = (campo, rotulo, desl) =>
      '<label class="marcar"><input type="checkbox" id="' + campo + '" data-campo="' + campo + '"' +
      marcado(f[campo]) + desligado(desl) + "><span>" + rotulo + "</span></label>";

    html += '<div class="opcoes-grade" id="mais-opcoes">' +
      '<div class="cartao"><div class="cartao-titulo">' + I("busca", "p") + P.comoComparar + T.ajuda("comparar") + "</div>" +
      radio("tolerante", P.tolerante) +
      radio("exata", P.exata) +
      radio("regex", P.regex) +
      '<div class="com-ajuda" style="margin-top:6px">' + caixa("aproximada", P.aproximada, aproxDesligada) + T.ajuda("aproximada") + "</div>" +
      (aproxDesligada ? '<span class="dica sub-opcao">' + P.soTolerante + "</span>"
        : '<div class="sub-opcao' + (erros.limiar ? " campo com-erro" : "") + '"><label for="limiar" class="pequeno">' + P.similaridade + "</label>" +
          '<input id="limiar" class="entrada curta" data-campo="limiar" inputmode="numeric" value="' + esc(f.limiar) + '"' +
          desligado(!f.aproximada) + (erros.limiar ? ' aria-invalid="true" aria-describedby="erro-limiar"' : "") +
          '><span class="pequeno">%</span></div>' +
          App.erro(erros.limiar, "erro-limiar")) +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("pasta", "p") + P.ondeProcurar + "</div>" +
      caixa("subpastas", P.subpastas) +
      caixa("nuvem", P.nuvem) +
      '<div class="campo"><label for="incluir" class="pequeno">' + P.incluir + ' <span class="dica">' + P.incluirExemplo + "</span></label>" +
      '<input id="incluir" class="entrada" data-campo="incluir" placeholder="' + P.semFiltro + '" value="' + esc(f.incluir) + '"></div>' +
      '<div class="campo"><label for="excluir" class="pequeno">' + P.excluir + ' <span class="dica">' + P.excluirExemplo + "</span></label>" +
      '<input id="excluir" class="entrada" data-campo="excluir" placeholder="' + P.semFiltro + '" value="' + esc(f.excluir) + '"></div>' +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("escaneada", "p") + P.cartaoOcr + "</div>" +
      '<div class="campo"><label for="motor" class="pequeno">' + P.motor + '</label><select id="motor" class="entrada" data-campo="motor">' +
      opcoesMotor(f.motor) + "</select></div>" +
      '<div class="campo"><label for="rotate" class="pequeno">' + P.orientacao + "</label>" + seletorRotacao("rotate", f.rotate, "data-campo") + "</div>" +
      (f.ocr ? "" : '<span class="dica">' + P.ocrDesligado + "</span>") +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("documento", "p") + P.resultado + "</div>" +
      caixa("relatorio", P.relatorio) +
      caixa("porPagina", P.porPagina) +
      "</div></div>";
    return html;
  }

  function seletorRotacao(id, valor, atributo) {
    return '<select id="' + id + '" class="entrada" ' + atributo + '="rotate">' +
      X.rotacoes.map((o) => '<option value="' + o[0] + '"' + (o[0] === valor ? " selected" : "") + ">" + o[1] + "</option>").join("") +
      "</select>";
  }

  T.procurar = function () {
    const e = App.estado;
    const f = e.form;
    return '<div class="tela"><div class="tela-corpo" data-rolagem="procurar"><div class="coluna formulario">' +
      '<div class="cabecalho"><img src="' + App.ICONE + '" alt=""><div><h1>' + P.titulo + "</h1>" +
      '<p class="sub">' + P.sub + "</p></div></div>" +
      campoTermo(f, e.erros) + campoPasta(f, e.erros) + campoDestino(f, e.erros) + campoOcr(f, e.erros) +
      maisOpcoes(f, e.maisOpcoes, e.erros) +
      "</div></div>" +
      '<div class="barra-acoes"><div class="coluna">' +
      '<button class="botao primario grande" id="btn-extrair" data-acao="extrair">' + P.extrair + "</button>" +
      '<button class="botao grande" id="btn-revisar" data-acao="revisar">' + I("lista") + P.revisar + "</button>" +
      '<button class="botao texto link-lista" id="btn-abrir-lista" data-acao="abrirLista">' + I("documento", "p") +
      P.abrirLista + "</button>" +
      "</div></div></div>";
  };

  /* Sugestões do histórico, desenhadas sem refazer a tela (o foco fica no campo) */
  T.sugestoes = function () {
    const e = App.estado;
    const s = e.sugestao;
    ["termo", "pasta", "destino"].forEach((campo) => {
      const raiz = document.getElementById("sug-" + campo + "-raiz");
      if (raiz) raiz.innerHTML = "";
      const entrada = document.getElementById(campo);
      if (entrada) entrada.setAttribute("aria-expanded", "false");
    });
    if (!s || !s.itens.length) return;
    const raiz = document.getElementById("sug-" + s.campo + "-raiz");
    if (!raiz) return;
    const termos = s.campo === "termo";
    raiz.innerHTML = '<div class="sugestoes" role="listbox" id="sug-' + s.campo + '">' +
      s.itens.map((item, i) => {
        const indisponivel = !termos && !App.pastaExiste(item);
        return '<div role="option" id="sug-' + s.campo + "-" + i + '" data-acao="escolherSugestao" data-i="' + i + '" ' +
          'aria-selected="' + (i === s.indice) + '"' + (indisponivel ? ' class="indisponivel" aria-disabled="true"' : "") + ">" +
          I(termos ? "historico" : "pasta", "p") + "<span>" + esc(item) + "</span>" +
          (indisponivel ? '<span class="dica" style="margin-left:auto">' + P.naoEncontrada + "</span>" : "") + "</div>";
      }).join("") +
      '<div class="rodape"><span>' + (termos ? P.termosRecentes : P.pastasRecentes) + "</span>" +
      '<button class="botao texto" data-acao="apagarHistorico">' + P.apagarHistorico + "</button></div></div>";
    const entrada = document.getElementById(s.campo);
    if (entrada) {
      entrada.setAttribute("aria-expanded", "true");
      if (s.indice >= 0) entrada.setAttribute("aria-activedescendant", "sug-" + s.campo + "-" + s.indice);
      else entrada.removeAttribute("aria-activedescendant");
    }
  };

  /* ---------- Andamento ---------- */

  const N = X.andamento;
  const ETAPAS = X.etapas;

  function tituloAndamento(x) {
    const f = x.form || {};
    if (x.tipo === "preparar") return [trocar(N.preparando, { pasta: esc(x.pasta) }), N.preparandoSub];
    if (x.tipo === "conferir") return [trocar(N.conferindo, { lista: esc(x.lista) }), N.conferindoSub];
    if (x.tipo === "gravar") return [trocar(N.gravando, { paginas: App.contar(x.marcadas, W.paginaMarcada) }), trocar(N.em, { pasta: esc(f.destino) })];
    return [trocar(N.procurando, { termo: esc(f.termo) }),
      trocar(N.em, { pasta: esc(f.pasta) }) + (f.ocr ? " · " + N.comEscaneadas : "")];
  }

  /* As partes que mudam durante a execução. A tela é desenhada uma vez; depois, só estas. */
  function partesAndamento(x) {
    const unidade = x.tipo === "preparar" ? W.pagina : W.pdf;
    const etapas = ETAPAS[x.tipo].map((rotulo, i) => {
      if (i < x.etapa) return '<li class="feita">' + I("certo", "p") + rotulo + (i === 0 && x.total && x.tipo !== "conferir" && x.tipo !== "gravar" ? " (" + num(x.total) + ")" : "") + "</li>";
      if (i > x.etapa) return "<li>" + I("relogio", "p") + rotulo + "</li>";
      return '<li class="atual" aria-current="step">' + Icone.svg("carregando", "p girando") + (x.parando ? N.parando : rotulo) + "</li>";
    }).join("");

    let lendo = "";
    if (x.parando) {
      lendo = '<div class="alerta info">' + I("info") + '<div class="titulo">' + N.parandoTitulo + '</div><div class="corpo">' +
        (x.tipo === "preparar" ? N.parandoPreparar : N.parandoCorpo) + "</div></div>";
    } else if (x.vias.length) {
      lendo = '<div class="cartao"><div class="cartao-titulo">' + I("escaneada", "p") + N.lendo + '</div><div class="lendo">' +
        x.vias.map((v) => '<div class="lendo-linha"><div><span>' + esc(v.arquivo.caminho) + '</span><span class="muted">' +
          trocar(N.paginaDe, { n: num(v.pagina), total: num(v.arquivo.paginas) }) + "</span></div>" +
          '<div class="barra fina"><i style="width:' + Math.round((v.pagina / v.arquivo.paginas) * 100) + '%"></i></div></div>').join("") +
        "</div></div>";
    }

    let achadas = "";
    if (x.tipo === "extrair" || x.tipo === "revisar") {
      const aprox = x.encontradas.filter((a) => a.tipo === "aprox").length;
      achadas = '<div class="encontradas-ate-agora">' + I("busca") + "<span><b>" + num(x.encontradas.length) + "</b> " +
        W.paginaEncontrada[x.encontradas.length === 1 ? 0 : 1] + " " + N.ateAgora +
        (aprox ? " · " + App.contar(aprox, W.aproximada) : "") + "</span></div>";
    }

    const botao = x.parando
      ? '<button class="botao grande" disabled id="btn-parar">' + Icone.svg("carregando", "girando") + N.parando + "</button>"
      : '<button class="botao grande" id="btn-parar" data-acao="parar">' + I("parar") + N.parar + "</button>";

    return {
      etapas, lendo, achadas, botao,
      contagem: x.etapa === 0 ? (x.tipo === "conferir" || x.tipo === "gravar" ? N.lendoLista : N.procurandoPdfs) : trocar(N.contagem, { n: num(x.feitos), total: App.contar(x.total, unidade) }),
      restante: x.parando ? N.parandoRestante : App.tempoRestante(x),
    };
  }

  T.andamento = function () {
    const x = App.estado.execucao;
    if (!x) return "";
    const [titulo, sub] = tituloAndamento(x);
    const p = partesAndamento(x);
    x.partes = p;
    const parte = (nome) => '<div data-parte="' + nome + '">' + p[nome] + "</div>";
    const dica = x.tipo === "preparar" ? N.dicaPreparar : x.tipo === "revisar" || x.tipo === "conferir" ? N.dicaNada : N.dicaExtrair;
    return '<div class="tela"><div class="tela-corpo"><div class="coluna">' +
      '<div class="andamento-topo"><h1>' + titulo + '</h1><p class="sub">' + sub + "</p></div>" +
      '<ol class="etapas" aria-label="' + N.etapas + '" data-parte="etapas">' + p.etapas + "</ol>" +
      '<div><div class="andamento-total"><b data-parte="contagem">' + p.contagem + '</b><span class="muted pequeno" data-parte="restante">' +
      p.restante + "</span></div>" +
      '<div class="barra' + (x.parando ? " parando" : "") + '" id="barra-andamento" role="progressbar" aria-label="' + N.rotulo +
      '" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(App.fracao(x) * 100) + '"><i style="width:' +
      (App.fracao(x) * 100).toFixed(1) + '%"></i></div></div>' +
      parte("lendo") + parte("achadas") + "</div></div>" +
      '<div class="barra-acoes"><div class="coluna"><span data-parte="botao">' + p.botao + '</span><span class="dica">' + N.escPara + " " + dica +
      "</span></div></div></div>";
  };

  /* Troca só o que mudou, uma vez por quadro: a janela continua respondendo (US2, cenário 5). */
  T.atualizarAndamento = function (x) {
    const barra = document.getElementById("barra-andamento");
    if (!barra) return;
    const p = partesAndamento(x);
    Object.keys(p).forEach((nome) => {
      if (x.partes[nome] === p[nome]) return;
      const el = document.querySelector('[data-parte="' + nome + '"]');
      if (el) el.innerHTML = p[nome];
    });
    x.partes = p;
    const pct = App.fracao(x) * 100;
    barra.classList.toggle("parando", x.parando);
    barra.setAttribute("aria-valuenow", String(Math.round(pct)));
    barra.firstElementChild.style.width = pct.toFixed(1) + "%";
  };

  /* ---------- Resumo ---------- */

  const R = X.resumo;
  const LINHAS = 5; // linhas à mostra antes do "ver todos"

  /* Os itens de uma lista do resumo, com "… e mais N" até a pessoa pedir todos. */
  function itensDoResumo(nome, itens, desenhar, limite) {
    const linhas = limite || LINHAS;
    const todos = App.estado.resumoVerTodos[nome];
    const mostrar = todos ? itens : itens.slice(0, linhas);
    return "<ul>" + mostrar.map((n) => "<li>" + desenhar(n) + "</li>").join("") +
      (mostrar.length < itens.length ? "<li>" + trocar(R.maisN, { n: num(itens.length - linhas) }) +
        ' <button class="botao texto" data-acao="verTodos" data-lista="' + nome + '" id="ver-todos-' + nome + '">' +
        R.verTodos + "</button></li>" : "") + "</ul>";
  }

  function listaNaoVerificados(r) {
    if (!r.naoVerificados.length) return "";
    return '<div class="alerta erro" id="nao-verificados">' + I("erro") + '<div class="titulo">' +
      App.contar(r.naoVerificados.length, W.naoVerificado) + "</div>" +
      '<div class="corpo">' + R.naoVerificadosCorpo + "</div>" +
      itensDoResumo("naoVerificados", r.naoVerificados, (n) => esc(n.arquivo) + " — " + esc(n.motivo)) + "</div>";
  }

  function listaFalhasOcr(r) {
    if (!r.falhasOcr.length) return "";
    return '<div class="alerta erro" id="falhas-ocr">' + I("erro") + '<div class="titulo">' +
      App.contar(r.falhasOcr.length, W.falhaOcr) + "</div>" +
      '<div class="corpo">' + R.falhasOcrCorpo + "</div>" +
      itensDoResumo("falhasOcr", r.falhasOcr,
        (n) => esc(n.arquivo) + " — " + trocar(R.pagina, { n: num(n.pagina) })) + "</div>";
  }

  /* Cada PDF gerado abre no leitor de PDF (FR-010). */
  function listaGerados(r) {
    if (!r.gerados.length) return "";
    return '<div class="cartao" id="gerados"><div class="cartao-titulo">' + I("documento", "p") + R.gerados +
      " (" + num(r.gerados.length) + ")</div>" +
      itensDoResumo("gerados", r.gerados.map((g, i) => Object.assign({ i }, g)), (g) =>
        '<button class="botao texto" data-acao="abrirGerado" data-i="' + g.i + '" id="gerado-' + g.i + '" title="' +
        esc(g.caminho) + '">' + esc(g.nome) + "</button>") + "</div>";
  }

  function caminhoResultado(r) {
    if (!r.destinoFinal) return "";
    return '<div class="caminho-resultado">' + I("pasta", "p") + "<span>" + R.resultadoEm + ' <span class="mono">' +
      esc(r.destinoFinal) + "</span></span></div>";
  }

  function avisoEscaneadas(r) {
    if (r.ocr || !r.semTexto) return "";
    if (r.execucao !== "extrair" && r.execucao !== "revisar") return "";
    return '<div class="alerta aviso" id="aviso-escaneadas" style="border-width:1px 1px 1px 5px">' + I("aviso", "g") +
      '<div class="titulo">' + trocar(R.semTextoTitulo, { paginas: App.contar(r.semTexto, W.pagina) }) + "</div>" +
      '<div class="corpo">' + trocar(R.semTextoCorpo, { pdfs: App.contar(r.arquivosSemTexto, W.pdf) }) + "</div>" +
      '<div class="acoes"><button class="botao primario" id="btn-de-novo-ocr" data-acao="deNovoComOcr">' + R.deNovoOcr +
      '</button><span class="dica">' + R.deNovoOcrDica + "</span></div></div>";
  }

  /* A busca aproximada ficou desligada por causa do termo ou do modo (a mesma regra do terminal). */
  function avisoAproximada(r) {
    const texto = r.aproxDesligada === "short_term" ? R.aproxDesligadaCurta : r.aproxDesligada ? R.aproxDesligadaExata : "";
    return texto ? '<div class="alerta info">' + I("info") + '<div class="corpo">' + texto + "</div></div>" : "";
  }

  function numeros(r) {
    const ap = r.encontradas.filter((a) => a.tipo === "aprox").length;
    const ex = r.encontradas.length - ap;
    const cartao = (numero, texto) => '<div class="cartao numero"><b>' + numero + "</b><span>" + texto + "</span></div>";
    return '<div class="numeros">' +
      cartao(num(r.pdfs), trocar(R.verificados, { paginas: App.contar(r.paginas, W.pagina) }) +
        (r.semTexto && !r.ocr ? " (" + trocar(R.semTextoEntre, { n: num(r.semTexto) }) + ")" : "")) +
      cartao(num(r.encontradas.length), W.paginaEncontrada[r.encontradas.length === 1 ? 0 : 1] +
        (r.encontradas.length ? " · " + (ap ? trocar(R.exatasAprox, { exatas: num(ex), aprox: num(ap) }) : R.todasExatas) : "")) +
      (r.ocr
        ? cartao(num(r.ocrLidas), trocar(R.ocrLidas, { motor: esc(X.motoresCurtos[r.motor] || r.motor) }) +
          (r.ocrCache ? " · " + trocar(R.ocrGuardadas, { n: num(r.ocrCache) }) : ""))
        : r.execucao === "gravar" ? "" : cartao("—", R.ocrNaoIncluidas)) + "</div>";
  }

  function heroi(classe, icone, titulo, sub) {
    const selo = { "": "selo", neutro: "selo neutro", interrompido: "selo aviso" }[classe];
    return '<div class="cartao heroi ' + classe + '"><div class="' + selo + '">' + I(icone, "g") + '</div><div><h1 id="titulo-resumo">' +
      titulo + '</h1><p class="sub">' + sub + "</p></div></div>";
  }

  T.resumo = function () {
    const r = App.estado.resultado;
    if (!r) return "";
    const f = r.form;
    const onde = "“" + esc(f.termo) + "” " + (r.lista ? trocar(R.naLista, { lista: esc(r.lista) }) : trocar(N.em, { pasta: esc(f.pasta) }));
    const marcadas = r.execucao === "gravar";
    const tempo = " · " + trocar(R.terminouEm, { tempo: App.duracao(r.duracao) });
    const avisos = avisoDaLista(r.avisoLista) + avisoAproximada(r) + listaNaoVerificados(r) + listaFalhasOcr(r);
    const botaoNova = (principal) => '<button class="botao grande' + (principal ? " primario" : "") +
      '" data-acao="novaBusca" id="btn-nova">' + R.novaBusca + "</button>";
    const botaoPasta = (principal) => r.destinoFinal
      ? '<button class="botao grande' + (principal ? " primario" : "") + '" data-acao="abrirPastaResultado" id="btn-abrir-pasta">' +
        I("pastaAbrir") + R.abrirPasta + "</button>" : "";
    const botaoRelatorio = r.relatorio
      ? '<button class="botao grande" data-acao="abrirRelatorio" id="btn-relatorio">' + R.abrirRelatorio + "</button>" : "";
    /* Uma revisão parada ainda tem o que revisar; depois de extrair, a lista continua ali. */
    const botaoLista = (principal) => {
      if (!marcadas && !(r.linhas && r.linhas.length)) return "";
      if (marcadas && !App.estado.lista) return "";
      return '<button class="botao grande' + (principal && !r.destinoFinal ? " primario" : "") + '" data-acao="' +
        (marcadas ? "voltarLista" : "listaParcial") + '" id="btn-lista">' + I("lista") +
        (marcadas ? R.voltarLista : trocar(R.revisarParcial, { paginas: App.contar(r.linhas.length, W.paginaEncontrada) })) + "</button>";
    };
    let corpo;
    let acoes;

    if (r.tipo === "semPdfs") {
      corpo = heroi("neutro", "pasta", R.semPdfs, esc(f.pasta)) +
        (f.subpastas ? '<div class="alerta info">' + I("info") + '<div class="corpo">' + R.semPdfsDica + "</div></div>"
          : '<div class="alerta info">' + I("info") + '<div class="titulo">' + R.subpastasTitulo + "</div>" +
            '<div class="corpo">' + R.subpastasCorpo + '</div><div class="acoes">' +
            '<button class="botao primario" data-acao="deNovoComSubpastas" id="btn-subpastas">' + R.deNovoSubpastas + "</button></div></div>");
      acoes = botaoNova(f.subpastas);
    } else if (r.tipo === "nada") {
      const grafia = { tolerante: R.grafiaTolerante, exata: R.grafiaExata, regex: R.grafiaRegex }[f.modo];
      corpo = heroi("neutro", "busca", R.nada, onde + tempo) + avisoEscaneadas(r) + numeros(r) + avisos +
        '<div class="alerta info">' + I("info") + '<div class="titulo">' + R.grafiaTitulo + '</div><div class="corpo">' + grafia + "</div></div>";
      acoes = botaoNova(r.ocr || !r.semTexto);
    } else if (r.tipo === "interrompida") {
      corpo = heroi("interrompido", "aviso", R.interrompida, r.gerados.length ? R.interrompidaSub : R.interrompidaNada) + numeros(r) + avisos +
        listaGerados(r) + caminhoResultado(r);
      acoes = botaoPasta(true) + botaoRelatorio + botaoLista(true) + '<span class="espaco"></span>' + botaoNova(!r.destinoFinal && !botaoLista(true));
    } else if (r.tipo === "naoGravou") {
      corpo = heroi("interrompido", "aviso", R.naoGravou, R.naoGravouSub) + numeros(r) + avisos;
      acoes = botaoNova(true);
    } else {
      const aprox = r.encontradas.filter((a) => a.tipo === "aprox");
      const contarPdfs = (itens) => App.contar(new Set(itens.map((a) => a.arquivo)).size, W.pdf);
      corpo = heroi("", "certo", trocar(R.extraidas, { paginas: App.contar(r.paginasGravadas, W.paginaExtraida),
        pdfs: App.contar(r.pdfsGravados, W.pdf) }), onde + (r.ocr || marcadas ? "" : " · " + R.semEscaneadas) + tempo) +
        avisoEscaneadas(r) + numeros(r) +
        (aprox.length ? '<div class="alerta aviso" id="aviso-aproximadas">' + I("aviso") + '<div class="titulo">' +
          trocar(R.aproxTitulo, { paginas: App.contar(aprox.length, W.paginaAprox), pdfs: contarPdfs(aprox) }) + "</div>" +
          '<div class="corpo">' + R.aproxCorpo + "</div></div>" : "") +
        avisos + listaGerados(r) + caminhoResultado(r);
      acoes = botaoPasta(marcadas || r.ocr || !r.semTexto) + botaoRelatorio + botaoLista(false) + '<span class="espaco"></span>' + botaoNova(false);
    }

    return '<div class="tela"><div class="tela-corpo" data-rolagem="resumo"><div class="coluna">' + corpo + "</div></div>" +
      '<div class="barra-acoes"><div class="coluna">' + acoes + "</div></div></div>";
  };

  /* ---------- Lista com a página ao lado ---------- */

  const V = X.lista;
  const etiquetaTipo = App.linhas.etiquetaTipo;

  /* Página desenhada (fictícia). No aplicativo, é a página do PDF desenhada de verdade. */
  function paginaDesenhada(a) {
    const p = D.pagina(a);
    const linhas = [];
    for (let i = 0; i < p.linhas; i++) {
      linhas.push('<div class="l" style="width:' + (55 + ((i * 37) % 45)) + '%"></div>');
      if (i === 2) linhas.push('<div><span class="rotulo-doc">' + p.rotulo + '</span> <mark>' + esc(a.trecho) + "</mark></div>");
      if (i === 5 && p.grade) linhas.push('<div class="grade">' + "<i></i>".repeat(24) + "</div>");
    }
    return '<div class="zoom-alvo"><div class="pagina' + (p.escaneada ? " escaneada" : "") + '" role="img" aria-label="Página ' +
      a.pagina + " de " + esc(App.nomeArquivo(a.arquivo)) + ', com o trecho destacado">' +
      '<div class="topo"><span>' + esc(p.topo[0]) + "</span><span>" + esc(p.topo[1]) + "</span></div>" +
      '<div class="titulo-doc">' + esc(p.titulo) + "</div>" + linhas.join("") + "</div></div>";
  }

  /* Zoom: −, valor, + e "Ajustar à largura". O valor e os limites são acertados depois de desenhar
     (App.vistas.ajustar), porque "Ajustar" depende da largura da janela. */
  function zoomControles(vista, prefixo, comTexto) {
    return '<div class="zoom" role="group" aria-label="Zoom da página">' +
      '<button class="botao so-icone" data-acao="zoom" data-vista="' + vista + '" data-passo="-1" id="' + prefixo + '-zoom-menos" ' +
      'title="Diminuir (−)" aria-label="Diminuir o zoom">' + I("menos", "p") + "</button>" +
      '<output class="zoom-valor" data-vista="' + vista + '" aria-live="polite"></output>' +
      '<button class="botao so-icone" data-acao="zoom" data-vista="' + vista + '" data-passo="1" id="' + prefixo + '-zoom-mais" ' +
      'title="Aumentar (+)" aria-label="Aumentar o zoom">' + I("mais", "p") + "</button>" +
      '<button class="botao zoom-ajustar' + (comTexto ? "" : " so-icone") + '" data-acao="zoomAjustar" data-vista="' + vista + '" id="' +
      prefixo + '-zoom-ajustar" title="Ajustar à largura (0)" aria-label="Ajustar à largura" aria-pressed="false">' +
      I("ajustar", "p") + (comTexto ? '<span>Ajustar<span class="some-estreito"> à largura</span></span>' : "") + "</button></div>";
  }

  function previa(l) {
    const a = l.itens[l.atual];
    if (!a) return '<aside class="previa"><div class="previa-pagina"><p class="muted pequeno">Nenhuma página.</p></div></aside>';
    const visiveis = App.linhas.visiveis(l);
    const pos = visiveis.indexOf(l.atual);
    return '<aside class="previa" aria-label="Página encontrada">' +
      '<div class="previa-cabeca"><b>' + esc(App.nomeArquivo(a.arquivo)) + "</b>" +
      '<span class="muted">' + esc(App.pastaDoArquivo(a.arquivo)) + " · página " + a.pagina + "</span>" +
      '<span style="margin-top:4px">' + etiquetaTipo(a) + "</span></div>" +
      '<div class="vista-barra">' + zoomControles("previa", "previa", false) +
      '<button class="botao" data-acao="ampliar" id="btn-ampliar" title="Ver a página grande (Enter)">' + I("ampliar", "p") + "Ampliar</button></div>" +
      '<div class="previa-pagina vista-caixa" data-vista="previa" data-rolagem="previa" id="vista-previa" tabindex="0" ' +
      'aria-label="Página. + e − mudam o zoom; arraste para mover">' + paginaDesenhada(a) + "</div>" +
      '<div class="previa-pe">' +
      '<button class="botao" data-acao="previaAnterior" id="btn-anterior" aria-label="Anterior" title="Página encontrada anterior"' +
      desligado(pos <= 0) + ">" + I("setaEsq", "p") + '<span class="some-estreito">Anterior</span></button>' +
      '<button class="botao" data-acao="abrirPdf" id="btn-abrir-pdf" title="Abre o PDF inteiro no leitor de PDF">' + I("abrir", "p") + "Abrir o PDF</button>" +
      '<button class="botao" data-acao="previaProxima" id="btn-proxima" aria-label="Próxima" title="Próxima página encontrada"' +
      desligado(pos >= visiveis.length - 1) + '><span class="some-estreito">Próxima</span>' + I("seta", "p") + "</button>" +
      "</div></aside>";
  }

  /* Página ampliada: janela centrada por cima da lista, com zoom e as mesmas setas da prévia. */
  T.ampliada = function () {
    const l = App.estado.lista;
    const a = l.itens[l.atual];
    if (!a) return "";
    const ver = l.modo === "ver";
    const visiveis = App.linhas.visiveis(l);
    const pos = visiveis.indexOf(l.atual);
    const nome = esc(App.nomeArquivo(a.arquivo));
    return '<div class="veu veu-vista">' +
      '<div class="visualizador" role="dialog" aria-modal="true" aria-labelledby="vis-titulo">' +
      '<div class="vis-cabeca"><div class="vis-info"><h2 id="vis-titulo">' + nome + "</h2>" +
      '<span class="muted">' + esc(App.pastaDoArquivo(a.arquivo)) + " · página " + a.pagina + "</span>" + etiquetaTipo(a) + "</div>" +
      '<button class="botao so-icone texto" data-acao="fecharAmpliada" id="amp-fechar" title="Fechar (Esc)" aria-label="Fechar">' +
      I("fechar") + "</button></div>" +
      '<div class="vis-caixa vista-caixa" data-vista="ampliada" data-rolagem="ampliada" id="vista-ampliada" tabindex="0" ' +
      'aria-label="Página ' + a.pagina + " de " + nome + '. + e − mudam o zoom; setas ← e → trocam de página">' + paginaDesenhada(a) + "</div>" +
      '<div class="vis-pe">' +
      '<button class="botao" data-acao="previaAnterior" id="amp-anterior" title="Página encontrada anterior (←)"' + desligado(pos <= 0) + ">" +
      I("setaEsq", "p") + "Anterior</button>" +
      '<span class="vis-posicao">' + num(pos + 1) + " de " + num(visiveis.length) + "</span>" +
      '<button class="botao" data-acao="previaProxima" id="amp-proxima" title="Próxima página encontrada (→)"' + desligado(pos >= visiveis.length - 1) + ">" +
      "Próxima" + I("seta", "p") + "</button>" +
      '<span class="espaco"></span>' + zoomControles("ampliada", "amp", true) + '<span class="espaco"></span>' +
      (ver ? "" : '<label class="marcar vis-marcar"><input type="checkbox" data-acao="marcarLinha" data-i="' + l.atual + '" id="amp-marcar"' +
        marcado(a.marcada) + "> Extrair esta página</label>") +
      '<button class="botao" data-acao="abrirPdf" id="amp-abrir-pdf" title="Abre o PDF inteiro no leitor de PDF">' + I("abrir", "p") + "Abrir o PDF</button>" +
      "</div></div></div>";
  };

  /* O que falta saber antes de extrair: linhas da lista que não valem, PDFs não verificados e
     páginas sem texto. Numa caixa baixa, que rola, para a lista continuar à vista. */
  function avisosDaLista(l) {
    const r = l.resultado;
    const html = r ? avisoDaLista(r.avisoLista, 3) + listaNaoVerificados(r) + listaFalhasOcr(r) + avisoEscaneadas(r) + avisoAproximada(r) : "";
    return html ? '<div class="lista-avisos" id="lista-avisos" tabindex="0" role="region" aria-label="' + V.avisos +
      '" data-rolagem="avisos">' + html + "</div>" : "";
  }

  /* As linhas que não serão extraídas, com o motivo (FR-018). */
  function avisoDaLista(aviso, limite) {
    const itens = !aviso ? [] : aviso.invalid.map((n) => trocar(V.invalida, { linhas: linhasDe(n), motivo: esc(n.detail) }) +
        (n.file ? " (" + esc(App.nomeArquivo(n.file)) + ")" : ""))
      .concat(aviso.unconfirmed.map((n) => trocar(n.page ? V.naoConfere : V.naoConfereArquivo, { linhas: linhasDe(n),
        arquivo: esc(App.nomeArquivo(n.file)), n: esc(n.page), motivo: X.naoConfere[n.reason] || esc(n.detail) })));
    if (!itens.length) return "";
    const linhas = aviso.invalid.concat(aviso.unconfirmed).reduce((n, a) => n + a.lines.length, 0);
    return '<div class="alerta aviso" id="aviso-lista">' + I("aviso") + '<div class="titulo">' + App.contar(linhas, W.linhaForaDaLista) +
      "</div>" + itensDoResumo("avisoLista", itens, (t) => t, limite) + "</div>";
  }

  function linhasDe(n) {
    return (n.lines.length === 1 ? V.linha : V.linhas) + " " + n.lines.map(num).join(", ");
  }

  /* As partes que mudam ao marcar e desmarcar: a tela não é desenhada de novo. */
  T.atualizarLista = function () {
    const l = App.estado.lista;
    const marcadas = l.itens.reduce((n, a) => n + (a.marcada ? 1 : 0), 0);
    const contagem = document.getElementById("lista-contagem");
    if (!contagem) return; // só para ver
    contagem.textContent = trocar(V.marcadas, { n: num(marcadas), total: num(l.itens.length) });
    const extrair = document.getElementById("btn-extrair-marcadas");
    extrair.textContent = !marcadas ? V.nenhumaMarcada : marcadas === 1 ? V.extrairUma : trocar(V.extrairVarias, { n: num(marcadas) });
    extrair.title = marcadas ? "" : V.marqueUma;
    [extrair, document.getElementById("btn-salvar-lista")].forEach((b) => {
      if (marcadas) b.removeAttribute("aria-disabled");
      else b.setAttribute("aria-disabled", "true");
    });
    document.getElementById("dica-marcar").textContent = marcadas ? "" : V.marqueUma;
  };

  T.lista = function () {
    const l = App.estado.lista;
    const ver = l.modo === "ver";
    const total = l.itens.length;
    const aprox = l.itens.filter((a) => a.tipo === "aprox").length;
    const entre = "“" + esc(l.termo) + "”";

    let titulo;
    let sub;
    if (l.modo === "excel") {
      titulo = trocar(V.tituloLista, { nome: esc(l.nome) });
      sub = entre + " · " + (total ? App.contar(total, W.paginaConfere) : V.nenhumaConfere) +
        (l.pasta ? " · " + trocar(N.em, { pasta: esc(l.pasta) }) : "");
    } else if (ver) {
      titulo = App.contar(total, W.paginaExtraida);
      sub = V.soVer;
    } else {
      titulo = App.contar(total, W.paginaEncontrada);
      sub = entre + " · " + V.desmarque;
    }

    const segmento = (filtro, rotulo, n) => '<button data-acao="filtro" data-filtro="' + filtro + '" id="filtro-' + filtro +
      '" aria-pressed="' + (l.filtro === filtro) + '">' + rotulo + " (" + num(n) + ")</button>";
    const filtros = aprox ? '<div class="segmentos" role="group" aria-label="' + V.mostrar + '">' +
      segmento("todas", V.todas, total) + segmento("aprox", V.soAprox, aprox) + "</div>" : "";

    const texto = (acao, id, rotulo) => '<button class="botao texto" data-acao="' + acao + '" id="' + id + '">' + rotulo + "</button>";
    const lote = ver || !total ? "" : '<div class="lista-lote">' +
      texto("marcarTodas", "btn-marcar-todas", V.marcarTodas) + texto("desmarcarTodas", "btn-desmarcar-todas", V.desmarcarTodas) +
      (aprox ? texto("desmarcarAprox", "btn-desmarcar-aprox", V.desmarcarAprox) : "") +
      '<span class="contagem" id="lista-contagem" aria-live="polite"></span></div>';

    let acoes;
    if (ver) {
      acoes = '<button class="botao primario" data-acao="voltarResumo" id="btn-voltar-resumo">' + I("setaEsq", "p") + V.voltarResumo + "</button>" +
        (App.estado.resultado.destinoFinal ? '<button class="botao" data-acao="abrirPastaResultado" id="btn-abrir-pasta">' +
          I("pastaAbrir", "p") + R.abrirPasta + "</button>" : "");
    } else {
      acoes = (total ? '<button class="botao primario" data-acao="extrairMarcadas" id="btn-extrair-marcadas" aria-describedby="dica-marcar"></button>' +
        '<button class="botao" data-acao="salvarLista" id="btn-salvar-lista">' + I("salvar", "p") + V.salvar + "</button>" : "") +
        '<span class="dica" id="dica-marcar"></span><span class="espaco"></span>' + texto("fecharLista", "btn-fechar-lista", V.fechar);
    }
    const destino = ver || !total ? "" : '<div class="lista-destino">' + I("pasta", "p") + "<span>" + V.destino + ' <span class="mono" id="lista-destino">' +
      esc(App.estado.form.destino || V.semDestino) + "</span></span>" +
      '<button class="botao texto" data-acao="escolherPasta" data-alvo="destino" id="btn-trocar-destino">' + V.trocar + "</button></div>";

    return '<div class="tela"><div class="divisao sem-previa"><div class="lista-painel">' +
      '<div class="lista-cabeca"><div><h1 id="titulo-lista">' + titulo + '</h1><p class="muted pequeno">' + sub + "</p></div>" + filtros + "</div>" +
      avisosDaLista(l) + lote + App.linhas.html(l) + destino +
      '<div class="lista-acoes">' + acoes + "</div></div></div></div>";
  };

  /* ---------- Páginas escaneadas ---------- */

  T.escaneadas = function () {
    const s = App.estado.escaneadas;
    const est = s.estimativa;
    let bloco = "";
    if (est === "calculando") {
      bloco = '<div class="alerta info">' + Icone.svg("carregando", "girando") + '<div class="titulo">Calculando…</div>' +
        '<div class="corpo">Contando as páginas escaneadas que ainda não foram lidas.</div></div>';
    } else if (est && est.tipo === "nenhuma") {
      bloco = '<div class="alerta ok">' + I("certoCirculo") + '<div class="titulo">Nenhuma página escaneada nesta pasta</div>' +
        '<div class="corpo">Todas as páginas têm texto. As buscas aqui já são rápidas.</div></div>';
    } else if (est && est.tipo === "pronta") {
      bloco = '<div class="alerta ok">' + I("certoCirculo") + '<div class="titulo">Pasta pronta</div>' +
        '<div class="corpo">As ' + num(est.total) + " páginas escaneadas já foram lidas. As buscas nesta pasta com “Incluir páginas escaneadas” vão sair rápidas.</div></div>";
    } else if (est && est.tipo === "parada") {
      bloco = '<div class="alerta aviso">' + I("aviso") + '<div class="titulo">Parado: ' + num(est.lidas) + " de " + num(est.faltavam) + " páginas lidas</div>" +
        '<div class="corpo">O que foi lido fica guardado. Preparar de novo continua de onde parou.</div>' +
        '<div class="acoes"><button class="botao primario" data-acao="preparar" id="btn-preparar">Continuar preparando</button></div></div>';
    } else if (est) {
      bloco = '<div class="alerta info">' + I("info") + '<div class="titulo">' + num(est.faltam) + " páginas ainda não lidas · cerca de " +
        est.minutos + " min</div>" +
        '<div class="corpo">' + (est.prontas ? num(est.prontas) + " páginas desta pasta já estão prontas. " : "") +
        "Dá para continuar usando o computador; dá para parar e continuar depois sem perder o que foi lido.</div>" +
        (est.adiado ? '<div class="acoes"><span class="dica">Nada foi lido.</span><button class="botao primario" data-acao="preparar" id="btn-preparar">Preparar agora</button></div>'
          : '<div class="acoes"><button class="botao primario" data-acao="preparar" id="btn-preparar">Preparar agora</button>' +
            '<button class="botao" data-acao="agoraNao" id="btn-agora-nao">Agora não</button></div>') + "</div>";
    }

    const cache = s.cacheMb;
    return '<div class="tela"><div class="tela-corpo" data-rolagem="escaneadas"><div class="coluna">' +
      '<div class="andamento-topo"><h1>Preparar uma pasta</h1><p class="muted">Leia antes as páginas escaneadas de uma pasta, ' +
      "por exemplo no fim do dia, para as buscas seguintes saírem rápidas. As buscas continuam precisando de “Incluir páginas escaneadas”.</p></div>" +
      '<div class="cartao" style="display:grid;gap:12px">' +
      '<div class="campo"><label for="pasta-escaneadas">Pasta dos PDFs</label><div class="linha-entrada">' +
      '<input id="pasta-escaneadas" class="entrada" data-local="pastaEscaneadas" value="' + esc(s.pasta) + '">' +
      '<button class="botao" data-acao="escolherPasta" data-alvo="escaneadas" id="btn-escolher-escaneadas">' + I("pasta") + "Escolher…</button></div>" +
      '<label class="marcar"><input type="checkbox" id="subpastas-escaneadas" data-local="subpastasEscaneadas"' + marcado(s.subpastas) +
      "><span>Incluir subpastas</span></label></div>" + bloco + "</div>" +
      '<div class="cartao"><div class="cartao-titulo" style="justify-content:space-between"><span style="display:flex;gap:8px;align-items:center">' +
      I("documento", "p") + "Texto já lido, guardado neste computador</span>" +
      '<button class="botao" data-acao="apagarCache" id="btn-apagar-cache"' + desligado(!cache) + ">" + I("lixeira", "p") + "Apagar…</button></div>" +
      '<div class="tabela-simples"><table class="tabela"><thead><tr><th>Motor</th><th>Situação</th><th class="num">Espaço</th></tr></thead><tbody>' +
      "<tr><td>Windows</td><td>em uso</td><td class=\"num\">" + (cache ? num(Math.round(cache)) + " MB" : "vazio") + "</td></tr>" +
      '<tr><td>RapidOCR</td><td class="fraco">não instalado</td><td class="num fraco">—</td></tr></tbody></table></div>' +
      '<p class="dica" style="margin-top:8px">Limite: ' + esc(App.estado.prefs.cacheMax) + " (muda nas Preferências). Ao passar do limite, sai o texto usado há mais tempo.</p></div>" +
      "</div></div></div>";
  };

  /* ---------- Preferências ---------- */

  function estadoValor(chave) {
    const p = App.estado.prefs;
    const igual = String(p[chave]) === String(App.PREFS_PADRAO[chave]);
    return '<span class="estado-valor">' + (igual ? "padrão" : 'alterado · <button class="botao texto" data-acao="voltarPadrao" data-chave="' +
      chave + '" id="padrao-' + chave + '">voltar ao padrão</button>') + "</span>";
  }

  function linhaPref(chave, rotulo, descricao, controle) {
    const erro = App.estado.prefErros[chave];
    return '<div class="pref-linha"><label class="rotulo" for="pref-' + chave + '">' + rotulo + "</label>" +
      '<div class="controle">' + controle + estadoValor(chave) + "</div>" +
      '<span class="descricao">' + descricao + "</span>" + (erro ? App.erroHtml(erro, "erro-pref-" + chave) : "") + "</div>";
  }

  T.preferencias = function () {
    const e = App.estado;
    const p = e.prefs;
    const interruptor = (chave) => '<label class="interruptor"><input type="checkbox" role="switch" id="pref-' + chave + '" data-pref="' + chave + '"' +
      marcado(p[chave]) + '><span class="estado">' + (p[chave] ? "Ligado" : "Desligado") + "</span></label>";
    const numero = (chave, valor) => '<input class="entrada curta" id="pref-' + chave + '" data-pref="' + chave + '" inputmode="numeric" value="' +
      esc(e.prefErros[chave] ? e.prefRascunho[chave] : valor) + '"' + (e.prefErros[chave] ? ' aria-invalid="true"' : "") + ">";
    const selecao = (chave, opcoes) => '<select class="entrada" id="pref-' + chave + '" data-pref="' + chave + '">' +
      opcoes.map((o) => '<option value="' + o[0] + '"' + (String(p[chave]) === o[0] ? " selected" : "") + (o[2] ? " disabled" : "") + ">" + o[1] + "</option>").join("") + "</select>";

    const workers = [["auto", "Automático (8 núcleos)"]];
    for (let n = 1; n <= 8; n++) workers.push([String(n), n === 1 ? "1 (um PDF por vez)" : String(n)]);

    const r = e.registros;
    return '<div class="tela"><div class="tela-corpo" data-rolagem="preferencias"><div class="coluna">' +
      "<h1>Preferências</h1>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("sol", "p") + 'Aparência</div><div class="pref-lista">' +
      '<div class="pref-linha"><span class="rotulo" id="rotulo-tema">Tema</span><div class="controle">' +
      '<div class="segmentos" role="group" aria-labelledby="rotulo-tema">' +
      [["sistema", "Como o Windows"], ["claro", "Claro"], ["escuro", "Escuro"]].map((o) =>
        '<button data-acao="tema" data-valor="' + o[0] + '" id="tema-' + o[0] + '" aria-pressed="' + (p.tema === o[0]) + '">' + o[1] + "</button>").join("") +
      "</div>" + estadoValor("tema") + "</div>" +
      '<span class="descricao">“Como o Windows” acompanha o modo claro ou escuro do computador.</span></div></div></div>' +

      '<div class="cartao"><div class="cartao-titulo">' + I("busca", "p") + 'Em toda busca</div><div class="pref-lista">' +
      linhaPref("ocr", "Incluir páginas escaneadas (OCR)", "Liga o OCR em toda busca. Dá para desligar numa busca, na tela Procurar.", interruptor("ocr")) +
      linhaPref("aproximada", "Busca aproximada", "Também encontra nomes lidos com pequenos erros. Essas páginas vão para a subpasta aproximados.", interruptor("aproximada")) +
      linhaPref("limiar", "Similaridade mínima", "De 0 a 100%. Menor encontra mais páginas, e mais nomes parecidos de outras pessoas.", numero("limiar", p.limiar)) +
      linhaPref("workers", "Usar vários processos", "Quantos PDFs são lidos ao mesmo tempo. Menos deixa o computador mais leve durante a busca.", selecao("workers", workers)) +
      "</div></div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("escaneada", "p") + 'Páginas escaneadas (OCR)</div><div class="pref-lista">' +
      linhaPref("motor", "Motor", "Quem lê as páginas escaneadas.", selecao("motor", [["windows", "Windows (padrão)"], ["rapidocr", "RapidOCR (não instalado)", true]])) +
      linhaPref("rotate", "Orientação do conteúdo", "Para páginas escaneadas de lado ou de cabeça para baixo.", seletorRotacao("pref-rotate", p.rotate, "data-pref")) +
      linhaPref("dpi", "Resolução da leitura", "De 72 a 600 pontos por polegada. Maior lê melhor letras pequenas, mas demora mais.", numero("dpi", p.dpi)) +
      linhaPref("minChars", "Páginas com pouco texto", "Páginas com menos letras que isto passam pelo OCR.", numero("minChars", p.minChars)) +
      linhaPref("cacheMax", "Limite do texto guardado", "Espaço máximo do texto já lido. Ao passar, sai o usado há mais tempo.",
        selecao("cacheMax", [["500 MB", "500 MB"], ["1 GB", "1 GB"], ["2 GB", "2 GB"], ["5 GB", "5 GB"], ["10 GB", "10 GB"]])) +
      "</div></div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("historico", "p") + 'Histórico</div><div class="pref-lista">' +
      '<div class="pref-linha"><label class="marcar"><input type="checkbox" id="pref-lembrarTermos" data-pref="lembrarTermos"' + marcado(p.lembrarTermos) +
      '><span>Lembrar os últimos termos procurados</span></label><div class="controle"><button class="botao" data-acao="apagarHistorico" id="btn-apagar-historico">' +
      I("lixeira", "p") + "Apagar histórico</button></div>" +
      '<span class="descricao">As últimas ' + num(e.historico.pastas.length) + " pastas e " + num(e.historico.termos.length) +
      " termos ficam só neste computador e nunca saem dele.</span></div></div></div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("documento", "p") + 'Registros técnicos</div><div class="pref-lista">' +
      '<div class="pref-linha"><label class="marcar"><input type="checkbox" id="pref-log" data-pref="log"' + marcado(p.log) +
      '><span>Gravar o registro completo de cada busca (para investigar problemas)</span></label><div class="controle">' +
      '<button class="botao" data-acao="apagarRegistros" id="btn-apagar-registros"' + desligado(!r.kb) + ">" + I("lixeira", "p") + "Apagar registros</button></div>" +
      '<span class="descricao">' + (r.kb ? "Ocupam " + num(r.kb) + " KB · " + App.plural(r.erros, "detalhe de erro", "detalhes de erro") + " · " +
        (r.logs ? App.plural(r.logs, "registro", "registros") : "nenhum registro completo") : "Nada guardado.") +
      ". Ficam no máximo os 10 mais recentes de cada, por 30 dias.</span></div></div></div>" +
      "</div></div></div>";
  };

  /* ---------- Diálogo ---------- */

  T.dialogo = function (d) {
    return '<div class="veu"><div class="dialogo" role="dialog" aria-modal="true" aria-labelledby="dialogo-titulo">' +
      '<div class="cabeca' + (d.tom === "aviso" ? " aviso" : "") + '">' + I(d.icone || "info", "g") +
      '<h2 id="dialogo-titulo">' + d.titulo + "</h2></div>" +
      '<div class="corpo">' + d.corpo + "</div>" +
      '<div class="pe">' + d.botoes.map((b, i) =>
        '<button class="botao' + (b.primario ? " primario" : "") + '" id="dialogo-b' + i + '" data-acao="dialogo" data-i="' + i + '">' +
        b.rotulo + "</button>").join("") + "</div></div></div>";
  };
})();
