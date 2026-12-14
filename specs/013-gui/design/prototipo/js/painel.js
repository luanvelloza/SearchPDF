/*
 * Painel do protótipo (fora da janela): tema, tamanho, situações da busca e atalhos.
 * Os atalhos também funcionam pelo endereço, por exemplo index.html#resumo&tema=escuro.
 */
(function () {
  "use strict";

  const App = window.App;
  const A = App.acoes;

  const ATALHOS = [
    ["principal", "Tela principal preenchida"],
    ["andamento", "Andamento com OCR"],
    ["nuvem", "Pergunta: arquivos na nuvem"],
    ["resumo", "Resumo da extração"],
    ["resumo-sem-ocr", "Resumo sem as escaneadas"],
    ["nada", "Nada encontrado"],
    ["interrompida", "Execução interrompida"],
    ["lista", "Revisar antes de extrair"],
    ["lista-excel", "Lista aberta do Excel"],
    ["erro-campo", "Problema num campo"],
    ["escaneadas", "Páginas escaneadas"],
    ["preferencias", "Preferências"],
  ];

  function render() {
    const e = App.estado;
    const p = e.proto;
    const c = e.cenario;
    const radio = (nome, valor, rotulo, atual) =>
      '<label class="marcar"><input type="radio" name="' + nome + '" data-proto="' + nome + '" value="' + valor + '"' +
      (atual === valor ? " checked" : "") + "><span>" + rotulo + "</span></label>";
    const caixa = (chave, rotulo) =>
      '<label class="marcar"><input type="checkbox" data-proto="cenario" data-chave="' + chave + '"' + (c[chave] ? " checked" : "") +
      "><span>" + rotulo + "</span></label>";

    document.getElementById("painel").innerHTML =
      '<header><img src="' + App.ICONE + '" alt=""><div><b>SearchPDF</b><span class="mini fraco">Protótipo clicável da 013 · dados fictícios</span></div></header>' +
      "<fieldset><legend>Aparência</legend>" + radio("tema", "sistema", "Como o Windows", e.prefs.tema) + radio("tema", "claro", "Claro", e.prefs.tema) +
      radio("tema", "escuro", "Escuro", e.prefs.tema) + "</fieldset>" +
      "<fieldset><legend>Tamanho da janela</legend>" + radio("tamanho", "1024", "1024 × 640 (ao abrir)", p.tamanho) +
      radio("tamanho", "1366", "Notebook 1366 × 768 a 150%", p.tamanho) + radio("tamanho", "livre", "Ocupar o espaço todo", p.tamanho) + "</fieldset>" +
      "<fieldset><legend>Situações da busca</legend>" + caixa("nuvem", "Há 12 PDFs só na nuvem") +
      caixa("escaneadas", "A pasta tem páginas escaneadas") + caixa("erro", "Erro inesperado no meio") + "</fieldset>" +
      '<fieldset><legend>Ir direto para</legend><div class="ir">' +
      ATALHOS.map((a) => '<button data-acao="atalho" data-atalho="' + a[0] + '">' + a[1] + "</button>").join("") + "</div></fieldset>" +
      '<button class="botao" data-acao="recomecar">' + Icone.svg("girar", "p") + "Recomeçar do zero</button>" +
      '<p class="aviso-proto mini">Na janela de verdade, a barra de título é a do Windows, “Escolher…” abre a caixa de pastas do Windows ' +
      "e dá para arrastar a pasta para a janela. A busca aqui é simulada, com tempo acelerado.</p>";
  }

  A.proto = function (el) {
    const e = App.estado;
    const tipo = el.dataset.proto;
    if (tipo === "tema") {
      e.prefs.tema = el.value;
      App.aplicarTema();
      App.render();
    } else if (tipo === "tamanho") {
      e.proto.tamanho = el.value;
      App.aplicarTamanho();
    } else if (tipo === "cenario") {
      e.cenario[el.dataset.chave] = el.checked;
    }
  };

  A.recomecar = function () {
    App.recomecar();
    history.replaceState(null, "", location.pathname);
    render();
    App.render();
  };

  /* ---------- Atalhos ---------- */

  function preencher(extra) {
    const e = App.estado;
    e.execucao = null;
    e.dialogo = null;
    e.fechada = false;
    e.lista = null;
    e.resultado = null;
    e.erros = {};
    e.form = Object.assign(App.formInicial(e.prefs), { termo: "Maria José da Silva", pasta: App.D.PASTA_EXEMPLO }, extra || {});
  }

  function rodar(tipo) {
    App.sim.buscar(tipo);
    App.sim.rodarAteOFim();
  }

  const IR = {
    principal() {
      preencher();
      App.focar = "btn-extrair";
      App.irPara("procurar", "procurar");
    },
    andamento() {
      const nuvem = App.estado.cenario.nuvem;
      App.estado.cenario.nuvem = false;
      preencher({ ocr: true, aproximada: true });
      App.sim.buscar("extrair");
      App.sim.avancar(36);
      App.estado.cenario.nuvem = nuvem;
    },
    nuvem() {
      const c = App.estado.cenario;
      c.nuvem = true;
      render();
      preencher({ ocr: true });
      App.sim.buscar("extrair");
      App.sim.avancar(8);
    },
    resumo() {
      preencher({ ocr: true, aproximada: true });
      rodar("extrair");
    },
    "resumo-sem-ocr"() {
      App.estado.cenario.escaneadas = true;
      render();
      preencher({ ocr: false });
      rodar("extrair");
    },
    nada() {
      preencher({ termo: "Mario Silva", ocr: false });
      rodar("extrair");
    },
    interrompida() {
      preencher({ ocr: true });
      App.sim.buscar("extrair");
      App.sim.avancar(30);
      App.sim.pedirParada();
      App.sim.rodarAteOFim();
    },
    lista() {
      preencher({ ocr: true, aproximada: true });
      rodar("revisar");
    },
    "lista-excel"() {
      preencher();
      App.estado.ultimaBusca = null;
      App.sim.conferir(App.D.listaDoExcel());
      App.sim.rodarAteOFim();
    },
    "erro-campo"() {
      preencher({ pasta: App.D.DOCUMENTOS });
      App.irPara("procurar", "procurar");
      A.extrair();
    },
    escaneadas() {
      preencher();
      App.irPara("escaneadas", "escaneadas");
      A.calcularEstimativa();
    },
    preferencias() {
      preencher();
      App.irPara("preferencias", "preferencias");
    },
  };

  A.atalho = function (el) {
    const nome = el.dataset.atalho;
    if (IR[nome]) IR[nome]();
  };

  A.porEndereco = function () {
    const partes = location.hash.replace(/^#/, "").split("&").filter(Boolean);
    let tela = null;
    partes.forEach((p) => {
      const [k, v] = p.split("=");
      if (v === undefined) tela = k;
      else if (k === "tema") App.estado.prefs.tema = v;
      else if (k === "tamanho") App.estado.proto.tamanho = v;
      else if (k in App.estado.cenario) App.estado.cenario[k] = v === "1" || v === "sim";
    });
    App.aplicarTema();
    App.aplicarTamanho();
    render();
    if (tela && IR[tela]) IR[tela]();
  };

  App.painel = { render };
})();
