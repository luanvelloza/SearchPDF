/*
 * Dados fictícios do protótipo. Na janela de verdade, tudo isto vem da busca do spdf
 * (eventos da 012); aqui só imita os números e os nomes para a tela ter conteúdo.
 */
(function () {
  "use strict";

  const MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
    "setembro", "outubro", "novembro", "dezembro"];
  const MESES_TITULO = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO",
    "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"];

  const PASTA_EXEMPLO = "D:\\RH\\2026";
  const DOCUMENTOS = "C:\\Users\\voce\\Documents";
  const DESTINO_PADRAO = DOCUMENTOS + "\\SearchPDF";

  const dois = (n) => String(n).padStart(2, "0");

  /* Os 48 PDFs de D:\RH\2026: 12 de cada tipo. Os pontos são escaneados. */
  function arquivosDaPasta() {
    const lista = [];
    for (let m = 1; m <= 12; m++) {
      lista.push({ caminho: "Contracheques\\contracheque_" + dois(m) + ".pdf", tipo: "contracheque",
        mes: m, paginas: 40, escaneado: false });
    }
    for (let m = 1; m <= 12; m++) {
      lista.push({ caminho: "Ponto\\ponto_" + MESES[m - 1] + ".pdf", tipo: "ponto", mes: m,
        paginas: 36 + (m % 5), escaneado: true });
    }
    for (let m = 1; m <= 12; m++) {
      lista.push({ caminho: "VA VT\\" + dois(m) + ".2026 Vale aliment. Vale transp.pdf",
        tipo: "vavt", mes: m, paginas: 8, escaneado: false, nuvem: m >= 7 });
    }
    for (let m = 1; m <= 12; m++) {
      lista.push({ caminho: "Admissões\\admissao_" + dois(m) + ".pdf", tipo: "admissao", mes: m,
        paginas: 3, escaneado: false, nuvem: m >= 7 });
    }
    lista.find((a) => a.caminho === "Contracheques\\contracheque_07.pdf").senha = true;
    lista.find((a) => a.caminho.startsWith("VA VT\\08.")).falhaDownload = true;
    return lista;
  }

  /* Comparação tolerante, como a do spdf: sem acentos, sem maiúsculas, espaços juntos. */
  function normalizar(texto) {
    return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
      .replace(/\s+/g, " ").trim();
  }
  const semAcento = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  const maiusculo = (t) => semAcento(t).toUpperCase().replace(/\s+/g, " ").trim();
  const titulo = (t) => t.trim().replace(/\s+/g, " ").split(" ")
    .map((p) => (/^(da|de|do|das|dos|e)$/i.test(p) ? p.toLowerCase()
      : p.charAt(0).toUpperCase() + p.slice(1).toLowerCase())).join(" ");

  /* Um nome parecido de outra pessoa: troca a última vogal do primeiro nome (Maria → Mario). */
  function vizinho(t) {
    const partes = maiusculo(t).split(" ");
    const p = partes[0];
    if (/\d/.test(p)) return p.slice(0, -1) + ((Number(p.slice(-1)) + 1) % 10);
    const troca = { A: "O", O: "A", E: "I", I: "E", U: "O" };
    for (let i = p.length - 1; i >= 0; i--) {
      if (troca[p[i]]) {
        partes[0] = p.slice(0, i) + troca[p[i]] + p.slice(i + 1);
        return partes.join(" ");
      }
    }
    return partes.join(" ") + "S";
  }
  /* Um erro típico de OCR: I lido como l, O lido como 0. */
  function erroOcr(t) {
    const m = maiusculo(t);
    const r = m.replace(/I/g, "l");
    return r === m ? m.replace(/O/g, "0") : r;
  }
  function semParticula(t) {
    const m = maiusculo(t);
    const r = m.replace(/ (DA|DE|DO|DAS|DOS|E) /g, " ");
    return r === m ? m.slice(0, -1) : r;
  }

  /*
   * As páginas candidatas para um termo. "exato" = o termo está na página (com a comparação
   * escolhida); "aprox" = só aparece com a busca aproximada, com a similaridade.
   */
  function candidatas(termo) {
    const U = maiusculo(termo);
    const T = titulo(termo);
    return [
      { arquivo: "Contracheques\\contracheque_03.pdf", pagina: 12, trecho: U },
      { arquivo: "Contracheques\\contracheque_04.pdf", pagina: 12, trecho: U },
      { arquivo: "Contracheques\\contracheque_05.pdf", pagina: 12, trecho: U },
      { arquivo: "Contracheques\\contracheque_06.pdf", pagina: 13, trecho: U },
      { arquivo: "VA VT\\01.2026 Vale aliment. Vale transp.pdf", pagina: 4, trecho: T },
      { arquivo: "VA VT\\02.2026 Vale aliment. Vale transp.pdf", pagina: 4, trecho: T },
      { arquivo: "VA VT\\03.2026 Vale aliment. Vale transp.pdf", pagina: 5, trecho: T },
      { arquivo: "Ponto\\ponto_marco.pdf", pagina: 30, trecho: semParticula(termo), ocr: true, sim: 86 },
      { arquivo: "Ponto\\ponto_abril.pdf", pagina: 30, trecho: U, ocr: true },
      { arquivo: "Ponto\\ponto_abril.pdf", pagina: 31, trecho: vizinho(termo), ocr: true, sim: 95 },
      { arquivo: "Ponto\\ponto_maio.pdf", pagina: 28, trecho: U, ocr: true },
      { arquivo: "Ponto\\ponto_maio.pdf", pagina: 29, trecho: vizinho(termo), ocr: true, sim: 95 },
      { arquivo: "Ponto\\ponto_junho.pdf", pagina: 13, trecho: erroOcr(termo), ocr: true, sim: 89 },
      { arquivo: "Ponto\\ponto_junho.pdf", pagina: 31, trecho: U, ocr: true },
    ];
  }

  /* Aplica as escolhas da busca às candidatas. */
  function encontrar(form, arquivosLidos) {
    const termo = form.termo.trim();
    if (!termo || normalizar(termo).includes("mario")) return [];
    let regex = null;
    if (form.modo === "regex") {
      try { regex = new RegExp(termo, "i"); } catch (e) { return []; }
    }
    const aproximada = form.aproximada && form.modo === "tolerante";
    const achadas = [];
    candidatas(termo).forEach((c) => {
      if (c.ocr && !form.ocr) return;
      if (arquivosLidos && !arquivosLidos.has(c.arquivo)) return;
      let exato;
      if (form.modo === "exata") exato = c.trecho.includes(termo);
      else if (regex) exato = regex.test(c.trecho);
      else exato = normalizar(c.trecho).includes(normalizar(termo));
      if (exato) achadas.push(Object.assign({}, c, { tipo: "exato" }));
      else if (aproximada && c.sim && c.sim >= form.limiar) {
        achadas.push(Object.assign({}, c, { tipo: "aprox" }));
      }
    });
    return achadas;
  }

  /* Como a página aparece na prévia (dados fictícios). */
  function pagina(achada) {
    const arq = arquivosDaPasta().find((a) => a.caminho === achada.arquivo) || { tipo: "outro", mes: 1 };
    const mes = MESES_TITULO[arq.mes - 1];
    if (arq.tipo === "ponto") {
      return { escaneada: true, topo: ["EMPRESA EXEMPLO LTDA", "Folha " + achada.pagina],
        titulo: "FOLHA DE PONTO — " + mes + "/2026", rotulo: "Funcionário:", linhas: 16, grade: true };
    }
    if (arq.tipo === "contracheque") {
      return { escaneada: false, topo: ["Empresa Exemplo Ltda", "CNPJ 00.000.000/0001-00"],
        titulo: "DEMONSTRATIVO DE PAGAMENTO — " + mes + "/2026", rotulo: "Nome:", linhas: 14, grade: true };
    }
    return { escaneada: false, topo: ["Empresa Exemplo Ltda", "Benefícios"],
      titulo: "Vale-alimentação e vale-transporte — " + dois(arq.mes) + ".2026", rotulo: "Beneficiário:",
      linhas: 18, grade: false };
  }

  /* A lista do Excel: as páginas da revisão anterior, com problemas típicos. */
  function listaDoExcel() {
    const form = { termo: "Maria José da Silva", modo: "tolerante", ocr: true, aproximada: true, limiar: 85 };
    const achadas = encontrar(form).filter((a) => a.arquivo !== "Ponto\\ponto_marco.pdf");
    return {
      nome: "revisao_maria.csv",
      pasta: DOCUMENTOS,
      termo: form.termo,
      achadas,
      invalidas: [12, 27],
      naoConferem: [{ arquivo: "Ponto\\ponto_marco.pdf", pagina: 8 }],
    };
  }

  window.Dados = {
    PASTA_EXEMPLO,
    DOCUMENTOS,
    DESTINO_PADRAO,
    arquivosDaPasta,
    encontrar,
    pagina,
    listaDoExcel,
    normalizar,
    historicoTermos: ["Maria José da Silva", "Marcos Antônio Ferreira", "Mariana Costa Lima",
      "Thiago Ramos Pereira", "Ana Paula Souza"],
    historicoPastas: [PASTA_EXEMPLO, "D:\\RH\\2025", "D:\\RH\\2026\\Ponto", "E:\\Arquivo morto"],
    pastasExistentes: [PASTA_EXEMPLO, "D:\\RH\\2025", "D:\\RH\\2026\\Ponto", DOCUMENTOS,
      DESTINO_PADRAO, "C:\\Users\\voce\\Desktop", "C:\\Users\\voce\\Downloads"],
    listasSalvas: ["revisao_maria.csv", "ponto_marco_conferido.csv"],
  };
})();
