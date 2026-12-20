# ADR 0011 — OCR por plugins (microkernel na extração), OCR do Windows como padrão

- **Status:** Aceito
- **Data:** 2026-11-25
- **Substitui parcialmente:** [ADR 0003](0003-ocr-opcional-por-pagina.md), na parte da escolha do motor

> **Atualização (0.8.0):** `check-ocr` e `clear-cache` viraram `spdf ocr` e `spdf ocr clear`, sem apelidos. Ver [ADR 0014](0014-comando-ocr.md).
>
> **Atualização (014):** o texto guardado passou a ser criptografado e opcional. Ver [ADR 0021](0021-protecao-dos-dados-guardados.md).

## Contexto

A etapa 002 traz OCR para páginas escaneadas. O ADR 0003 previa três motores candidatos e a escolha do padrão por teste. O usuário pediu motores **instaláveis à parte**, como plugins, e o núcleo não deveria carregar centenas de MB para quem não usa OCR. A pesquisa (`specs/002-ocr-cache/research.md`) mediu em páginas sintéticas:

| Motor | Acerto | Tempo/página | Instalação |
|---|---|---|---|
| OCR do Windows | 5/5 (acentos exatos) | ~0,2 s | ~2 MB |
| RapidOCR | 5/5 (acentos exatos) | ~1,5–2,6 s | ~287 MB |
| Tesseract | — | — | instalador externo |

## Decisão

- **Estilo:** o pipeline ganha um **microkernel dentro do filtro de extração**, uma arquitetura híbrida. Os motores são plugins descobertos por *entry points* (`spdf.ocr_engines`) e implementam uma API pública versionada (`spdf/shared/ocr.py`, `OCR_API_VERSION = 1`).
- **Motores embutidos**, como extras opcionais:
  - `windows` (**padrão**): `pip install spdf[windows-ocr]`;
  - `rapidocr` (alternativa para escaneados difíceis): `pip install spdf[rapidocr]`.
- **Tesseract descartado**, porque exige um programa externo. Nada impede que um terceiro o ofereça como plugin.
- **Sem troca automática de motor:** se o motor escolhido não estiver pronto, a execução é recusada com instruções.
- **Limite de processos por motor:** cada motor declara `max_workers`. O `rapidocr` usa 4 e o `windows` não tem limite.
- **Orientação é do núcleo, não do motor** (emenda de 2026-11-26): o filtro de extração gira a imagem antes de entregá-la ao motor e escolhe a orientação pelo número de palavras portuguesas reconhecidas (R15). Assim todo motor, inclusive de terceiros, ganha a correção sem mudar a API v1.
- **Cache local** do texto reconhecido: SQLite no perfil, uma entrada por arquivo + página + motor, teto de 1 GiB com descarte dos menos usados e sem cifragem.

## Consequências

**Positivas:**
- Sem extras, o núcleo continua leve, e o comportamento sem `--ocr` é o da 0.2.0.
- Um motor novo é um pacote com um entry point, sem mudança no núcleo.
- O motor padrão é rápido e leve; o cache torna as buscas repetidas quase instantâneas.

**Negativas / riscos:**
- A API de plugins vira um contrato público, e mudanças incompatíveis exigem uma versão nova da API.
- O motor padrão depende do idioma português instalado no Windows.
- O cache guarda dados pessoais em texto puro no perfil do usuário (mitigado por `check-ocr`, que mostra o uso, e por `clear-cache`).
- A qualidade nos documentos reais depende do escaneamento. **Teste de aprovação (2026-11-26):** `windows` 9 de 9 (100%), 0,28 s/página, contra 3 de 9 do `rapidocr`, 2,03 s/página, o que confirma a escolha do padrão.

## Alternativas consideradas

- **Lista fixa de motores no código:** exigiria instalar as dependências de todos os motores e impediria motores de terceiros.
- **Pacotes separados por motor:** mais flexível, mas com mais custo de manutenção e lançamento. A opção atual já aceita plugins externos.
- **RapidOCR como padrão** (decisão inicial): trocado após a pesquisa, por ser ~13× mais lento e ~140× maior, sem ganho de acerto medido.
- **Troca automática de motor:** rejeitada; esconderia qual motor foi usado (Princípio III).
