/*
 * Busca simulada. Imita os eventos da 012 (etapas, PDFs feitos, página em leitura de cada PDF,
 * perguntas, parar) com dados fictícios e tempo acelerado: 1 passo = 120 ms na tela e cerca de
 * 2,5 s "de verdade" no tempo estimado.
 */
(function () {
  "use strict";

  const App = window.App;
  const D = App.D;
  const PASSO_MS = 120;
  const SEGUNDOS_POR_PASSO = 2.5;
  const PAGINAS_OCR_POR_PASSO = 4;

  let timer = null;

  function globParaRegex(glob) {
    const corpo = glob.trim().replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
    return new RegExp("^" + corpo + "$", "i");
  }

  /* Os PDFs que a busca vai ler, conforme a pasta e as opções. */
  function arquivosDaBusca(form, cenario) {
    let lista = D.arquivosDaPasta();
    if (!cenario.escaneadas) lista = lista.filter((a) => a.tipo !== "ponto");
    const pasta = form.pasta.replace(/\\+$/, "").toLowerCase();
    if (pasta.endsWith("\\ponto")) {
      lista = lista.filter((a) => a.tipo === "ponto");
    } else if (App.mesmaPasta(form.pasta, App.D.DOCUMENTOS) || App.mesmaPasta(form.pasta, App.D.DESTINO_PADRAO)) {
      lista = [];
    }
    if (!form.subpastas) lista = [];
    if (form.incluir) {
      const r = globParaRegex(form.incluir);
      lista = lista.filter((a) => r.test(a.caminho));
    }
    if (form.excluir) {
      const r = globParaRegex(form.excluir);
      lista = lista.filter((a) => !r.test(a.caminho));
    }
    return lista.map((a) => Object.assign({}, a));
  }

  function pastaPreparada(pasta) {
    const s = App.estado.escaneadas;
    for (const p of s.preparadas) {
      if (App.dentroDe(pasta, p) || App.dentroDe(p, pasta)) return true;
    }
    return false;
  }

  function nomeResultado(form) {
    const d = new Date();
    const dois = (n) => String(n).padStart(2, "0");
    const termo = form.termo.trim().replace(/[\\/:*?"<>|]/g, "").replace(/\s+/g, "-");
    return form.destino.replace(/\\+$/, "") + "\\spdf_" + termo + "_" + d.getFullYear() + "-" + dois(d.getMonth() + 1) +
      "-" + dois(d.getDate()) + "_" + dois(d.getHours()) + dois(d.getMinutes());
  }

  function vias() {
    const w = App.estado.prefs.workers;
    return w === "1" ? 1 : 2; // a tela mostra até 2 PDFs em leitura ao mesmo tempo
  }

  /* ---------- Começar ---------- */

  function novaExecucao(tipo, extra) {
    const e = App.estado;
    const x = Object.assign({
      tipo, etapa: 0, passos: 0, passosEtapa: 0, feitos: 0, total: 0, fila: [], vias: [null, null].slice(0, vias()),
      lidos: new Set(), naoVerificados: [], encontradas: [], ocrLidas: 0, ocrCache: 0, semTexto: 0, arquivosSemTexto: 0,
      paginas: 0, pdfs: 0, parando: false, passosParando: 0, pausada: false, form: Object.assign({}, e.form),
    }, extra || {});
    return x;
  }

  function comecar(x) {
    const e = App.estado;
    e.execucao = x;
    e.tela = "andamento";
    e.dialogo = null;
    e.resumoVerTodos = false;
    App.render();
    parar();
    timer = setInterval(passo, PASSO_MS);
  }

  function parar() {
    if (timer) clearInterval(timer);
    timer = null;
  }

  /* ---------- Um passo ---------- */

  function passo() {
    const e = App.estado;
    const x = e.execucao;
    if (!x) return parar();
    if (x.pausada) return;
    x.passos++;
    x.passosEtapa++;

    if (x.parando) {
      x.passosParando++;
      if (x.passosParando >= 8) return terminarInterrompida(x);
      return desenhar();
    }

    if (x.tipo === "extrair" || x.tipo === "revisar") passoBusca(x);
    else if (x.tipo === "preparar") passoPreparar(x);
    else if (x.tipo === "conferir") passoConferir(x);
    else if (x.tipo === "gravar") passoGravar(x);
    desenhar();
  }

  function desenhar() {
    if (App.estado.execucao && App.estado.tela === "andamento" && !App.estado.dialogo) App.render();
  }

  function passoBusca(x) {
    const e = App.estado;
    if (x.etapa === 0) {
      if (x.passosEtapa < 6) return;
      x.fila = arquivosDaBusca(x.form, e.cenario);
      x.total = x.fila.length;
      x.etapa = 1;
      x.passosEtapa = 0;
      if (!x.total) return terminarSemPdfs(x);
      const naNuvem = e.cenario.nuvem ? x.fila.filter((a) => a.nuvem) : [];
      if (naNuvem.length) {
        if (x.form.nuvem && !x.sincrono) {
          x.pausada = true;
          perguntarNuvem(x, naNuvem);
        } else if (!x.form.nuvem) {
          pularNuvem(x, naNuvem);
        }
      }
      return;
    }

    if (x.etapa === 1) {
      for (let i = 0; i < x.vias.length; i++) {
        let v = x.vias[i];
        if (!v) {
          const arq = x.fila.shift();
          if (!arq) continue;
          v = x.vias[i] = { arquivo: arq, pagina: 0, ocr: arq.escaneado && x.form.ocr && !pastaPreparada(x.form.pasta) };
        }
        if (v.ocr) {
          v.pagina = Math.min(v.arquivo.paginas, v.pagina + PAGINAS_OCR_POR_PASSO);
          if (v.pagina < v.arquivo.paginas) continue;
        }
        concluirArquivo(x, v);
        x.vias[i] = null;
      }
      if (e.cenario.erro && !x.sincrono && x.feitos >= Math.ceil(x.total * 0.35)) return erroInesperado(x);
      if (!x.fila.length && x.vias.every((v) => !v)) {
        x.etapa = 2;
        x.passosEtapa = 0;
      }
      return;
    }

    if (x.etapa === 2 && x.passosEtapa >= (x.tipo === "extrair" ? 5 : 3)) terminarBusca(x);
  }

  function concluirArquivo(x, v) {
    const a = v.arquivo;
    x.feitos++;
    if (a.senha) {
      x.naoVerificados.push({ arquivo: a.caminho, motivo: "protegido por senha" });
      return;
    }
    if (a.falhaDownload && a.nuvem && App.estado.cenario.nuvem) {
      x.naoVerificados.push({ arquivo: a.caminho, motivo: "falha ao baixar do OneDrive" });
      return;
    }
    x.pdfs++;
    x.paginas += a.paginas;
    if (a.escaneado) {
      if (!x.form.ocr) {
        x.semTexto += a.paginas;
        x.arquivosSemTexto++;
      } else if (v.ocr) x.ocrLidas += a.paginas;
      else x.ocrCache += a.paginas;
    }
    x.lidos.add(a.caminho);
    x.encontradas = D.encontrar(x.form, x.lidos);
  }

  function perguntarNuvem(x, naNuvem) {
    const mb = 340;
    App.abrirDialogo({
      icone: "nuvem",
      titulo: App.plural(naNuvem.length, "PDF está só na nuvem do OneDrive", "PDFs estão só na nuvem do OneDrive"),
      corpo: "<p>Para verificá-los, o SearchPDF precisa baixá-los: <b>" + App.plural(naNuvem.length, "arquivo", "arquivos") + ", " + mb +
        " MB</b>. Eles continuam no computador depois; para liberar o espaço, use “Liberar espaço” no Explorador.</p>" +
        '<p class="dica">Se não baixar, esses PDFs aparecem no resumo como não verificados.</p>',
      botoes: [
        { rotulo: "Não baixar", aoClicar: () => { pularNuvem(x, naNuvem); continuar(x); } },
        { rotulo: "Baixar e continuar", primario: true, padrao: true, aoClicar: () => continuar(x) },
      ],
      aoEsc: () => { pularNuvem(x, naNuvem); continuar(x); },
    });
  }

  function pularNuvem(x, naNuvem) {
    const caminhos = new Set(naNuvem.map((a) => a.caminho));
    x.fila = x.fila.filter((a) => !caminhos.has(a.caminho));
    naNuvem.forEach((a) => {
      x.feitos++;
      x.naoVerificados.push({ arquivo: a.caminho, motivo: "só na nuvem (não baixado)" });
    });
  }

  function continuar(x) {
    App.fecharDialogo();
    x.pausada = false;
    App.render();
  }

  function erroInesperado(x) {
    parar();
    const busca = x.tipo === "extrair";
    App.abrirDialogo({
      icone: "erro",
      titulo: "A busca parou por um erro inesperado",
      corpo: "<p>" + (busca ? "O que já terminou foi gravado em <span class=\"mono\">" + App.esc(x.form.destino) + "</span>. " : "Nada foi extraído. ") +
        "Tente de novo; se acontecer outra vez, mostre os detalhes a quem cuida do SearchPDF.</p>" +
        '<p><button class="botao texto" style="padding-left:0" data-acao="verDetalhesErro" id="btn-detalhes">' + Icone.svg("documento", "p") +
        "Ver detalhes</button></p>",
      botoes: (busca ? [{ rotulo: "Abrir a pasta do resultado", aoClicar: () => App.mensagem("No aplicativo, abre a pasta no Explorador de Arquivos.") }] : [])
        .concat([{ rotulo: "Fechar", primario: true, padrao: true, aoClicar: voltarAoInicio }]),
      aoEsc: voltarAoInicio,
    });
    function voltarAoInicio() {
      App.fecharDialogo();
      App.estado.execucao = null;
      App.irPara("procurar", "procurar");
    }
  }

  /* ---------- Terminar ---------- */

  function base(x) {
    return {
      form: x.form, pdfs: x.pdfs, paginas: x.paginas, semTexto: x.semTexto, arquivosSemTexto: x.arquivosSemTexto,
      ocrLidas: x.ocrLidas, ocrCache: x.ocrCache, naoVerificados: x.naoVerificados.slice(), duracao: x.passos * SEGUNDOS_POR_PASSO,
      encontradas: x.encontradas.slice(),
    };
  }

  function finalizar(r) {
    parar();
    const e = App.estado;
    e.execucao = null;
    if (r) e.resultado = r;
    e.tela = "resumo";
    e.aba = "procurar";
    App.focar = "btn-abrir-pasta";
    App.render();
  }

  function terminarSemPdfs(x) {
    finalizar(Object.assign(base(x), { tipo: "semPdfs" }));
  }

  function terminarBusca(x) {
    const r = base(x);
    if (x.tipo === "revisar") {
      parar();
      App.estado.ultimaBusca = r;
      App.estado.execucao = null;
      App.acoes.mostrarLista({ modo: "revisar", termo: x.form.termo, itens: r.encontradas });
      return;
    }
    r.tipo = r.encontradas.length ? "extracao" : "nada";
    r.destinoFinal = nomeResultado(x.form);
    finalizar(r);
    const foco = !x.form.ocr && r.semTexto ? "btn-de-novo-ocr" : r.tipo === "nada" ? "btn-nova" : null;
    if (foco) {
      App.focar = foco;
      App.render();
    }
  }

  function terminarInterrompida(x) {
    if (x.tipo === "preparar") {
      parar();
      const e = App.estado;
      e.escaneadas.estimativa = { tipo: "parada", lidas: x.paginasFeitas, faltavam: x.paginasTotal };
      e.escaneadas.lidasAntes += x.paginasFeitas;
      e.escaneadas.cacheMb += x.paginasFeitas * 0.3;
      e.execucao = null;
      App.irPara("escaneadas", "escaneadas");
      return;
    }
    if (x.tipo === "conferir") {
      parar();
      App.estado.execucao = null;
      App.irPara("procurar", "procurar");
      App.mensagem("A conferência foi parada. Nada foi extraído; a lista continua igual no arquivo.");
      return;
    }
    if (x.tipo === "gravar") {
      const r = Object.assign({}, x.base, {
        tipo: "extracao", origem: "lista", encontradas: x.itens.slice(0, x.feitos), desmarcadas: x.desmarcadas,
        destinoFinal: x.destinoFinal, duracao: x.base.duracao + x.passos * SEGUNDOS_POR_PASSO,
      });
      r.naoVerificados = r.naoVerificados.concat(x.itens.slice(x.feitos).map((a) => ({
        arquivo: a.arquivo + ", página " + a.pagina, motivo: "execução interrompida" })));
      r.tipo = "interrompida";
      return finalizar(r);
    }
    const r = base(x);
    const restantes = x.fila.concat(x.vias.filter(Boolean).map((v) => v.arquivo));
    restantes.forEach((a) => r.naoVerificados.push({ arquivo: a.caminho, motivo: "execução interrompida" }));
    r.tipo = "interrompida";
    r.origem = x.tipo;
    r.destinoFinal = nomeResultado(x.form);
    if (x.tipo === "revisar") App.estado.ultimaBusca = r;
    finalizar(r);
    App.focar = r.encontradas.length ? (x.tipo === "revisar" ? "btn-lista-parcial" : "btn-abrir-pasta") : "btn-nova";
    App.render();
  }

  /* ---------- Preparar uma pasta (ocr fill) ---------- */

  function passoPreparar(x) {
    if (x.etapa === 0) {
      if (x.passosEtapa < 5) return;
      x.etapa = 1;
      x.passosEtapa = 0;
      x.total = x.arquivos.length;
      return;
    }
    for (let i = 0; i < x.vias.length; i++) {
      let v = x.vias[i];
      if (!v) {
        const arq = x.fila.shift();
        if (!arq) continue;
        v = x.vias[i] = { arquivo: arq, pagina: 0, ocr: true };
      }
      const antes = v.pagina;
      v.pagina = Math.min(v.arquivo.paginas, v.pagina + PAGINAS_OCR_POR_PASSO);
      x.paginasFeitas = Math.min(x.paginasTotal, x.paginasFeitas + (v.pagina - antes));
      if (v.pagina >= v.arquivo.paginas) {
        x.feitos++;
        x.vias[i] = null;
      }
    }
    if (!x.fila.length && x.vias.every((v) => !v)) {
      parar();
      const e = App.estado;
      e.escaneadas.preparadas.add(x.pasta);
      e.escaneadas.cacheMb += x.paginasTotal * 0.3;
      e.escaneadas.estimativa = { tipo: "pronta", total: x.paginasTotal + x.prontas };
      e.execucao = null;
      App.irPara("escaneadas", "escaneadas");
    }
  }

  /* ---------- Conferir uma lista do Excel ---------- */

  function passoConferir(x) {
    if (x.etapa === 0) {
      if (x.passosEtapa < 4) return;
      x.etapa = 1;
      x.passosEtapa = 0;
      return;
    }
    x.feitos = Math.min(x.total, x.feitos + 2);
    if (x.feitos >= x.total) {
      parar();
      App.estado.execucao = null;
      const l = x.lista;
      App.acoes.mostrarLista({ modo: "excel", nome: l.nome, termo: l.termo, itens: l.achadas,
        aviso: { invalidas: l.invalidas, naoConferem: l.naoConferem } });
    }
  }

  /* ---------- Extrair as marcadas ---------- */

  function passoGravar(x) {
    if (x.passos % 2) return;
    x.feitos = Math.min(x.total, x.feitos + 1);
    if (x.feitos >= x.total) {
      const r = Object.assign({}, x.base, {
        tipo: "extracao", origem: "lista", encontradas: x.itens, desmarcadas: x.desmarcadas,
        destinoFinal: x.destinoFinal, duracao: x.base.duracao + x.passos * SEGUNDOS_POR_PASSO,
      });
      finalizar(r);
    }
  }

  /* ---------- Tempo restante ---------- */

  function tempoRestante(x) {
    if (x.etapa === 0) return "calculando o tempo…";
    let passos = 0;
    if (x.tipo === "preparar") passos = (x.paginasTotal - x.paginasFeitas) / PAGINAS_OCR_POR_PASSO / x.vias.length;
    else if (x.tipo === "conferir" || x.tipo === "gravar") passos = (x.total - x.feitos);
    else {
      const ocr = x.form.ocr && !pastaPreparada(x.form.pasta);
      x.fila.forEach((a) => { passos += a.escaneado && ocr ? a.paginas / PAGINAS_OCR_POR_PASSO : 1; });
      x.vias.forEach((v) => { if (v && v.ocr) passos += (v.arquivo.paginas - v.pagina) / PAGINAS_OCR_POR_PASSO; });
      passos = passos / x.vias.length + 5;
    }
    const s = passos * SEGUNDOS_POR_PASSO;
    if (s < 50) return "menos de 1 min";
    return "cerca de " + Math.round(s / 60) + " min restantes";
  }

  /* ---------- Para os atalhos do painel: roda tudo de uma vez ---------- */

  function rodarAteOFim() {
    parar();
    let guarda = 5000;
    while (App.estado.execucao && guarda-- > 0) {
      const x = App.estado.execucao;
      x.sincrono = true;
      x.passos++;
      x.passosEtapa++;
      if (x.parando) {
        if (++x.passosParando >= 8) terminarInterrompida(x);
        continue;
      }
      if (x.tipo === "extrair" || x.tipo === "revisar") passoBusca(x);
      else if (x.tipo === "preparar") passoPreparar(x);
      else if (x.tipo === "conferir") passoConferir(x);
      else if (x.tipo === "gravar") passoGravar(x);
    }
    parar();
  }

  function avancar(n) {
    const x = App.estado.execucao;
    if (!x) return;
    for (let i = 0; i < n && App.estado.execucao === x && !x.pausada; i++) {
      x.passos++;
      x.passosEtapa++;
      if (x.tipo === "extrair" || x.tipo === "revisar") passoBusca(x);
    }
    App.render();
  }

  App.sim = {
    parar,
    tempoRestante,
    rodarAteOFim,
    avancar,
    pastaPreparada,
    nomeResultado,

    buscar(tipo) {
      comecar(novaExecucao(tipo));
    },

    preparar(pasta, estimativa) {
      const arquivos = D.arquivosDaPasta().filter((a) => a.tipo === "ponto");
      comecar(novaExecucao("preparar", {
        pasta, arquivos, fila: arquivos.slice(), paginasTotal: estimativa.faltam, paginasFeitas: 0, prontas: estimativa.prontas,
      }));
    },

    conferir(lista) {
      const total = lista.achadas.length + lista.invalidas.length + lista.naoConferem.length;
      comecar(novaExecucao("conferir", { lista, total }));
    },

    gravar(itens, desmarcadas) {
      const e = App.estado;
      const base = e.ultimaBusca || {
        form: e.form, pdfs: 0, paginas: 0, semTexto: 0, arquivosSemTexto: 0, ocrLidas: 0, ocrCache: 0, naoVerificados: [], duracao: 0,
      };
      const form = Object.assign({}, base.form, { destino: e.form.destino });
      comecar(novaExecucao("gravar", {
        itens, desmarcadas, total: itens.length, base: Object.assign({}, base, { form }), destinoFinal: nomeResultado(form), etapa: 0,
      }));
    },

    pedirParada() {
      const x = App.estado.execucao;
      if (!x || x.parando) return;
      x.parando = true;
      x.passosParando = 0;
      App.render();
    },
  };
})();
