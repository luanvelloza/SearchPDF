# ADR 0016 — Lugar dos dados: as mesmas pastas em todas as formas de instalação (e na Store)

- **Status:** Aceito, menos a parte da Store, substituída pela [ADR 0020](0020-pacote-e-dados-na-store.md)
- **Data:** 2026-12-08

> **Atualização (014):** o app da Store usa uma pasta própria, apagada ao desinstalar, e não as mesmas pastas com `unvirtualizedResources`. As outras formas continuam como aqui. O texto do OCR passou para `ocr-texto.sqlite3`, criptografado ([ADR 0021](0021-protecao-dos-dados-guardados.md)).

## Contexto

O `spdf` guarda dois arquivos no perfil do usuário:
- **a configuração** (`config.toml`, ADR 0012);
- **o texto guardado do OCR** (`ocr-cache.sqlite3`, etapa 011), que contém texto de documentos
  e, portanto, dados pessoais.

A etapa 005 cria duas formas de instalação além do ambiente de desenvolvimento: pelo Python (uv)
e o executável. A 014 prevê um pacote MSIX na Microsoft Store. Uma pessoa pode trocar de forma,
ou ter duas ao mesmo tempo, e espera encontrar as mesmas preferências e o mesmo cache.

Um app empacotado em MSIX, por padrão, tem o que grava em `AppData` desviado para uma pasta
privada do pacote (virtualização). Sem cuidado, o `spdf` da Store não veria os dados das outras
formas, nem elas os dele.

## Decisão

- **As pastas não mudam** nesta etapa (FR-022), e nenhuma forma de instalação tem pastas
  próprias:

  | Forma de instalação | Configuração | Cache do OCR | Programa |
  |---|---|---|---|
  | Pelo Python (uv) | `%APPDATA%\spdf\config.toml` | `%LOCALAPPDATA%\spdf\ocr-cache.sqlite3` | `%USERPROFILE%\.local\bin\spdf.exe` + ambiente do uv |
  | Executável | as mesmas | as mesmas | `%LOCALAPPDATA%\Programs\spdf\` |
  | Desenvolvimento | as mesmas (testes: `SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`) | as mesmas | `.venv\Scripts\spdf.exe` |
  | Store (014, previsto) | as mesmas, excluídas da virtualização | as mesmas, excluídas da virtualização | pasta do pacote; alias `spdf` |

- **Nada fica na pasta do programa:** ela é trocada inteira a cada atualização e apagada pelo
  `remover.cmd`. Remover o programa não apaga os dados. O guia ensina a apagá-los
  (`spdf ocr clear`, ou as duas pastas).
- **Nenhuma migração:** trocar de forma de instalação mantém os dois arquivos onde estão.
- **Para a 014 (Store):**
  - o pacote MSIX declara `virtualization:ExcludedDirectories` com
    `$(KnownFolder:RoamingAppData)\spdf` e `$(KnownFolder:LocalAppData)\spdf`;
  - declara também a capacidade restrita `unvirtualizedResources`, que a Store aceita com
    justificativa.

  Assim, a janela e a CLI do pacote (alias de execução `spdf`) gravam nas mesmas pastas reais
  das outras formas.
  - **Reserva:** desligar a virtualização de gravação inteira
    (`desktop6:FileSystemWriteVirtualization` = `disabled`), com a mesma capacidade.
  - **Se a Store recusar as duas:** os dados do pacote ficam na pasta privada dele (o padrão do
    MSIX), e o guia avisa que o pacote não enxerga os dados das outras formas.
  - A versão mínima do Windows exigida pela exclusão por pasta é conferida na 014, com um pacote
    de teste.

## Alternativas consideradas

| Opção | Por que não |
|---|---|
| Pastas por forma de instalação | A pessoa perderia as preferências e o cache ao trocar de forma, e teria dois caches com dados pessoais |
| Dados na pasta do programa (modo "portátil") | A pasta é trocada a cada atualização e apagada ao remover; no MSIX, é só leitura |
| Mudar para uma pasta fora de `AppData` (ex.: Documentos) | Exige migração, e o cache tem dados pessoais: não deve ir para uma pasta sincronizada |
| Variável de ambiente para o lugar dos dados | Já existe para os testes (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`), mas não resolve a virtualização do MSIX |

## Consequências

**Positivas:**
- Trocar de forma de instalação, ou ter duas, não perde nada e não duplica o cache.
- O código das pastas não muda (o teste `tests/unit/test_data_locations.py` confere que a edição
  não muda as pastas).
- A 014 não precisa de migração.

**Negativas / riscos:**
- Duas formas instaladas usam o mesmo cache ao mesmo tempo. O cache já aceita vários processos
  (workers), então isso não é um caso novo.
- A capacidade restrita depende de aprovação da Store; a reserva e o plano para recusa ficam
  registrados acima.
