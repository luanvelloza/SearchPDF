/*
 * Todos os textos do SearchPDF (specs/013-gui contracts/ui.md §4).
 * O Python manda códigos e dados pela ponte; o português fica aqui. Os termos são os mesmos da
 * linha de comando ("aproximados", "não verificados", "execução interrompida", "texto
 * guardado"), mas nenhum texto fala do terminal, de opções ou da configuração por comando.
 * tests/architecture/test_gui_texts.py confere que todo código de erro e todo motivo tem texto.
 */
(function () {
  "use strict";

  /* Erros que a ponte devolve ({"error": {"code", "field", "params"}}). {nome} vem de params. */
  const erros = {
    term_empty: "Digite o que procurar: um nome, CPF ou matrícula.",
    term_invalid: "Este termo não pode ser procurado. Confira o que foi digitado.",
    regex_invalid: "A expressão regular tem um erro ({detail}). Corrija a regra ou use a comparação tolerante.",
    input_empty: "Escolha a pasta onde estão os PDFs.",
    input_missing: "Esta pasta não existe. Confira o caminho ou escolha outra pasta.",
    input_not_folder: "Isto é um arquivo, não uma pasta. Escolha a pasta onde estão os PDFs.",
    output_empty: "Escolha onde salvar o resultado.",
    output_inside_input: "O resultado não pode ficar dentro da pasta dos PDFs, para nada se misturar aos originais. Escolha outra pasta.",
    output_blocked: "Há um arquivo com este nome no caminho do destino. Escolha outra pasta.",
    input_protected: "O SearchPDF não grava nada dentro da pasta dos PDFs, e esta busca precisaria gravar ali. Escolha outra pasta de destino.",
    threshold_range: "Use um número de 0 a 100.",
    value_range: "Este valor está fora da faixa permitida. Use um dos valores indicados.",
    options_conflict: "Estas escolhas não combinam entre si. Confira as opções desta busca e as Preferências.",
    engine_missing: "O leitor de páginas escaneadas ({engine}) não está pronto neste computador. Desligue “Incluir páginas escaneadas” ou escolha outro motor nas Preferências.",
    log_inside_input: "O registro completo não pode ficar dentro da pasta dos PDFs. Desligue “Gravar o registro completo” nas Preferências.",
    log_is_folder: "O registro completo não pôde ser criado. Apague os registros nas Preferências e tente de novo.",
    log_blocked: "O registro completo não pôde ser gravado. Apague os registros nas Preferências e tente de novo.",
    log_is_list: "O registro completo não pode ser gravado sobre a lista. Desligue “Gravar o registro completo” nas Preferências.",
    workers_range: "Escolha “Automático” ou um número de 1 em diante.",
    busy: "Já há uma busca em andamento nesta janela. Espere terminar ou pare a busca.",
    list_unusable: "Esta lista não pode ser usada ({detail}). Abra uma lista salva pelo SearchPDF.",
    exists: "Já existe um arquivo com este nome. Escolha outro nome: nada foi gravado.",
    not_listed: "Esta página não está em nenhuma lista desta janela. Abra a lista de novo.",
    missing: "Este arquivo ou pasta não existe mais. Talvez tenha sido movido ou apagado.",
    cache_in_use: "O texto guardado está em uso por outra busca. Tente de novo quando ela terminar.",
    invalid_value: "Valor não aceito. Use um dos valores indicados.",
    config_unreadable: "As preferências não puderam ser lidas e voltaram ao padrão. Uma cópia do arquivo antigo foi guardada.",
    unexpected: "Algo deu errado e a ação não foi concluída. Tente de novo; se repetir, mande os detalhes para quem dá suporte.",
  };

  /* Por que um PDF não foi verificado (FailureReason). O que aconteceu e o que fazer. */
  const motivos = {
    PASSWORD: "protegido por senha. Abra no leitor de PDF e salve uma cópia sem senha",
    CORRUPT: "arquivo corrompido ou inválido. Tente abrir no leitor de PDF; se não abrir, peça uma cópia nova",
    CLOUD_DOWNLOAD: "falha ao baixar do OneDrive. Confira a internet e o OneDrive e procure de novo",
    CLOUD_SKIPPED: "só na nuvem, não foi baixado. Procure de novo e escolha “Baixar e verificar”",
    READ_ERROR: "falha de leitura. Confira se o arquivo está aberto em outro programa e procure de novo",
    WRITE_ERROR: "falha ao gravar o resultado. Confira se há espaço no disco e se a pasta de destino pode ser gravada, ou escolha outra pasta",
    OCR_ERROR: "falha no OCR. Procure de novo; se repetir, tente outro motor nas Preferências",
    UNEXPECTED: "erro inesperado. Procure de novo; se repetir, mande os detalhes para quem dá suporte",
    INTERRUPTED: "execução interrompida antes de chegar nele. Procure de novo para verificá-lo",
  };

  /* Resumos especiais. */
  const resumo = {
    semPdfs: "Nenhum PDF nesta pasta",
    semPdfsDica: "Confira se escolheu a pasta certa, ou inclua as subpastas em Mais opções.",
    nada: "Nenhuma página encontrada",
    interrompida: "Execução interrompida",
  };

  const abas = {
    rotulo: "Partes do SearchPDF",
    procurar: "Procurar",
    escaneadas: "Páginas escaneadas",
    preferencias: "Preferências",
    ocupada: "Disponível quando a busca terminar",
  };

  /* As explicações atrás do "?": [título, HTML]. */
  const ajudas = {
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

  /* As etapas do andamento, por tipo de execução. */
  const etapas = {
    extrair: ["Procurando os PDFs", "Verificando os PDFs", "Gravando o resultado"],
    revisar: ["Procurando os PDFs", "Verificando os PDFs", "Montando a lista"],
    preparar: ["Procurando os PDFs", "Lendo as páginas escaneadas"],
    conferir: ["Lendo a lista", "Conferindo as páginas"],
    gravar: ["Gravando o resultado"],
  };

  /* Caixas que aparecem antes de a janela abrir de verdade, ou ao fechar. */
  const janela = {
    erroTitulo: "Algo deu errado",
    verDetalhes: "Ver detalhes",
    fecharTitulo: "Parar a busca e fechar?",
    fecharCorpo: "O que já terminou fica gravado. Os PDFs que faltaram aparecem como “execução interrompida” na próxima busca.",
    pararEFechar: "Parar e fechar",
    continuar: "Continuar a busca",
    parando: "Parando…",
  };

  /* Troca {nome} pelos parâmetros; um parâmetro que falta some sem deixar a chave à vista. */
  function formatar(texto, params) {
    return String(texto).replace(/\{(\w+)\}/g, (_, nome) =>
      params && params[nome] !== undefined && params[nome] !== null ? String(params[nome]) : "");
  }

  /* O texto de um erro da ponte. */
  function erro(e) {
    const codigo = e && e.code;
    return formatar(erros[codigo] || erros.unexpected, e && e.params);
  }

  window.Textos = { erros, motivos, resumo, abas, ajudas, etapas, janela, formatar, erro };
})();
