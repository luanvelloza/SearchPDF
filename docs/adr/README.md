# Architecture Decision Records (ADRs)

Cada arquivo registra **uma** decisão: o contexto, o que foi decidido, as consequências e as alternativas descartadas. Um ADR aceito não é editado. Se a decisão mudar, um novo ADR o substitui e o antigo passa a "Substituído por NNNN".

| ADR | Decisão | Status |
|---|---|---|
| [0001](0001-estilo-pipeline.md) | Estilo pipeline (pipes and filters) em um único programa | Aceito |
| [0002](0002-entrada-somente-leitura.md) | Pasta de entrada somente leitura; saída nunca dentro da entrada | Aceito |
| [0003](0003-ocr-opcional-por-pagina.md) | OCR desligado por padrão, por página, com motor plugável | Aceito (motor: ver 0011) |
| [0004](0004-pymupdf.md) | PyMuPDF para ler texto e montar os PDFs | Substituído por 0009 |
| [0005](0005-sem-indice-no-mvp.md) | Sem índice no MVP; cache de OCR preparado para evoluir | Aceito |
| [0006](0006-cli-subcomandos-em-ingles.md) | CLI com subcomandos e opções nomeadas em inglês | Aceito (utilitários do OCR: ver 0014) |
| [0007](0007-busca-aproximada-separada.md) | Busca aproximada separada dos exatos; números sempre exatos | Aceito (algoritmo: ver 0013) |
| [0008](0008-onedrive-baixar-por-padrao.md) | Arquivos só na nuvem do OneDrive são baixados por padrão | Aceito |
| [0009](0009-licenca-mit-e-pypdfium2.md) | Licença MIT; pypdfium2 no lugar do PyMuPDF | Aceito |
| [0010](0010-apelidos-de-subcomandos.md) | Apelidos explícitos de uma letra para subcomandos | Aceito |
| [0011](0011-ocr-plugins-windows-padrao.md) | OCR por plugins (microkernel na extração); OCR do Windows padrão | Aceito (cache sem cifragem: ver 0021) |
| [0012](0012-configuracao-permanente.md) | Configuração permanente em TOML (`%APPDATA%`), com as regras no `search` | Aceito |
| [0013](0013-algoritmo-da-busca-aproximada.md) | Algoritmo da busca aproximada (validação por palavra, conectivos, iscas); RapidFuzz | Aceito |
| [0014](0014-comando-ocr.md) | Comando `spdf ocr` agrupa os utilitários do OCR (situação, `clear` por motor, `fill`) | Aceito |
| [0015](0015-empacotamento-e-distribuicao.md) | Empacotamento e distribuição: uv a partir de tags; executável cx_Freeze em pasta, `.zip` com scripts, só o motor do Windows | Aceito |
| [0016](0016-lugar-dos-dados-e-msix.md) | Lugar dos dados: as mesmas pastas em todas as formas de instalação; exclusão da virtualização no MSIX (014) | Aceito (Store: ver 0020) |
| [0017](0017-dependencias-travadas.md) | Dependências travadas: `uv.lock` com hashes, faixas testadas, quarentena de 7 dias, pip-audit e lista de licenças | Aceito |
| [0018](0018-eventos-e-cancelamento.md) | Eventos, cancelamento e confirmação nos pipelines: ouvinte no `shared`, terminal como adaptador, parada por página | Aceito |
| [0019](0019-janela-pywebview.md) | Janela com pywebview e WebView2: tela do protótipo sem build, `file://` sem porta, ponte com espera longa, processo de prévia | Aceito |
| [0020](0020-pacote-e-dados-na-store.md) | Pacote MSIX da Microsoft Store; dados em pasta própria, apagada ao desinstalar | Aceito |
| [0021](0021-protecao-dos-dados-guardados.md) | Dados pessoais guardados com a criptografia do Windows (DPAPI), por escolha da pessoa | Aceito |

Modelo para novos ADRs: copie qualquer um deles e mantenha as seções.
