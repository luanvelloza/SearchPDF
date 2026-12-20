# ADR 0020 — Pacote MSIX e pasta própria dos dados na Microsoft Store

- **Status:** Aceito
- **Data:** 2026-12-20
- **Substitui parcialmente:** [ADR 0016](0016-lugar-dos-dados-e-msix.md), na parte da Store

## Contexto

A etapa 014 publica o SearchPDF na Microsoft Store. A ADR 0016 previa que o app da Store usasse as
mesmas pastas das outras formas, com a capacidade restrita `unvirtualizedResources`. Duas coisas
mudaram a decisão:

- a documentação da Microsoft diz que essa capacidade é para certos jogos e não serve a outros
  cenários; uma recusa reprova o envio;
- um pacote de teste (2026-12-18, Windows 11) mostrou que o comportamento padrão do MSIX depende do
  passado do computador: se `%LOCALAPPDATA%\spdf` já existe, o app grava na pasta real, que sobrevive
  à desinstalação; se não existe, grava numa pasta privada.

## Decisão

- **Pacote:** um MSIX com um aplicativo (`spdf-gui.exe`, no menu Iniciar) e o `spdf.exe` como alias de
  execução de console. A única capacidade é `runFullTrust`. Ele sai da mesma pasta do executável; só o
  `edition.json` muda.
- **Dados:** o app da Store guarda tudo em `%LOCALAPPDATA%\Packages\<família>\LocalState\spdf\`:
  configuração, texto do OCR e dados da janela. O Windows apaga essa pasta ao desinstalar.
- **As outras formas** (executável, uv, desenvolvimento) continuam com as pastas da ADR 0016.
- **Reconhecer o app da Store:** o `edition.json` diz "Microsoft Store" **e** o Windows informa a
  família do pacote. Só a identidade não basta: um `spdf` rodando com o Python da Store teria a
  identidade do Python.
- **Um lugar só no código:** `spdf.shared.places` decide as três pastas. As variáveis dos testes
  (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`, `SPDF_GUI_DIR`) valem acima de tudo.
- **Ferramentas:** `makeappx` e `makepri` do pacote NuGet `Microsoft.Windows.SDK.BuildTools`, com
  versão e SHA-256 fixos. Não vão no pacote.
- **Windows mínimo:** Windows 10 2004, se o pacote passar no teste nele; senão, Windows 11.

## Alternativas consideradas

| Opção | Por que não |
|---|---|
| Mesmas pastas, com `unvirtualizedResources` | Capacidade destinada a outros usos; risco de recusa |
| Comportamento padrão do MSIX | O lugar dos dados dependeria do que já existia no computador, e eles poderiam sobrar depois de desinstalar |
| Instalador EXE ou MSI na Store | Exige certificado pago, e hospedagem e atualização próprias |
| Levar os dados do executável para o app da Store | Copiaria dados pessoais sem a pessoa pedir; fora da 014 |

## Consequências

**Positivas:**
- Desinstalar o app da Store não deixa nada para trás.
- O app da Store não lê nem altera os dados das outras formas.
- A Store assina e atualiza o programa.

**Negativas / riscos:**
- Quem troca o executável pela Store recomeça as preferências e o texto guardado.
- Duas formas instaladas têm dois conjuntos de dados; o guia recomenda manter uma só.
