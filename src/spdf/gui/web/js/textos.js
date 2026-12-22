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
    engine_missing: "O leitor de páginas escaneadas ({engine}) não está pronto neste computador. {instalar} Ou desligue “Incluir páginas escaneadas”.",
    fill_engine_missing: "O leitor de páginas escaneadas ({engine}) não está pronto neste computador, e a preparação depende dele. {instalar}",
    fill_too_big: "O texto desta pasta ocuparia cerca de {bytes}, e o limite do texto guardado é {limit_bytes}. Aumente o limite nas Preferências para {suggested_gb} GB, ou prepare uma pasta menor.",
    cache_unusable: "O texto guardado não pode ser usado agora. Feche outros programas que estejam lendo páginas escaneadas e tente de novo.",
    cache_inside_input: "O texto lido é guardado neste computador, e o lugar dele fica dentro desta pasta. O SearchPDF não grava nada na pasta dos PDFs: escolha outra pasta.",
    log_inside_input: "O registro completo não pode ficar dentro da pasta dos PDFs. Desligue “Gravar o registro completo” nas Preferências.",
    log_is_folder: "O registro completo não pôde ser criado. Apague os registros nas Preferências e tente de novo.",
    log_blocked: "O registro completo não pôde ser gravado. Apague os registros nas Preferências e tente de novo.",
    log_is_list: "O registro completo não pode ser gravado sobre a lista. Desligue “Gravar o registro completo” nas Preferências.",
    workers_range: "Escolha “Automático” ou um número de 1 em diante.",
    busy: "Já há uma busca em andamento nesta janela. Espere terminar ou pare a busca.",
    list_unusable: "{detail}. Confira o arquivo no Excel ou abra outra lista salva pelo SearchPDF.",
    list_engine_missing: "Esta lista tem páginas lidas com um leitor de páginas escaneadas ({engine}) que não está pronto neste computador. Procure de novo aqui, com o leitor escolhido nas Preferências.",
    list_inside_input: "A lista não pode ficar dentro da pasta dos PDFs, para nada se misturar aos originais. Escolha outra pasta.",
    list_not_saved: "A lista não pôde ser gravada neste lugar. Confira se há espaço no disco e se a pasta pode ser gravada, ou escolha outra pasta.",
    exists: "Já existe um arquivo com este nome. Escolha outro nome: nada foi gravado.",
    not_listed: "Esta página não está em nenhuma lista desta janela. Abra a lista de novo.",
    missing: "Este arquivo ou pasta não existe mais. Talvez tenha sido movido ou apagado.",
    cache_in_use: "O texto guardado está em uso por outra busca. Tente de novo quando ela terminar.",
    keep_text_needed: "Antes de ler as páginas escaneadas, escolha se o texto lido pode ficar guardado neste computador.",
    keep_text_no: "Preparar uma pasta serve para guardar o texto lido, e você escolheu não guardar.",
    unknown_link: "Este link não existe no SearchPDF.",
    invalid_value: "Valor não aceito. Use um dos valores indicados.",
    config_unreadable: "O arquivo das preferências está com defeito, e nada foi mudado. Nas Preferências, escolha “Começar de novo com os valores padrão”.",
    config_not_saved: "As preferências não puderam ser gravadas, e nada foi mudado. Confira se há espaço no disco e tente de novo.",
    unexpected: "Algo deu errado e a ação não foi concluída. Tente de novo; se repetir, mande os detalhes para quem dá suporte.",
  };

  /* Como instalar o leitor de páginas escaneadas, só quando a pessoa pede o OCR (US5). */
  const instalarMotor = {
    windows: "No Windows, abra Configurações, Hora e idioma, Idioma e região, Português (Brasil), Opções de idioma, e instale o Reconhecimento óptico de caracteres.",
    outro: "Peça a instalação a quem cuida do computador, ou escolha outro motor nas Preferências.",
  };
  const comoInstalar = (motor) => instalarMotor[motor] || instalarMotor.outro;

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

  /* O título da caixa de um erro conhecido que não é de um campo. */
  const titulos = {
    busy: "Espere a busca terminar",
    list_unusable: "Esta lista não pode ser usada",
    list_engine_missing: "Esta lista não pode ser conferida aqui",
    exists: "A lista não foi salva",
    list_inside_input: "A lista não foi salva",
    list_not_saved: "A lista não foi salva",
    missing: "Não encontrado",
    fill_engine_missing: "O leitor de páginas escaneadas não está pronto",
    fill_too_big: "Não cabe no limite do texto guardado",
    cache_unusable: "Não deu para preparar a pasta",
    cache_in_use: "O texto não foi apagado",
    keep_text_needed: "Falta escolher se o texto fica guardado",
    keep_text_no: "A pasta não foi preparada",
    config_unreadable: "As preferências não foram mudadas",
    config_not_saved: "As preferências não foram mudadas",
    outro: "Não deu para continuar",
  };

  /* Por que uma página da lista não confere mais (UnconfirmedReason). */
  const naoConfere = {
    NOT_FOUND: "o termo não está mais nesta página",
    NO_TEXT: "a página não tem texto e pode ser escaneada. Procure de novo com “Incluir páginas escaneadas”",
    OCR_OFF: "a página foi lida como escaneada, e agora as páginas escaneadas não estão incluídas",
    FUZZY_OFF: "a página é aproximada, e a busca aproximada está desligada",
    NOT_IN_FILE: "o termo não está mais neste PDF",
    ENGINE_CHANGED: "a página foi lida por outro leitor de páginas escaneadas",
  };

  /* A lista para revisar (FR-016 a FR-018). */
  const lista = {
    tituloLista: "Lista: {nome}",
    nenhumaConfere: "nenhuma página confere",
    soVer: "Só para ver: a extração já foi feita",
    desmarque: "desmarque o que não é da pessoa",
    avisos: "Avisos desta lista",
    mostrar: "Mostrar",
    todas: "Todas",
    soAprox: "Só aproximadas",
    marcarTodas: "Marcar todas",
    desmarcarTodas: "Desmarcar todas",
    desmarcarAprox: "Desmarcar as aproximadas",
    marcadas: "{n} de {total} marcadas",
    extrair: "Extrair",
    arquivo: "Arquivo",
    pagina: "Pág.",
    tipo: "Tipo",
    trecho: "Trecho lido",
    verPagina: "Ver a página",
    tabela: "Páginas encontradas. Setas para andar, espaço para marcar ou desmarcar, Enter para ampliar a página",
    tabelaVer: "Páginas encontradas. Setas para andar, Enter para ampliar a página",
    extrairPagina: "Extrair a página {n} de {arquivo}",
    exato: "exato",
    aprox: "aprox. {n}%",
    ocrDica: "Página escaneada, lida com OCR",
    extrairUma: "Extrair a página marcada",
    extrairVarias: "Extrair as {n} páginas marcadas",
    nenhumaMarcada: "Nenhuma página marcada",
    marqueUma: "Marque ao menos uma página para extrair.",
    destino: "O resultado vai para",
    semDestino: "(escolha uma pasta)",
    trocar: "Trocar…",
    salvar: "Salvar lista…",
    salva: "Lista salva: {caminho} ({paginas}).",
    fechar: "Fechar a lista",
    voltarResumo: "Voltar ao resumo",
    linha: "linha",
    linhas: "linhas",
    invalida: "{linhas} da lista: {motivo}",
    naoConfere: "{arquivo}, página {n} ({linhas} da lista): {motivo}",
    naoConfereArquivo: "{arquivo} ({linhas} da lista): {motivo}",
    destinoTitulo: "Escolha outra pasta para o resultado",
    escolherDestino: "Escolher a pasta…",
    cancelar: "Cancelar",
    fecharTitulo: "Fechar a lista sem extrair?",
    fecharCorpo: "As páginas marcadas não foram extraídas nem salvas. Para voltar a elas, será preciso procurar de novo.",
    fecharCorpoLista: "As marcas que você mudou não foram extraídas nem salvas. O arquivo da lista continua como estava.",
    continuar: "Continuar na lista",
  };

  /* A página encontrada, ao lado da lista e ampliada (FR-020). */
  const vista = {
    abrindo: "Abrindo a página…",
    sumiu: "Este arquivo não está mais na pasta. Talvez tenha sido movido ou apagado; procure de novo.",
    ilegivel: "Não deu para mostrar esta página: o PDF pode estar com senha, com defeito ou sem permissão de leitura. Tente “Abrir o PDF”.",
    descricao: "Página {n} de {arquivo}",
    semDestaqueOcr: "Página escaneada: o termo não aparece destacado.",
    semDestaque: "O termo não pôde ser destacado nesta página.",
    trechoLido: "Trecho lido:",
    zoom: "Zoom e rotação da página",
    diminuir: "Diminuir o zoom",
    diminuirDica: "Diminuir (−)",
    aumentar: "Aumentar o zoom",
    aumentarDica: "Aumentar (+)",
    ajustar: "Ajustar à largura",
    ajustarDica: "Ajustar à largura (0)",
    girar: "Girar",
    girarDica: "Girar para a direita (R). Muda só o que aparece aqui, não o PDF",
    paginaEncontrada: "Página encontrada",
    divisoria: "Largura da página ao lado da lista. Setas ← e → mudam a largura",
    divisoriaDica: "Arraste para mudar a largura da página. Dois cliques voltam ao tamanho original",
    divisoriaValor: "A página ocupa {n}% da janela",
    ampliar: "Ampliar",
    ampliarDica: "Ver a página grande (Enter)",
    rotuloPrevia: "Página. + e − mudam o zoom; R gira; arraste para mover",
    rotuloAmpliada: "Página. + e − mudam o zoom; R gira; setas ← e → trocam de página",
    anterior: "Anterior",
    anteriorDica: "Página encontrada anterior",
    proxima: "Próxima",
    proximaDica: "Próxima página encontrada",
    abrirPdf: "Abrir o PDF",
    abrirPdfDica: "Abre o PDF inteiro no leitor de PDF",
    fechar: "Fechar",
    fecharDica: "Fechar (Esc)",
    extrairEsta: "Extrair esta página",
  };

  /* A tela Procurar (FR-005 a FR-007). */
  const procurar = {
    titulo: "Procurar páginas",
    sub: "Encontre as páginas de uma pessoa em vários PDFs e separe-as em PDFs novos.",
    termo: "O que procurar",
    termoExemplo: "Nome, CPF ou matrícula. Ex.: Maria José da Silva",
    pasta: "Onde estão os PDFs",
    pastaExemplo: "Escolha a pasta ou arraste-a para esta janela",
    ultimasPastas: "Últimas pastas usadas",
    ultimosDestinos: "Últimas pastas usadas para o resultado",
    pastaPadrao: "pasta padrão",
    escolher: "Escolher…",
    escolherOutra: "Escolher outra…",
    destino: "Onde salvar o resultado",
    ocr: "Incluir páginas escaneadas (OCR)",
    maisOpcoes: "Mais opções",
    alteradasDica: "Opções diferentes das Preferências, só nesta busca",
    comoComparar: "Como comparar",
    tolerante: "Tolerante",
    exata: "Exata",
    regex: "Expressão regular",
    aproximada: "Busca aproximada",
    soTolerante: "Só com a comparação tolerante.",
    similaridade: "Similaridade mínima",
    ondeProcurar: "Onde procurar",
    subpastas: "Incluir subpastas",
    nuvem: "Baixar os arquivos que estão só na nuvem do OneDrive",
    incluir: "Só caminhos com",
    incluirExemplo: "(ex.: *2026*)",
    excluir: "Ignorar caminhos com",
    excluirExemplo: "(ex.: *backup*)",
    semFiltro: "nenhum filtro",
    cartaoOcr: "Páginas escaneadas (OCR)",
    motor: "Motor",
    orientacao: "Orientação do conteúdo",
    ocrDesligado: "Valem quando “Incluir páginas escaneadas” está ligado.",
    resultado: "Resultado",
    relatorio: "Gerar o relatório (relatorio.csv)",
    porPagina: "Um PDF por página encontrada",
    extrair: "Extrair páginas",
    revisar: "Revisar antes de extrair",
    abrirLista: "Abrir uma lista salva…",
    termosRecentes: "Últimos termos procurados · só neste computador",
    pastasRecentes: "Últimas pastas usadas · só neste computador",
    apagarHistorico: "Apagar histórico",
    naoEncontrada: "não encontrada",
    escolherPasta: "Escolher a pasta dos PDFs",
    escolherDestino: "Onde salvar o resultado",
  };

  /* Os motores de OCR e a orientação das páginas escaneadas. */
  const motores = {
    windows: "Windows (já vem no computador)",
    rapidocr: "RapidOCR",
    naoInstalado: "não instalado",
  };
  const motoresCurtos = { windows: "Windows", rapidocr: "RapidOCR" };
  const rotacoes = [["auto", "Automática (padrão)"], ["cw", "Girar para a direita"],
    ["ccw", "Girar para a esquerda"], ["180", "De cabeça para baixo"], ["none", "Não girar"]];

  /* Soltar uma pasta na janela (FR-005). */
  const soltar = {
    varias: "Solte uma pasta só: a pasta onde estão os PDFs.",
    nada: "Não deu para ler o caminho do que foi solto. Use “Escolher…”.",
  };

  /* Perguntas durante a busca (FR-013). {n} e {tamanho} vêm da pergunta. */
  const perguntas = {
    nuvemTitulo: "Arquivos só na nuvem do OneDrive",
    nuvemCorpo: "{n} desta pasta estão só na nuvem ({tamanho}). Para verificá-los, é preciso baixá-los agora.",
    nuvemDica: "Os que forem pulados aparecem no resumo como não verificados.",
    baixar: "Baixar e verificar",
    pular: "Pular",
  };

  /* O resumo de uma busca (FR-009, FR-010). {nome} vem dos números da execução. */
  const resumo = {
    semPdfs: "Nenhum PDF nesta pasta",
    semPdfsDica: "Confira se escolheu a pasta certa, ou inclua as subpastas em Mais opções.",
    subpastasTitulo: "Os PDFs podem estar nas subpastas",
    subpastasCorpo: "Esta busca não incluiu as subpastas.",
    deNovoSubpastas: "Procurar de novo incluindo as subpastas",
    nada: "Nenhuma página encontrada",
    interrompida: "Execução interrompida",
    interrompidaSub: "Você parou a busca. O que terminou foi gravado.",
    interrompidaNada: "Você parou a busca. Nada foi gravado.",
    naoGravou: "Nenhuma página pôde ser gravada",
    naoGravouSub: "As páginas foram encontradas, mas o resultado não pôde ser gravado. Veja o motivo abaixo.",
    extraidas: "{paginas} de {pdfs}",
    terminouEm: "terminou em {tempo}",
    semEscaneadas: "sem as páginas escaneadas",
    grafiaTitulo: "Confira a grafia",
    grafiaTolerante: "A busca tolerante já ignora maiúsculas, acentos e espaços. Tente só o sobrenome, ou o CPF.",
    grafiaExata: "A busca exata compara letra por letra. Tente a comparação tolerante em Mais opções.",
    grafiaRegex: "A busca por expressão regular segue a regra digitada. Tente a comparação tolerante em Mais opções.",
    naoVerificadosCorpo: "A pessoa pode estar neles. Veja o motivo de cada um:",
    falhasOcrCorpo: "O texto destas páginas não pôde ser lido; a pessoa pode estar nelas. Procure de novo; se repetir, tente outro motor nas Preferências.",
    pagina: "página {n}",
    semTextoTitulo: "{paginas} sem texto não foram verificadas",
    semTextoCorpo: "Estão em {pdfs} e podem ser escaneadas (folhas de ponto, por exemplo). Esta busca não incluiu as páginas escaneadas; a pessoa pode aparecer nelas.",
    deNovoOcr: "Procurar de novo incluindo as escaneadas",
    deNovoOcrDica: "o que já foi lido antes é reaproveitado",
    aproxTitulo: "{paginas} em {pdfs} — revise",
    aproxCorpo: "Estão na subpasta aproximados. Nomes parecidos de outras pessoas podem aparecer.",
    verificados: "PDFs verificados · {paginas}",
    semTextoEntre: "{n} sem texto",
    todasExatas: "todas exatas",
    exatasAprox: "{exatas} exatas, {aprox} aproximadas",
    ocrLidas: "páginas escaneadas lidas com OCR ({motor})",
    ocrGuardadas: "{n} do texto já guardado",
    ocrNaoIncluidas: "páginas escaneadas não incluídas nesta busca",
    aproxDesligadaCurta: "A busca aproximada não vale para termos com menos de 3 letras e ficou desligada nesta busca.",
    aproxDesligadaExata: "A busca aproximada só vale com a comparação tolerante e ficou desligada nesta busca.",
    gerados: "PDFs gerados",
    resultadoEm: "Resultado em",
    abrirPasta: "Abrir a pasta do resultado",
    abrirRelatorio: "Abrir o relatório",
    novaBusca: "Nova busca",
    naLista: "na lista {lista}",
    voltarLista: "Voltar à lista",
    verPaginas: "Ver as páginas",
    verAprox: "Ver as aproximadas",
    revisarParcial: "Revisar as {paginas}",
    maisN: "… e mais {n}",
    verTodos: "ver todos",
  };

  /* O andamento (FR-011, FR-012). */
  const andamento = {
    procurando: "Procurando “{termo}”",
    em: "em {pasta}",
    comEscaneadas: "com as páginas escaneadas",
    preparando: "Preparando {pasta}",
    preparandoSub: "Lendo as páginas escaneadas agora, para as próximas buscas saírem rápidas",
    conferindo: "Conferindo a lista {lista}",
    conferindoSub: "Confere se o termo ainda está em cada página da lista, antes de extrair",
    gravando: "Extraindo {paginas}",
    etapas: "Etapas",
    rotulo: "Andamento",
    procurandoPdfs: "Procurando os PDFs…",
    lendoLista: "Lendo a lista…",
    contagem: "{n} de {total}",
    lendo: "Lendo com OCR agora",
    paginaDe: "página {n} de {total}",
    ateAgora: "até agora",
    calculando: "calculando o tempo…",
    menosDeUmMin: "menos de 1 min",
    cercaDeMin: "cerca de {n} min",
    cercaDeHoras: "cerca de {h} h {m} min",
    parar: "Parar",
    parando: "Parando…",
    parandoTitulo: "Parando com segurança",
    parandoCorpo: "Nenhum PDF novo começa. O que terminou fica gravado; os PDFs que faltaram aparecem no resumo como “execução interrompida”, e a próxima busca não precisa ler de novo as páginas já lidas com OCR.",
    parandoPreparar: "A leitura termina na página atual. O que foi lido fica guardado, e dá para continuar depois.",
    parandoRestante: "terminando a página em leitura",
    escPara: "Esc também para.",
    dicaExtrair: "O que já terminou fica gravado.",
    dicaNada: "Nada é extraído nesta etapa.",
    dicaPreparar: "O que já foi lido fica guardado.",
  };

  /* A aba "Páginas escaneadas" (FR-022, FR-023). */
  const escaneadas = {
    titulo: "Preparar uma pasta",
    explicacao: "Leia antes as páginas escaneadas de uma pasta, por exemplo no fim do dia, para as buscas seguintes saírem rápidas. As buscas continuam precisando de “Incluir páginas escaneadas”.",
    subpastas: "Incluir subpastas",
    preparar: "Preparar a pasta",
    prepararDica: "Primeiro conta as páginas e mede o tempo; depois pergunta se deve continuar.",
    semPdfs: "Confira se escolheu a pasta certa.",
    semPdfsSubpastas: "Confira se escolheu a pasta certa, ou marque “Incluir subpastas”.",
    parado: "Parado: {lidas}",
    paradoCorpo: "O que foi lido fica guardado. Preparar de novo continua de onde parou.",
    paradoNaContagem: "A contagem das páginas não terminou, e nada foi lido.",
    continuarPreparo: "Continuar a preparação",
    adiado: "{faltam}",
    adiadoCorpo: "{lidas} para medir o tempo, que ficam guardadas. O resto ficou para depois.",
    adiadoNada: "Nada foi lido. A leitura ficou para depois.",
    prepararAgora: "Preparar agora",
    pronta: "Pasta pronta",
    prontaCorpo: "{lidas}. As buscas nesta pasta com “Incluir páginas escaneadas” vão sair rápidas.",
    jaLida: "{paginas}, já lidas antes. As buscas nesta pasta com “Incluir páginas escaneadas” vão sair rápidas.",
    semEscaneadas: "Nenhuma página escaneada nesta pasta",
    semEscaneadasCorpo: "Todas as páginas têm texto. As buscas aqui já são rápidas.",
    comProblemas: "{lidas}, com problemas",
    comProblemasCorpo: "O que foi lido fica guardado. Veja abaixo o que não pôde ser lido.",
    naoCouberam: "{paginas} agora não couberam no limite do texto guardado e já saíram. Aumente o limite nas Preferências.",
    naoLidosCorpo: "As páginas deles não foram preparadas. Veja o motivo de cada um:",
    falhasCorpo: "O texto destas páginas não pôde ser lido ou guardado. Prepare de novo; se repetir, tente outro motor nas Preferências.",
    textoGuardado: "Texto já lido, guardado neste computador",
    apagar: "Apagar…",
    carregando: "Vendo o que já foi lido…",
    motor: "Motor",
    situacao: "Situação",
    paginas: "Páginas",
    espaco: "Espaço",
    emUso: "em uso",
    motorPronto: "pronto",
    naoPronto: "não está pronto",
    naoInstalado: "não instalado",
    vazio: "vazio",
    ocupa: "Ocupa {usado} de {limite}. Ao passar do limite, sai o texto usado há mais tempo; o limite muda nas Preferências.",
    privado: "Fica criptografado: só a sua conta do Windows consegue ler.",
    perguntaTitulo: "Ler mais {paginas}?",
    perguntaTempo: "A leitura leva {tempo}.",
    perguntaSemTempo: "Não deu para medir quanto tempo a leitura leva.",
    perguntaSai: "Para caber no limite, {tamanho} do texto usado há mais tempo vão sair.",
    perguntaDica: "Dá para continuar usando o computador, e para parar e continuar depois sem perder o que foi lido.",
    agoraNao: "Agora não",
    continuar: "Continuar",
    apagarTitulo: "Apagar o texto já lido?",
    apagarQual: "De qual motor",
    todosOsMotores: "Todos os motores",
    apagarCorpo: "As páginas escaneadas vão precisar ser lidas de novo na próxima busca que as incluir. Os PDFs não mudam.",
    cancelar: "Cancelar",
    apagarAgora: "Apagar",
    apagado: "Texto apagado: {paginas}, {tamanho} liberados.",
    apagadoDepois: "Texto apagado: {paginas}. O espaço é liberado quando a outra busca em andamento terminar.",
  };

  /* A aba "Preferências" (FR-024, FR-027, FR-032 a FR-034). chaves: [rótulo, explicação]. */
  const preferencias = {
    titulo: "Preferências",
    carregando: "Lendo as preferências…",
    padrao: "padrão",
    alterado: "alterado",
    voltar: "voltar ao padrão",
    voltarRotulo: "Voltar ao padrão: {nome}",
    ligado: "Ligado",
    desligado: "Desligado",
    aparencia: "Aparência",
    tema: "Tema",
    temas: [["sistema", "Como o Windows"], ["claro", "Claro"], ["escuro", "Escuro"]],
    temaDescricao: "“Como o Windows” acompanha o modo claro ou escuro do computador.",
    emTodaBusca: "Em toda busca",
    cartaoOcr: "Páginas escaneadas (OCR)",
    chaves: {
      "ocr.enabled": ["Incluir páginas escaneadas (OCR)", "Lê também as páginas que são só imagem. Dá para mudar em cada busca, na tela Procurar."],
      "fuzzy.enabled": ["Busca aproximada", "Também encontra nomes lidos com pequenos erros. Essas páginas vão para a subpasta aproximados."],
      "fuzzy.threshold": ["Similaridade mínima", "De 0 a 100%. Menor encontra mais páginas, e mais nomes parecidos de outras pessoas."],
      "run.workers": ["Usar vários processos", "Quantos PDFs são lidos ao mesmo tempo. Menos deixa o computador mais leve durante a busca."],
      "ocr.engine": ["Motor", "Quem lê as páginas escaneadas."],
      "ocr.rotate": ["Orientação do conteúdo", "Para páginas escaneadas de lado ou de cabeça para baixo."],
      "ocr.dpi": ["Resolução da leitura", "De 72 a 600 pontos por polegada. Maior lê melhor letras pequenas, mas demora mais."],
      "ocr.min_chars": ["Páginas com pouco texto", "Páginas com menos letras que isto são lidas como escaneadas."],
      "ocr.cache_max": ["Limite do texto guardado", "Espaço máximo do texto já lido. Ao passar, sai o usado há mais tempo."],
      "ocr.keep_text": ["Guardar o texto lido", "Fica neste computador, criptografado, para as próximas buscas serem mais rápidas. “Perguntar” pergunta na próxima busca com páginas escaneadas."],
    },
    guardarOpcoes: [["ask", "Perguntar"], ["yes", "Sim"], ["no", "Não"]],
    apagarGuardadoTitulo: "Apagar também o que já está guardado ({paginas})?",
    apagarGuardadoCorpo: "Daqui para frente, o texto lido não fica guardado. O que já está guardado pode ser apagado agora ou mantido para as próximas buscas.",
    apagar: "Apagar",
    manter: "Manter",
    guardadoApagado: "Texto guardado apagado: {paginas}.",
    automatico: "Automático ({n})",
    umPorVez: "1 (um PDF por vez)",
    naoPronto: "não está pronto",
    motorNaoPronto: "Este motor não está pronto.",
    excedente: "Hoje ele ocupa {tamanho}: o excesso sai na próxima busca com páginas escaneadas.",
    invalidoFaixa: "Use um número de {min} a {max}. O valor anterior continua valendo.",
    invalidoMinimo: "Use um número inteiro, {min} ou mais. O valor anterior continua valendo.",
    invalido: "Este valor não vale. O anterior continua valendo.",
    historico: "Histórico",
    lembrarTermos: "Lembrar os últimos termos procurados",
    historicoDescricao: "Guardados: {pastas} e {termos}. Ficam só neste computador e nunca saem dele. Desligar apaga os termos guardados.",
    apagarHistoricoTitulo: "Apagar o histórico?",
    apagarHistoricoCorpo: "As últimas pastas e os últimos termos procurados deixam de ser sugeridos. Os resultados já gravados não mudam.",
    historicoApagado: "Histórico apagado.",
    registros: "Registros técnicos",
    gravarLog: "Gravar o registro completo de cada busca",
    logDescricao: "Serve para investigar um problema. Os registros não são criptografados, para você poder ler. O registro completo tem também o que você procurou. Os registros podem ter nomes de arquivos e pastas; ficam no máximo os 10 mais recentes, por 30 dias.",
    registrosOcupam: "Ocupam {tamanho}, em {arquivos}.",
    semRegistros: "Nada guardado agora.",
    apagarRegistros: "Apagar registros",
    apagarRegistrosTitulo: "Apagar os registros técnicos?",
    apagarRegistrosCorpo: "Os detalhes dos erros e os registros completos das buscas são apagados deste computador.",
    registrosApagados: "Registros apagados: {tamanho} liberados.",
    cancelar: "Cancelar",
    ilegivelTitulo: "As preferências não puderam ser lidas",
    ilegivelCorpo: "O arquivo delas está com defeito, e valem os valores padrão. Para mudar uma preferência, é preciso começar de novo; uma cópia do arquivo antigo fica guardada.",
    recomecar: "Começar de novo com os valores padrão",
    recomecado: "Preferências de volta ao padrão. A cópia do arquivo antigo ficou guardada.",
    problemaTitulo: "Parte das preferências não pôde ser usada",
    problemaCorpo: "No lugar dela, valem os valores padrão. Mudar qualquer preferência aqui corrige o arquivo.",
    valorIgnorado: "{nome}: o valor gravado não é aceito",
    itemDesconhecido: "“{nome}”: este item não existe no SearchPDF",
    avisoIlegivel: "O arquivo delas está com defeito. As buscas funcionam, com os valores padrão.",
    avisoProblema: "As buscas funcionam; no lugar do que não vale, são usados os valores padrão.",
    abrir: "Abrir as Preferências",
    fecharAviso: "Fechar o aviso",
    antigoTitulo: "O texto já lido das páginas escaneadas foi apagado",
    antigoCorpo: "Ele foi guardado pela versão anterior e não era criptografado. As páginas escaneadas serão lidas de novo quando forem necessárias.",
    entendi: "Entendi",
    sobre: "Sobre",
    versao: "Versão",
    versaoDe: "SearchPDF {versao} · {edicao}",
    links: "Mais informações",
    linksDescricao: "Abrem no navegador.",
    politica: "Política de privacidade",
    projeto: "Página do projeto",
    linkNaoAbriu: "O navegador não abriu. Copie o endereço:",
    enderecoRotulo: "Endereço de {nome}",
  };

  /* "Guardar o texto das páginas escaneadas?" antes da primeira leitura (014, contracts/janela.md §1 e §3). */
  const guardar = {
    titulo: "Guardar o texto das páginas escaneadas?",
    corpo: "O texto lido fica guardado neste computador, criptografado, para as próximas buscas serem mais rápidas. O SearchPDF não envia seus documentos a ninguém.",
    depois: "Dá para mudar depois nas Preferências.",
    guardar: "Guardar",
    naoGuardar: "Não guardar",
    fechar: "Fechar sem escolher",
    preparoTitulo: "O texto lido não está sendo guardado",
    preparoCorpo: "Preparar uma pasta serve para guardar o texto lido, e você escolheu não guardar.",
    passarAGuardar: "Passar a guardar",
    cancelar: "Cancelar",
  };

  /* Palavras com singular e plural: [um, vários]. */
  const palavras = {
    pdf: ["PDF", "PDFs"],
    pasta: ["pasta", "pastas"],
    termo: ["termo", "termos"],
    arquivo: ["arquivo", "arquivos"],
    pagina: ["página", "páginas"],
    paginaLida: ["página lida", "páginas lidas"],
    paginaALer: ["página escaneada ainda não lida", "páginas escaneadas ainda não lidas"],
    paginaEscaneada: ["página escaneada", "páginas escaneadas"],
    paginaExtraida: ["página extraída", "páginas extraídas"],
    paginaEncontrada: ["página encontrada", "páginas encontradas"],
    paginaAprox: ["página aproximada", "páginas aproximadas"],
    naoVerificado: ["PDF não verificado", "PDFs não verificados"],
    falhaOcr: ["página com falha no OCR", "páginas com falha no OCR"],
    paginaConfere: ["página confere", "páginas conferem"],
    linhaForaDaLista: ["linha da lista não será extraída", "linhas da lista não serão extraídas"],
    paginaMarcada: ["página marcada", "páginas marcadas"],
    aproximada: ["aproximada", "aproximadas"],
    alterada: ["alterada", "alteradas"],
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
    preparar: ["Procurando os PDFs", "Contando as páginas", "Medindo o tempo", "Lendo as páginas"],
    conferir: ["Lendo a lista", "Conferindo as páginas"],
    gravar: ["Lendo a lista", "Conferindo as páginas marcadas", "Gravando o resultado"],
  };

  /* Caixas que aparecem antes de a janela abrir de verdade, ou ao fechar. */
  const janela = {
    erroTitulo: "Algo deu errado",
    verDetalhes: "Ver detalhes",
    fecharTitulo: "Parar a busca e fechar?",
    fecharCorpo: "O que já terminou fica gravado. Os PDFs que faltam não serão verificados.",
    fecharTituloPreparar: "Parar a preparação e fechar?",
    continuarPreparo: "Continuar a preparação",
    fecharPreparar: "O que já foi lido fica guardado, e dá para continuar depois.",
    fecharNada: "Nada foi extraído ainda. Será preciso procurar de novo.",
    pararEFechar: "Parar e fechar",
    continuar: "Continuar a busca",
    parando: "Parando…",
    parandoCorpo: "Terminando a página em leitura. A janela fecha sozinha em alguns segundos.",
  };

  /* Troca {nome} pelos parâmetros; um parâmetro que falta some sem deixar a chave à vista. */
  function formatar(texto, params) {
    return String(texto).replace(/\{(\w+)\}/g, (_, nome) =>
      params && params[nome] !== undefined && params[nome] !== null ? String(params[nome]) : "");
  }

  /* O texto de um erro da ponte. */
  function erro(e) {
    const codigo = e && e.code;
    const params = Object.assign({}, e && e.params);
    if (params.engine) {
      params.instalar = comoInstalar(params.engine);
      params.engine = motoresCurtos[params.engine] || params.engine;
    }
    ["bytes", "limit_bytes"].forEach((n) => { if (n in params) params[n] = App.tamanho(params[n]); });
    return formatar(erros[codigo] || erros.unexpected, params);
  }

  window.Textos = { erros, titulos, motivos, naoConfere, lista, vista, escaneadas, preferencias, guardar, comoInstalar, procurar, motores, motoresCurtos, rotacoes, soltar, perguntas, resumo, andamento, palavras,
    abas, ajudas, etapas, janela, formatar, erro };
})();
