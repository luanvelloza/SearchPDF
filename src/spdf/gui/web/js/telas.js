/*
 * As telas do SearchPDF. Cada função devolve o HTML de uma tela a partir do estado.
 * Os textos seguem a spec (specs/013-gui/spec.md) e os esboços aprovados (esbocos.html).
 */
(function () {
  "use strict";

  const App = window.App;
  const D = App.D;
  const T = App.telas;
  const esc = App.esc;
  const num = App.num;
  const I = (nome, tam) => Icone.svg(nome, tam);

  const marcado = (v) => (v ? " checked" : "");
  const desligado = (v) => (v ? " disabled" : "");

  /* ---------- Abas ---------- */

  T.abas = function () {
    const e = App.estado;
    const ocupada = !!e.execucao;
    const aba = (id, icone, rotulo) =>
      '<button role="tab" id="aba-' + id + '" data-acao="aba" data-aba="' + id + '" aria-selected="' +
      (e.aba === id) + '"' + (ocupada && e.aba !== id ? ' disabled title="Disponível quando a busca terminar"' : "") +
      ">" + I(icone, "p") + rotulo + "</button>";
    return '<nav class="abas" role="tablist" aria-label="Partes do SearchPDF">' +
      aba("procurar", "busca", "Procurar") +
      aba("escaneadas", "escaneada", "Páginas escaneadas") +
      aba("preferencias", "preferencias", "Preferências") + "</nav>";
  };

  /* ---------- Ajuda (?) ----------
   * As explicações ficam atrás de um "?", para não ocupar a tela de quem já sabe.
   * Abre com clique ou Enter; fecha com Esc, com outro clique no "?" ou clicando fora.
   */

  const AJUDAS = {
    ocr: ["Páginas escaneadas (OCR)",
      "<p>Uma página escaneada é uma foto do papel: não tem texto para procurar. O <b>OCR</b> lê o texto da imagem, para a busca encontrar o nome nela.</p>" +
      "<p><b>Por que fica mais lento?</b> Ler uma imagem demora bem mais que ler um texto. Mas só na primeira vez: o que já foi lido fica guardado no computador, e as próximas buscas nas mesmas páginas saem rápidas.</p>" +
      "<p>Para adiantar, prepare a pasta antes em <b>Páginas escaneadas</b>.</p>"],
    comparar: ["Como comparar",
      "<p><b>Tolerante</b> (padrão): ignora maiúsculas, acentos e espaços. “maria jose” encontra “MARIA JOSÉ”.</p>" +
      "<p><b>Exata</b>: letra por letra, com maiúsculas e acentos.</p>" +
      "<p><b>Expressão regular</b>: para técnicos; o termo é uma regra de padrão, como um CPF com ou sem pontos.</p>"],
    aproximada: ["Busca aproximada",
      "<p>Também encontra o nome escrito ou lido com pequenos erros, comuns nas páginas escaneadas: “MARlA” no lugar de “MARIA”.</p>" +
      "<p>Pode trazer nomes parecidos de outras pessoas (“Mario” no lugar de “Maria”). Por isso essas páginas vão para a subpasta <b>aproximados</b>, para você revisar.</p>" +
      "<p><b>Similaridade mínima</b>: o quanto o nome precisa parecer. Menor encontra mais, e erra mais. O padrão é 85%.</p>" +
      "<p>Funciona só com a comparação tolerante.</p>"],
  };

  T.ajuda = function (id, acima) {
    const aberta = App.estado.ajuda === id;
    const a = AJUDAS[id];
    return '<span class="ajuda-ancora"><button type="button" class="ajuda" id="ajuda-' + id + '" data-acao="ajuda" data-ajuda="' + id +
      '" aria-expanded="' + aberta + '" aria-controls="balao-' + id + '" aria-label="O que é ' + esc(a[0]) + '?" title="O que é isto?">?</button>' +
      (aberta ? '<div class="balao' + (acima ? " acima" : "") + '" id="balao-' + id + '" role="note"><div class="balao-titulo">' + esc(a[0]) + "</div>" + a[1] + "</div>" : "") +
      "</span>";
  };

  /* ---------- Procurar ---------- */

  /* Quantas opções desta busca estão diferentes das preferências (para nada ficar escondido) */
  function opcoesAlteradas(f) {
    const base = App.formInicial(App.estado.prefs);
    return ["modo", "aproximada", "limiar", "subpastas", "nuvem", "incluir", "excluir", "motor", "rotate", "relatorio", "porPagina"]
      .filter((c) => String(f[c]) !== String(base[c])).length;
  }

  function campoTermo(f, erros) {
    return '<div class="campo' + (erros.termo ? " com-erro" : "") + '">' +
      '<label for="termo">O que procurar</label>' +
      '<div class="ancora"><input id="termo" class="entrada" data-campo="termo" autocomplete="off" ' +
      'role="combobox" aria-autocomplete="list" aria-controls="sug-termo" aria-expanded="false" ' +
      (erros.termo ? 'aria-invalid="true" aria-describedby="erro-termo" ' : "") +
      'placeholder="Nome, CPF ou matrícula. Ex.: Maria José da Silva" value="' + esc(f.termo) + '">' +
      '<div id="sug-termo-raiz"></div></div>' + App.erro(erros.termo, "erro-termo") + "</div>";
  }

  function campoPasta(f, erros) {
    return '<div class="campo' + (erros.pasta ? " com-erro" : "") + '">' +
      '<label for="pasta">Onde estão os PDFs</label>' +
      '<div class="ancora"><div class="linha-entrada">' +
      '<input id="pasta" class="entrada" data-campo="pasta" autocomplete="off" ' +
      (erros.pasta ? 'aria-invalid="true" aria-describedby="erro-pasta" ' : "") +
      'placeholder="Escolha a pasta ou arraste-a para esta janela" value="' + esc(f.pasta) + '">' +
      '<button class="botao so-icone" id="btn-ultimas-pastas" data-acao="ultimasPastas" title="Últimas pastas usadas" ' +
      'aria-label="Últimas pastas usadas">' + I("historico") + "</button>" +
      '<button class="botao" id="btn-escolher-pasta" data-acao="escolherPasta" data-alvo="pasta">' + I("pasta") +
      "Escolher…</button></div>" +
      '<div id="sug-pasta-raiz"></div></div>' + App.erro(erros.pasta, "erro-pasta") + "</div>";
  }

  function campoDestino(f, erros) {
    return '<div class="campo' + (erros.destino ? " com-erro" : "") + '">' +
      '<label for="destino">Onde salvar o resultado</label>' +
      '<div class="linha-entrada"><input id="destino" class="entrada" data-campo="destino" autocomplete="off" ' +
      (erros.destino ? 'aria-invalid="true" aria-describedby="erro-destino" ' : "") +
      'value="' + esc(f.destino) + '">' +
      '<button class="botao" id="btn-escolher-destino" data-acao="escolherPasta" data-alvo="destino">' + I("pasta") +
      (erros.destino ? "Escolher outra…" : "Escolher…") + "</button></div>" +
      (erros.destino ? App.erro(erros.destino, "erro-destino")
        : "") + "</div>";
  }

  function campoOcr(f) {
    return '<div class="campo-ocr' + (f.ocr ? " ligado" : "") + '">' +
      '<label class="interruptor"><input type="checkbox" role="switch" id="ocr" data-campo="ocr"' + marcado(f.ocr) + ">" +
      '<span class="forte">Incluir páginas escaneadas (OCR)</span></label>' + T.ajuda("ocr", true) + "</div>";
  }

  function maisOpcoes(f, aberto, erros) {
    const alteradas = opcoesAlteradas(f);
    let html = '<div><button class="divulgar" id="btn-mais" data-acao="maisOpcoes" aria-expanded="' + aberto +
      '" aria-controls="mais-opcoes">' + I("seta", "p") + "Mais opções</button>" +
      (alteradas ? ' <span class="etiqueta" title="Opções diferentes das Preferências, só nesta busca">' +
        App.plural(alteradas, "alterada", "alteradas") + "</span>" : "") + "</div>";
    if (!aberto) return html;

    const aproxDesligada = f.modo !== "tolerante";
    const radio = (valor, rotulo) =>
      '<label class="marcar"><input type="radio" name="modo" id="modo-' + valor + '" data-campo="modo" value="' + valor +
      '"' + marcado(f.modo === valor) + "><span>" + rotulo + "</span></label>";
    const caixa = (campo, rotulo, desl) =>
      '<label class="marcar"><input type="checkbox" id="' + campo + '" data-campo="' + campo + '"' +
      marcado(f[campo]) + desligado(desl) + "><span>" + rotulo + "</span></label>";

    html += '<div class="opcoes-grade" id="mais-opcoes">' +
      '<div class="cartao"><div class="cartao-titulo">' + I("busca", "p") + "Como comparar" + T.ajuda("comparar") + "</div>" +
      radio("tolerante", "Tolerante") +
      radio("exata", "Exata") +
      radio("regex", "Expressão regular") +
      '<div class="com-ajuda" style="margin-top:6px">' + caixa("aproximada", "Busca aproximada", aproxDesligada) + T.ajuda("aproximada") + "</div>" +
      (aproxDesligada ? '<span class="dica sub-opcao">Só com a comparação tolerante.</span>'
        : '<div class="sub-opcao' + (erros.limiar ? " campo com-erro" : "") + '"><label for="limiar" class="pequeno">Similaridade mínima</label>' +
          '<input id="limiar" class="entrada curta" data-campo="limiar" inputmode="numeric" value="' + esc(f.limiar) + '"' +
          desligado(!f.aproximada) + '><span class="pequeno">%</span></div>' +
          (erros.limiar ? '<div class="sub-opcao">' + App.erro(erros.limiar, "erro-limiar") + "</div>" : "")) +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("pasta", "p") + "Onde procurar</div>" +
      caixa("subpastas", "Incluir subpastas") +
      caixa("nuvem", "Baixar os arquivos que estão só na nuvem do OneDrive") +
      '<div class="campo"><label for="incluir" class="pequeno">Só caminhos com <span class="dica">(ex.: *2026*)</span></label>' +
      '<input id="incluir" class="entrada" data-campo="incluir" placeholder="nenhum filtro" value="' + esc(f.incluir) + '"></div>' +
      '<div class="campo"><label for="excluir" class="pequeno">Ignorar caminhos com <span class="dica">(ex.: *backup*)</span></label>' +
      '<input id="excluir" class="entrada" data-campo="excluir" placeholder="nenhum filtro" value="' + esc(f.excluir) + '"></div>' +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("escaneada", "p") + "Páginas escaneadas (OCR)</div>" +
      '<div class="campo"><label for="motor" class="pequeno">Motor</label><select id="motor" class="entrada" data-campo="motor">' +
      '<option value="windows"' + (f.motor === "windows" ? " selected" : "") + ">Windows (já vem no computador)</option>" +
      '<option value="rapidocr" disabled>RapidOCR (não instalado)</option></select></div>' +
      '<div class="campo"><label for="rotate" class="pequeno">Orientação do conteúdo</label>' + seletorRotacao("rotate", f.rotate, "data-campo") + "</div>" +
      (f.ocr ? "" : '<span class="dica">Valem quando “Incluir páginas escaneadas” está ligado.</span>') +
      "</div>" +

      '<div class="cartao"><div class="cartao-titulo">' + I("documento", "p") + "Resultado</div>" +
      caixa("relatorio", "Gerar o relatório (relatorio.csv)") +
      caixa("porPagina", "Um PDF por página encontrada") +
      "</div></div>";
    return html;
  }

  function seletorRotacao(id, valor, atributo) {
    const op = [["auto", "Automática (padrão)"], ["cw", "Girar para a direita"], ["ccw", "Girar para a esquerda"],
      ["180", "De cabeça para baixo"], ["none", "Não girar"]];
    return '<select id="' + id + '" class="entrada" ' + atributo + '="rotate">' +
      op.map((o) => '<option value="' + o[0] + '"' + (o[0] === valor ? " selected" : "") + ">" + o[1] + "</option>").join("") +
      "</select>";
  }

  T.procurar = function () {
    const e = App.estado;
    const f = e.form;
    return '<div class="tela"><div class="tela-corpo" data-rolagem="procurar"><div class="coluna formulario">' +
      '<div class="cabecalho"><img src="' + App.ICONE + '" alt=""><div><h1>Procurar páginas</h1>' +
      '<p class="sub">Encontre as páginas de uma pessoa em vários PDFs e separe-as em PDFs novos.</p></div></div>' +
      campoTermo(f, e.erros) + campoPasta(f, e.erros) + campoDestino(f, e.erros) + campoOcr(f) +
      maisOpcoes(f, e.maisOpcoes, e.erros) +
      "</div></div>" +
      '<div class="barra-acoes"><div class="coluna">' +
      '<button class="botao primario grande" id="btn-extrair" data-acao="extrair">Extrair páginas</button>' +
      '<button class="botao grande" id="btn-revisar" data-acao="revisar">' + I("lista") + "Revisar antes de extrair</button>" +
      '<button class="botao texto link-lista" id="btn-abrir-lista" data-acao="abrirLista">' + I("documento", "p") +
      "Abrir uma lista salva…</button>" +
      "</div></div></div>";
  };

  /* Sugestões do histórico, desenhadas sem refazer a tela (o foco fica no campo) */
  T.sugestoes = function () {
    const e = App.estado;
    const s = e.sugestao;
    ["termo", "pasta"].forEach((campo) => {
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
          (indisponivel ? '<span class="dica" style="margin-left:auto">não encontrada</span>' : "") + "</div>";
      }).join("") +
      '<div class="rodape"><span>' + (termos ? "Últimos termos procurados" : "Últimas pastas usadas") +
      " · só neste computador</span>" +
      '<button class="botao texto" data-acao="apagarHistorico">Apagar histórico</button></div></div>';
    const entrada = document.getElementById(s.campo);
    if (entrada) {
      entrada.setAttribute("aria-expanded", "true");
      if (s.indice >= 0) entrada.setAttribute("aria-activedescendant", "sug-" + s.campo + "-" + s.indice);
      else entrada.removeAttribute("aria-activedescendant");
    }
  };

  /* ---------- Andamento ---------- */

  const ETAPAS = {
    extrair: ["Procurando os PDFs", "Verificando os PDFs", "Gravando o resultado"],
    revisar: ["Procurando os PDFs", "Verificando os PDFs", "Montando a lista"],
    preparar: ["Procurando os PDFs", "Lendo as páginas escaneadas"],
    conferir: ["Lendo a lista", "Conferindo as páginas"],
    gravar: ["Gravando o resultado"],
  };

  T.andamento = function () {
    const x = App.estado.execucao;
    if (!x) return "";
    const f = x.form;
    let titulo, sub;
    if (x.tipo === "preparar") {
      titulo = "Preparando " + esc(x.pasta);
      sub = "Lendo as páginas escaneadas agora, para as próximas buscas saírem rápidas";
    } else if (x.tipo === "conferir") {
      titulo = "Conferindo a lista " + esc(x.lista.nome);
      sub = "Confere se o termo ainda está em cada página da lista, antes de extrair";
    } else if (x.tipo === "gravar") {
      titulo = "Extraindo as " + num(x.total) + " páginas marcadas";
      sub = "em " + esc(App.nomeArquivo(x.destinoFinal));
    } else {
      titulo = "Procurando “" + esc(f.termo) + "”";
      sub = "em " + esc(f.pasta) + (f.ocr ? " · com as páginas escaneadas" : "");
    }

    const etapas = ETAPAS[x.tipo].map((rotulo, i) => {
      let classe = "";
      let icone = I("relogio", "p");
      let texto = rotulo;
      if (i < x.etapa) {
        classe = "feita";
        icone = I("certo", "p");
        if (i === 0 && x.total && x.tipo !== "gravar") texto += x.tipo === "conferir" ? " (" + num(x.total) + " páginas)" : " (" + num(x.total) + ")";
      } else if (i === x.etapa) {
        classe = "atual";
        icone = Icone.svg("carregando", "p girando");
        if (x.parando) texto = "Parando…";
      }
      return '<li class="' + classe + '">' + icone + texto + "</li>";
    }).join("");

    let contagem;
    let restante;
    if (x.tipo === "preparar") contagem = num(x.paginasFeitas) + " de " + num(x.paginasTotal) + " páginas";
    else if (x.tipo === "conferir" || x.tipo === "gravar") contagem = num(x.feitos) + " de " + num(x.total) + " páginas";
    else contagem = x.etapa === 0 ? "Procurando os PDFs em " + esc(f.pasta) + "…" : num(x.feitos) + " de " + num(x.total) + " PDFs";
    if (x.parando) restante = "terminando a página em leitura";
    else restante = App.sim.tempoRestante(x);

    const fracao = x.tipo === "preparar" ? (x.paginasTotal ? x.paginasFeitas / x.paginasTotal : 0)
      : (x.total ? x.feitos / x.total : 0);

    const lendo = x.vias.filter((v) => v && v.ocr);
    let cartaoLendo = "";
    if (lendo.length && !x.parando) {
      cartaoLendo = '<div class="cartao"><div class="cartao-titulo">' + I("escaneada", "p") +
        "Lendo com OCR agora</div><div class=\"lendo\">" +
        lendo.map((v) => '<div class="lendo-linha"><div><span>' + esc(v.arquivo.caminho) + '</span><span class="muted">página ' +
          num(Math.min(v.pagina + 1, v.arquivo.paginas)) + " de " + num(v.arquivo.paginas) + "</span></div>" +
          '<div class="barra fina"><i style="width:' + Math.round((v.pagina / v.arquivo.paginas) * 100) + '%"></i></div></div>').join("") +
        "</div></div>";
    }
    if (x.parando) {
      cartaoLendo = '<div class="alerta info">' + I("info") + '<div class="titulo">Parando com segurança</div>' +
        '<div class="corpo">Nenhum PDF novo começa. O que terminou fica gravado; os PDFs que faltaram aparecem no resumo ' +
        "como “execução interrompida”, e a próxima busca não precisa ler de novo as páginas já lidas com OCR.</div></div>";
    }

    let achadas = "";
    if (x.tipo === "extrair" || x.tipo === "revisar") {
      const aprox = x.encontradas.filter((a) => a.tipo === "aprox").length;
      achadas = '<div class="encontradas-ate-agora">' + I("busca") + "<span><b>" + num(x.encontradas.length) + "</b> " +
        (x.encontradas.length === 1 ? "página encontrada" : "páginas encontradas") + " até agora" +
        (aprox ? " · " + App.plural(aprox, "aproximada", "aproximadas") : "") + "</span></div>";
    }

    return '<div class="tela"><div class="tela-corpo"><div class="coluna">' +
      '<div class="andamento-topo"><h1>' + titulo + '</h1><p class="sub">' + sub + "</p></div>" +
      '<ol class="etapas" aria-label="Etapas">' + etapas + "</ol>" +
      '<div><div class="andamento-total"><b>' + contagem + '</b><span class="muted pequeno">' + restante + "</span></div>" +
      '<div class="barra' + (x.parando ? " parando" : "") + '" role="progressbar" aria-label="Andamento" aria-valuemin="0" ' +
      'aria-valuemax="100" aria-valuenow="' + Math.round(fracao * 100) + '"><i style="width:' + (fracao * 100).toFixed(1) + '%"></i></div></div>' +
      cartaoLendo + achadas +
      "</div></div>" +
      '<div class="barra-acoes"><div class="coluna">' +
      (x.parando
        ? '<button class="botao grande" disabled id="btn-parar">' + Icone.svg("carregando", "girando") + "Parando…</button>"
        : '<button class="botao grande" id="btn-parar" data-acao="parar">' + I("parar") + "Parar</button>") +
      '<span class="dica">Esc também para. ' + (x.tipo === "revisar" || x.tipo === "conferir" ? "Nada é extraído nesta etapa."
        : x.tipo === "preparar" ? "O que já foi lido fica guardado." : "O que já terminou fica gravado.") + "</span>" +
      "</div></div></div>";
  };

  /* ---------- Resumo ---------- */

  function listaNaoVerificados(r) {
    const nv = r.naoVerificados;
    if (!nv.length) return "";
    const todos = App.estado.resumoVerTodos;
    const mostrar = todos ? nv : nv.slice(0, 5);
    return '<div class="alerta erro">' + I("erro") + '<div class="titulo">' +
      App.plural(nv.length, "PDF não verificado", "PDFs não verificados") + "</div>" +
      '<div class="corpo">A pessoa pode estar neles. Veja o motivo de cada um:</div>' +
      "<ul>" + mostrar.map((n) => "<li>" + esc(n.arquivo) + " — " + esc(n.motivo) + "</li>").join("") +
      (!todos && nv.length > 5 ? '<li>… e mais ' + num(nv.length - 5) + ' <button class="botao texto" data-acao="verTodosNaoVerificados">ver todos</button></li>' : "") +
      "</ul></div>";
  }

  function avisoEscaneadas(r, primario) {
    if (r.form.ocr || !r.semTexto) return "";
    return '<div class="alerta aviso" style="border-width:1px 1px 1px 5px">' + I("aviso", "g") +
      '<div class="titulo">' + num(r.semTexto) + " páginas sem texto não foram verificadas</div>" +
      '<div class="corpo">Estão em ' + App.plural(r.arquivosSemTexto, "PDF", "PDFs") + " e podem ser escaneadas " +
      "(folhas de ponto, por exemplo). Esta busca não incluiu as páginas escaneadas; a pessoa pode aparecer nelas.</div>" +
      '<div class="acoes"><button class="botao' + (primario ? " primario" : "") + '" id="btn-de-novo-ocr" data-acao="deNovoComOcr">' +
      "Procurar de novo incluindo as escaneadas</button>" +
      '<span class="dica">o que já foi lido antes é reaproveitado</span></div></div>';
  }

  function numeros(r) {
    const ex = r.encontradas.filter((a) => a.tipo === "exato").length;
    const ap = r.encontradas.length - ex;
    const ocr = r.form.ocr
      ? '<div class="cartao numero"><b>' + num(r.ocrLidas + r.ocrCache) + "</b><span>páginas escaneadas lidas com OCR" +
        (r.ocrCache ? " · " + num(r.ocrCache) + " do texto já guardado" : "") + "</span></div>"
      : '<div class="cartao numero"><b>—</b><span>páginas escaneadas não incluídas nesta busca</span></div>';
    return '<div class="numeros">' +
      '<div class="cartao numero"><b>' + num(r.pdfs) + "</b><span>PDFs verificados · " + num(r.paginas) + " páginas" +
      (r.semTexto && !r.form.ocr ? " (" + num(r.semTexto) + " sem texto)" : "") + "</span></div>" +
      '<div class="cartao numero"><b>' + num(r.encontradas.length) + "</b><span>" +
      (r.encontradas.length === 1 ? "página encontrada" : "páginas encontradas") +
      (r.encontradas.length ? " · " + (ap ? num(ex) + " exatas, " + num(ap) + " aproximadas" : "todas exatas") : "") +
      "</span></div>" + ocr + "</div>";
  }

  T.resumo = function () {
    const r = App.estado.resultado;
    if (!r) return "";
    const f = r.form;
    let corpo = "";
    let acoes = "";

    if (r.tipo === "semPdfs") {
      corpo = '<div class="cartao heroi neutro"><div class="selo neutro">' + I("pasta", "g") + "</div><div>" +
        "<h1>Nenhum PDF nesta pasta</h1><p class=\"sub\">" + esc(f.pasta) + "</p></div></div>" +
        (!f.subpastas ? '<div class="alerta info">' + I("info") + '<div class="titulo">Os PDFs podem estar nas subpastas</div>' +
          '<div class="corpo">Esta busca não incluiu as subpastas.</div><div class="acoes">' +
          '<button class="botao primario" data-acao="deNovoComSubpastas" id="btn-subpastas">Procurar de novo incluindo as subpastas</button></div></div>' : "");
      acoes = '<button class="botao grande" data-acao="novaBusca" id="btn-nova">Nova busca</button>';
    } else if (r.tipo === "nada") {
      corpo = '<div class="cartao heroi neutro"><div class="selo neutro">' + I("busca", "g") + "</div><div>" +
        "<h1>Nenhuma página encontrada</h1><p class=\"sub\">“" + esc(f.termo) + "” em " + esc(f.pasta) + " · terminou em " +
        App.duracao(r.duracao) + "</p></div></div>" +
        avisoEscaneadas(r, true) + numeros(r) + listaNaoVerificados(r) +
        '<div class="alerta info">' + I("info") + '<div class="titulo">Confira a grafia</div><div class="corpo">' +
        (f.modo === "tolerante" ? "A busca tolerante já ignora maiúsculas, acentos e espaços. Tente só o sobrenome, ou o CPF."
          : "A busca " + (f.modo === "exata" ? "exata compara letra por letra" : "por expressão regular segue a regra digitada") +
            ". Tente a comparação tolerante em Mais opções.") + "</div></div>";
      acoes = '<button class="botao primario grande" data-acao="novaBusca" id="btn-nova">Nova busca</button>';
    } else if (r.tipo === "interrompida") {
      const revisao = r.origem === "revisar";
      corpo = '<div class="cartao heroi interrompido"><div class="selo aviso">' + I("aviso", "g") + "</div><div>" +
        "<h1>Execução interrompida</h1><p class=\"sub\">Você parou a busca. " +
        (revisao ? "Nada foi extraído." : "O que terminou foi gravado.") + "</p></div></div>" +
        numeros(r) + listaNaoVerificados(r);
      acoes = (revisao && r.encontradas.length
        ? '<button class="botao primario grande" data-acao="listaParcial" id="btn-lista-parcial">' + I("lista") + "Revisar o que foi encontrado</button>"
        : (r.encontradas.length ? '<button class="botao primario grande" data-acao="abrirPastaResultado" id="btn-abrir-pasta">' + I("pastaAbrir") + "Abrir a pasta do resultado</button>" : "")) +
        '<span class="espaco"></span><button class="botao grande" data-acao="novaBusca" id="btn-nova">Nova busca</button>';
    } else {
      const ex = r.encontradas.filter((a) => a.tipo === "exato").length;
      const ap = r.encontradas.length - ex;
      const arquivosAprox = new Set(r.encontradas.filter((a) => a.tipo === "aprox").map((a) => a.arquivo)).size;
      const arquivos = new Set(r.encontradas.map((a) => a.arquivo)).size;
      const temAvisoOcr = !f.ocr && r.semTexto > 0;
      const daLista = r.origem === "lista";
      corpo = '<div class="cartao heroi"><div class="selo">' + I("certo", "g") + "</div><div>" +
        "<h1>" + App.plural(r.encontradas.length, "página extraída", "páginas extraídas") + " de " +
        App.plural(arquivos, "PDF", "PDFs") + "</h1>" +
        '<p class="sub">“' + esc(f.termo) + "” " + (daLista ? "· só as páginas marcadas na lista" +
          (r.desmarcadas ? " (" + App.plural(r.desmarcadas, "desmarcada ficou", "desmarcadas ficaram") + " de fora)" : "")
          : "em " + esc(f.pasta) + (f.ocr ? "" : " · sem as páginas escaneadas")) +
        " · terminou em " + App.duracao(r.duracao) + "</p></div></div>" +
        avisoEscaneadas(r, true) + numeros(r) +
        (ap ? '<div class="alerta aviso">' + I("aviso") + '<div class="titulo">' + App.plural(ap, "página aproximada", "páginas aproximadas") +
          " em " + App.plural(arquivosAprox, "PDF", "PDFs") + " — revise</div>" +
          '<div class="corpo">Estão na subpasta <span class="mono">aproximados</span>. Nomes parecidos de outras pessoas podem aparecer.</div>' +
          '<div class="acoes"><button class="botao" data-acao="verPaginas" data-filtro="aprox" id="btn-ver-aprox">' + I("lista", "p") +
          "Ver as páginas aproximadas</button></div></div>" : "") +
        listaNaoVerificados(r) +
        '<div class="caminho-resultado">' + I("pasta", "p") + '<span>Resultado em <span class="mono">' + esc(r.destinoFinal) + "</span></span></div>";
      acoes = '<button class="botao grande' + (temAvisoOcr ? "" : " primario") + '" data-acao="abrirPastaResultado" id="btn-abrir-pasta">' +
        I("pastaAbrir") + "Abrir a pasta do resultado</button>" +
        (f.relatorio ? '<button class="botao grande" data-acao="abrirRelatorio" id="btn-relatorio">Abrir o relatório</button>' : "") +
        '<button class="botao grande" data-acao="verPaginas" data-filtro="todas" id="btn-ver-todas">Ver as páginas</button>' +
        '<span class="espaco"></span><button class="botao grande" data-acao="novaBusca" id="btn-nova">Nova busca</button>';
    }

    return '<div class="tela"><div class="tela-corpo" data-rolagem="resumo"><div class="coluna">' + corpo + "</div></div>" +
      '<div class="barra-acoes"><div class="coluna">' + acoes + "</div></div></div>";
  };

  /* ---------- Lista com a página ao lado ---------- */

  T.itensVisiveis = function (l) {
    return l.itens.map((item, i) => ({ item, i })).filter((x) => l.filtro !== "aprox" || x.item.tipo === "aprox");
  };

  function etiquetaTipo(a) {
    return (a.tipo === "aprox" ? '<span class="etiqueta aprox">aprox. ' + a.sim + "%</span>" : '<span class="etiqueta">exato</span>') +
      (a.ocr ? ' <span class="etiqueta ocr" title="Lida com OCR">OCR</span>' : "");
  }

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
    const visiveis = T.itensVisiveis(l).map((x) => x.i);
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
    const visiveis = T.itensVisiveis(l).map((x) => x.i);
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

  T.lista = function () {
    const l = App.estado.lista;
    const ver = l.modo === "ver";
    const total = l.itens.length;
    const marcadas = l.itens.filter((a) => a.marcada).length;
    const aprox = l.itens.filter((a) => a.tipo === "aprox").length;
    const visiveis = T.itensVisiveis(l);

    let titulo;
    let sub;
    if (l.modo === "excel") {
      titulo = "Lista: " + esc(l.nome);
      sub = "“" + esc(l.termo) + "” · conferida agora";
    } else if (ver) {
      titulo = App.plural(total, "página extraída", "páginas extraídas");
      sub = "Só para ver: a extração já foi feita";
    } else {
      titulo = App.plural(total, "página encontrada", "páginas encontradas");
      sub = "“" + esc(l.termo) + "” · desmarque o que não é da pessoa";
    }

    const filtros = aprox ? '<div class="segmentos" role="group" aria-label="Mostrar">' +
      '<button data-acao="filtro" data-filtro="todas" id="filtro-todas" aria-pressed="' + (l.filtro === "todas") + '">Todas (' + total + ")</button>" +
      '<button data-acao="filtro" data-filtro="aprox" id="filtro-aprox" aria-pressed="' + (l.filtro === "aprox") + '">Só aproximadas (' + aprox + ")</button></div>" : "";

    const aviso = l.aviso ? '<div class="alerta aviso">' + I("aviso") + '<div class="titulo">' +
      App.plural(l.aviso.invalidas.length + l.aviso.naoConferem.length, "linha da lista não será usada", "linhas da lista não serão usadas") +
      "</div><ul>" +
      (l.aviso.invalidas.length ? "<li>" + App.plural(l.aviso.invalidas.length, "linha inválida", "linhas inválidas") + " (" +
        (l.aviso.invalidas.length === 1 ? "linha " : "linhas ") + l.aviso.invalidas.join(" e ") + " do arquivo) — puladas</li>" : "") +
      l.aviso.naoConferem.map((n) => "<li>" + esc(n.arquivo) + ", página " + n.pagina +
        " — não confere mais (o termo não está nessa página); não será extraída</li>").join("") +
      "</ul></div>" : "";

    const lote = ver ? "" : '<div class="lista-lote">' +
      '<button class="botao texto" data-acao="marcarTodas" id="btn-marcar-todas">Marcar todas</button>' +
      '<button class="botao texto" data-acao="desmarcarTodas" id="btn-desmarcar-todas">Desmarcar todas</button>' +
      (aprox ? '<button class="botao texto" data-acao="desmarcarAprox" id="btn-desmarcar-aprox">Desmarcar as aproximadas</button>' : "") +
      '<span class="contagem" aria-live="polite">' + num(marcadas) + " de " + num(total) + " marcadas</span></div>";

    const linhas = visiveis.map(({ item: a, i }) =>
      '<tr class="' + (i === l.atual ? "atual" : "") + (!ver && !a.marcada ? " desmarcada" : "") + '" data-acao="linha" data-i="' + i + '" id="linha-' + i + '">' +
      (ver ? "" : '<td><label class="marcar"><input type="checkbox" data-acao="marcarLinha" data-i="' + i + '" tabindex="-1" aria-label="Extrair a página ' +
        a.pagina + " de " + esc(App.nomeArquivo(a.arquivo)) + '"' + marcado(a.marcada) + "></label></td>") +
      '<td class="arquivo">' + esc(a.arquivo) + '</td><td class="num">' + a.pagina + "</td><td>" + etiquetaTipo(a) +
      '</td><td class="trecho">' + esc(a.trecho) + "</td></tr>").join("");

    const tabela = '<div class="lista-tabela" tabindex="0" id="lista-tabela" data-rolagem="lista" role="grid" aria-label="Páginas. Setas para andar' +
      (ver ? "" : ", espaço para marcar ou desmarcar") + '">' +
      '<table class="tabela"><thead><tr>' + (ver ? "" : '<th><span class="so-leitor">Extrair</span></th>') +
      '<th>Arquivo</th><th class="num">Pág.</th><th>Tipo</th><th>Trecho lido</th></tr></thead><tbody>' + linhas + "</tbody></table></div>";

    let acoes;
    if (ver) {
      acoes = '<button class="botao primario" data-acao="voltarResumo" id="btn-voltar-resumo">' + I("setaEsq", "p") + "Voltar ao resumo</button>" +
        '<button class="botao" data-acao="abrirPastaResultado" id="btn-abrir-pasta">' + I("pastaAbrir", "p") + "Abrir a pasta do resultado</button>";
    } else {
      acoes = '<button class="botao primario" data-acao="extrairMarcadas" id="btn-extrair-marcadas"' +
        (marcadas ? "" : ' aria-disabled="true" title="Marque ao menos uma página"') + ">" +
        (marcadas === 1 ? "Extrair a página marcada" : marcadas ? "Extrair as " + num(marcadas) + " páginas marcadas" : "Nenhuma página marcada") + "</button>" +
        '<button class="botao" data-acao="salvarLista" id="btn-salvar-lista"' + (marcadas ? "" : ' aria-disabled="true"') + ">" + I("salvar", "p") + "Salvar lista…</button>" +
        '<button class="botao" data-acao="abrirLista" id="btn-abrir-lista">' + I("documento", "p") + "Abrir lista…</button>" +
        '<span class="espaco"></span><button class="botao texto" data-acao="fecharLista" id="btn-fechar-lista">Fechar a lista</button>';
    }

    return '<div class="tela"><div class="divisao"><div class="lista-painel">' +
      '<div class="lista-cabeca"><div><h1>' + titulo + '</h1><p class="muted pequeno">' + sub + "</p></div>" + filtros + "</div>" +
      aviso + lote + tabela +
      '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding-top:4px">' + acoes + "</div>" +
      "</div>" + previa(l) + "</div></div>";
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
      '<span class="descricao">' + descricao + "</span>" + (erro ? App.erro(erro, "erro-pref-" + chave) : "") + "</div>";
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
