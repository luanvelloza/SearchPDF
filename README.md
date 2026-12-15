# searchPDF (`spdf`)

**Encontre um nome, CPF ou qualquer texto em milhares de PDFs e receba só as páginas que importam.**

`spdf` é uma ferramenta para Windows, com linha de comando e uma **janela** opcional, o **SearchPDF**, para quem não usa o terminal. Ela varre uma pasta, e todas as subpastas, procurando um termo dentro dos PDFs. Para cada PDF onde o termo aparece, gera um **PDF novo** contendo apenas as páginas encontradas. Os arquivos originais **nunca são alterados**.

![Python](https://img.shields.io/badge/python-3.14%2B-3776AB)
![Plataforma](https://img.shields.io/badge/plataforma-Windows-0078D6)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)
![Versão](https://img.shields.io/badge/vers%C3%A3o-0.11.0-blue)

---

## O problema

Num departamento de RH, os documentos costumam ficar organizados assim:

```
RH\
├── 2025\
│   ├── 03-Marco\
│   │   ├── Folha de Pagamento\   (90+ PDFs, 100+ páginas cada)
│   │   ├── Recibo de Ponto\
│   │   └── Vale Transporte\
│   └── 04-Abril\ ...
└── 2024\ ...
```

Quando chega um processo trabalhista, alguém precisa reunir **todas as páginas de um funcionário**. Sem uma ferramenta, isso significa abrir PDF por PDF, procurar o nome e imprimir ou exportar página por página. São milhares de arquivos e horas de trabalho.

Com o `spdf`, é um comando:

```powershell
spdf extract -t "Maria José da Silva" -i "D:\RH" -o "C:\Processos\Caso-Maria"
```

## O que ele faz

- **Busca recursiva** em todas as subpastas, em qualquer profundidade.
- **Páginas escaneadas também** (`--ocr`, opcional): o OCR roda só nas páginas que precisam, com o OCR do próprio Windows (padrão) ou com o RapidOCR. O texto lido fica guardado, então a próxima busca não refaz o OCR.
- **Busca tolerante**: ignora maiúsculas e minúsculas, acentos, espaços repetidos e quebras de linha, então `"maria jose"` encontra `"MARIA  JOSÉ"` mesmo com o nome quebrado entre duas linhas. Também tem busca literal (`--exact`) e por expressão regular (`--regex`).
- **Um PDF novo por PDF de origem**, só com as páginas encontradas, na ordem original. Ou um PDF por página, com `--per-page`.
- **Uma pasta de resultado simples**, com nomes que se explicam sozinhos.
- **`relatorio.csv`**, que abre direto no Excel e registra a origem de cada página e todo arquivo que não pôde ser verificado.
- **Simulação** com `--dry-run`: mostra onde o termo aparece sem gravar nada.
- **Revisar antes de extrair**: o `spdf find --csv` grava a lista de páginas; depois de apagar no Excel as que não interessam, o `spdf extract --from-csv` extrai só as que ficaram, reconferindo cada uma.
- **Janela** (`spdf gui`): procurar, ver cada página encontrada com o nome destacado, desmarcar as que não interessam e extrair, sem terminal. Mesmas regras e mesmos resultados da linha de comando.
- **Processamento paralelo**, usando todos os núcleos do processador.
- **OneDrive:** arquivos que estão só na nuvem são baixados automaticamente, com aviso de volume. `--skip-cloud` pula esses arquivos.

## Exemplo

```powershell
PS C:\Processos\Caso-Maria> spdf extract -t "maria jose" -i "D:\RH"
☁ 37 PDFs estão só na nuvem do OneDrive e serão baixados (2,3 GB). Use --skip-cloud para pular.
✔ 10.482 PDFs verificados · 1.048.200 páginas
✔ 37 PDFs baixados do OneDrive (2,3 GB)
✔ 23 páginas encontradas em 14 PDFs
⚠ 3.120 páginas sem texto não foram verificadas (PDFs escaneados)
⚠ 2 PDFs não verificados:
    2024\12-Dezembro\Folha\folha_dez.pdf — protegido por senha
    2023\05-Maio\Ponto\ponto_mai.pdf — arquivo corrompido ou inválido
→ Resultado em: C:\Processos\Caso-Maria\spdf_maria-jose_2026-11-25_0930
```

O resultado fica numa pasta só:

```
spdf_maria-jose_2026-11-25_0930\
├── relatorio.csv
├── folha-maria-jose.pdf           ← páginas 47 e 82 de 2025\03-Marco\...\folha.pdf
├── folha-maria-jose (2).pdf       ← página 51 de 2025\04-Abril\...\folha.pdf
├── ponto_marco-maria-jose.pdf
└── vt_nov-maria-jose.pdf
```

Cada arquivo se chama `<nome original>-<termo>.pdf`. Nomes repetidos recebem ` (2)`, ` (3)`, como no Windows, sempre na mesma ordem. O `relatorio.csv` diz de onde veio cada um:

| arquivo_origem | pagina | trecho_encontrado | arquivo_gerado | situacao |
|---|---|---|---|---|
| `D:\RH\2025\03-Marco\Folha de Pagamento\folha.pdf` | 47 | MARIA JOSÉ DA SILVA | `folha-maria-jose.pdf` | ok |
| `D:\RH\2025\04-Abril\Folha de Pagamento\folha.pdf` | 51 | MARIA JOSÉ DA SILVA | `folha-maria-jose (2).pdf` | ok |
| `D:\RH\2024\12-Dezembro\Folha\folha_dez.pdf` | | | | não verificado: protegido por senha |

## Garantias

O `spdf` foi feito para lidar com documentos que podem virar prova num processo. Por isso, três regras são inegociáveis. Todas estão na [constituição do projeto](.specify/memory/constitution.md) e são verificadas por testes automatizados:

1. **A pasta de entrada é somente leitura.** Nenhum PDF é alterado e nada é criado dentro dela. Se a pasta de saída estiver dentro da entrada, o programa recusa antes de começar. Toda gravação é verificada antes de acontecer e nada é sobrescrito. Os testes comparam o hash de cada arquivo da entrada antes e depois de cada execução.
2. **Tudo é processado localmente.** Nenhum conteúdo sai da sua máquina, o que é importante para a LGPD.
3. **Nada se perde em silêncio.** Um PDF corrompido ou com senha não interrompe o lote: ele é pulado, listado no resumo e no relatório, e o código de saída sinaliza que nem tudo foi verificado. Assim, "não encontrei" nunca se confunde com "não consegui olhar tudo".

## Instalação

Duas formas, no Windows 10 ou 11:

| Forma | Requisitos | Motores de OCR |
|---|---|---|
| **Executável** (com a janela) | Nenhum: não precisa de Python | O do Windows |
| **Pelo Python** | O [uv](https://docs.astral.sh/uv/), que instala o Python 3.14 se faltar | Os que você escolher |

Pelo Python, com a janela e o motor de OCR do Windows:

```powershell
uv tool install --python 3.14 "spdf[windows-ocr,gui] @ git+https://github.com/luanvelloza/SearchPDF.git@v0.11.0"
spdf --version
spdf gui          # abre a janela
```

O passo a passo das duas formas, os motores de OCR, como atualizar e remover estão no
[guia de instalação](docs/INSTALACAO.md). Para desenvolver o `spdf`, veja
[Desenvolvimento](#desenvolvimento).

## Uso

Pela janela: `spdf gui`, ou a tecla Windows + R e `spdf-gui`. Pela linha de comando:

```
spdf extract -t TERMO [-i ENTRADA] [-o SAÍDA] [opções]
spdf e       -t TERMO [-i ENTRADA] [-o SAÍDA] [opções]     # atalho, idêntico
```

Sem `-i` e `-o`, o `spdf` usa a pasta atual do terminal. Como a saída nunca pode ficar dentro da entrada, o uso típico é abrir o terminal na pasta onde você quer o resultado e apontar `-i` para o arquivo do RH.

| Opção | O que faz |
|---|---|
| `-t, --target TEXTO` | O termo a procurar (obrigatório) |
| `-i, --input PASTA` | Onde procurar (padrão: pasta atual) |
| `-o, --output PASTA` | Onde salvar o resultado (padrão: pasta atual) |
| `-n, --no-recursive` | Só a pasta indicada, sem subpastas |
| `--include` / `--exclude PADRÃO` | Filtra pelo caminho, ex.: `--include "*2025*" --exclude "*backup*"` (pode repetir) |
| `--exact` | Busca literal (respeita maiúsculas, acentos e espaços) |
| `--regex` | Termo como expressão regular, ex.: `-t "\d{3}\.\d{3}\.\d{3}-\d{2}" --regex` |
| `--fuzzy` | Busca aproximada: aceita erros de OCR (`MARlA`, `Mraia`, `Ma ria`); os resultados vão para a subpasta `aproximados\`, para revisão. Números sempre exatos |
| `--no-fuzzy` / `--fuzzy-threshold N` | Desliga a busca aproximada nesta busca / similaridade mínima (padrão 85) |
| `--per-page` | Um PDF por página encontrada |
| `--dry-run` | Só mostra onde encontrou; não grava nada |
| `--no-report` | Não gera o `relatorio.csv` |
| `--skip-cloud` | Não baixa arquivos que estão só na nuvem do OneDrive |
| `-w, --workers N` | PDFs processados em paralelo (padrão: nº de núcleos, ou o da preferência `run.workers`) |
| `-q, --quiet` / `-v, --verbose` | Menos ou mais detalhes no console |
| `--log ARQUIVO` | Log completo num arquivo |
| `--ocr` | Lê também páginas escaneadas (OCR só onde precisa) |
| `--no-ocr` | Desliga o OCR nesta busca, mesmo se a configuração o deixa sempre ligado |
| `--ocr-engine NOME` | `windows` (padrão) ou `rapidocr` |
| `--ocr-force` | OCR também em páginas ≥ 80% imagem com texto ruim do scanner |
| `--ocr-rotate MODO` | Orientação do conteúdo: `auto` (padrão, detecta sozinho), `cw`, `ccw`, `180` ou `none` |
| `--no-cache` | Refaz o OCR sem reaproveitar o texto guardado |

**Só pesquisar, sem gerar PDFs** (como a pesquisa avançada do Acrobat):

```powershell
spdf find -t "maria jose" -i D:\RH                               # tabela: arquivo e página
spdf find -t "maria jose" -i D:\RH --csv C:\Processos\lista.csv  # + lista em CSV
spdf f -t "maria jose" -i D:\RH --files-only                     # só os PDFs, mais rápido
```

**Revisar a lista e extrair só o que ficou** (desde 0.7.0): apague no Excel as linhas que não são da pessoa, salve e rode:

```powershell
spdf extract --from-csv C:\Processos\lista.csv -o C:\Processos\Caso123
```

O termo, os PDFs e o modo da busca vêm da lista. Cada página é reconferida antes de extrair; as que não conferem mais (PDF alterado depois do `find`) e as linhas inválidas são puladas e aparecem no resumo, com o número da linha.

Utilitários do OCR: `spdf ocr` (motores e uso do texto guardado, por motor), `spdf ocr clear` (apaga o texto guardado, que contém dados pessoais; com `--ocr-engine`, só o de um motor) e `spdf ocr fill -i PASTA` (passa o OCR antes, com estimativa de volume e de tempo, para as buscas com `--ocr` ficarem rápidas).

**Preferências guardadas.** Para não repetir as mesmas opções em toda busca, grave-as uma vez:

```powershell
spdf config set ocr.enabled sim     # OCR sempre ligado (numa busca: --no-ocr desliga)
spdf config set ocr.rotate cw       # folhas em pé com o formulário deitado
spdf config set ocr.engine rapidocr # outro motor como padrão
spdf config                         # mostra tudo, com o que é padrão e o que foi alterado
spdf config reset --all             # volta tudo ao padrão
```

A opção digitada na busca sempre vence o que está gravado. As preferências ficam em `%APPDATA%\spdf\config.toml`, sem dados pessoais.

A referência completa, com todas as regras e exemplos, está em [docs/CLI.md](docs/CLI.md).

### Códigos de saída

| Código | Significado |
|---|---|
| `0` | Encontrou, e todos os arquivos foram verificados |
| `1` | Não encontrou nada, e todos os arquivos foram verificados |
| `2` | Erro de uso (opção inválida, pasta inexistente, saída dentro da entrada, lista ilegível ou com mais de um termo) |
| `3` | Algum arquivo não pôde ser verificado (corrompido, com senha, falha no download, interrupção) ou, com `--from-csv`, alguma página ou linha da lista foi pulada. Confira o resumo |

## Desempenho

Medido numa máquina de escritório com 14 núcleos (`pytest -m benchmark -s`):

| | Páginas por segundo |
|---|---|
| 1 processo | ~850 |
| 14 processos | ~5.600 |

Isso dá **cerca de 3 minutos para 1 milhão de páginas** em disco local. Na primeira execução sobre uma pasta do OneDrive, o tempo de download pode dominar.

## Limitações atuais

- **OCR depende da qualidade do escaneamento.** Erros de leitura (como `Luis` em vez de `Luiz`) só são encontrados com `--fuzzy`, e vão para `aproximados\` para revisão. Nomes parecidos de pessoas diferentes (`Mario` / `Maria`) também podem aparecer lá.
- **Texto guardado pelo OCR** fica sem cifragem no perfil local do usuário. Apague com `spdf ocr clear` quando quiser. O histórico da janela também fica lá, e é apagado nas Preferências dela.
- **Um termo por execução.**
- **Feito e testado para Windows.**

## Como funciona

O `spdf` segue o estilo arquitetural **pipeline (pipes and filters)**. Cada etapa é um módulo independente, e os módulos só conversam por contratos de dados imutáveis:

```
discovery ──► extraction ──► matching ──► export + report
(acha os PDFs) (texto das     (compara    (grava os PDFs novos,
               páginas)        o termo)    resumo e relatorio.csv)
```

- A extração e a comparação rodam em **processos paralelos**, um PDF por tarefa.
- A gravação acontece no processo principal, num único ponto protegido pela trava da entrada.
- As regras de dependência entre os módulos são verificadas automaticamente com o [import-linter](https://github.com/seddonym/import-linter).

Detalhes em [docs/ARQUITETURA.md](docs/ARQUITETURA.md), e as decisões e seus porquês em [docs/adr/](docs/adr/README.md).

**Stack:** [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) (PDFium, o motor de PDF do Chrome), [Typer](https://typer.tiangolo.com/) e [Rich](https://github.com/Textualize/rich). Todas as dependências têm licença compatível com MIT.

## Roadmap

| Etapa | Estado |
|---|---|
| 001: Extrair páginas por termo | ✅ v0.1.0 |
| 008: Atalho `spdf e` (e letras reservadas para os próximos comandos) | ✅ v0.2.0 |
| 002: OCR opcional para páginas escaneadas (plugins, cache de 1 GB) | ✅ v0.3.0 |
| 009: Preferências guardadas (`spdf config`), inclusive OCR sempre ligado | ✅ v0.4.0 |
| 003: Busca aproximada (`--fuzzy`), separada dos resultados exatos | ✅ v0.5.0 |
| 007: Modo só pesquisa (`spdf find`), lista sem gerar PDFs | ✅ v0.6.0 |
| 010: Extrair a partir da lista do `find` (`spdf extract --from-csv`) | ✅ v0.7.0 |
| 011: Comando `spdf ocr` (motores, texto guardado, preencher antes) | ✅ v0.8.0 |
| 005: Instalação e empacotamento (executável, instalação pelo Python) | ✅ v0.9.0 |
| 012: Eventos e cancelamento nos pipelines | ✅ v0.10.0 |
| 013: Janela SearchPDF (`spdf gui`) | ✅ v0.11.0 |
| 014: Publicação na Microsoft Store | ⏳ Planejada |

Detalhes e próximas melhorias em [docs/ROADMAP.md](docs/ROADMAP.md).

## Desenvolvimento

O projeto é desenvolvido com **desenvolvimento guiado por especificação**, usando o [Spec Kit](https://github.com/github/spec-kit). Cada funcionalidade tem spec, plano, pesquisa, contratos e tarefas em [`specs/`](specs/) antes de qualquer código.

```powershell
git clone https://github.com/luanvelloza/SearchPDF.git
cd SearchPDF
uv sync --locked --all-extras                # o .venv a partir do uv.lock (instala o Python 3.14 se faltar)

uv run pytest                                # unidade, integração e arquitetura
uv run lint-imports                          # regras de dependência entre os módulos
uv run pytest -m ui                          # a tela da janela, no Edge instalado
uv run pytest -m packaging                   # gera o executável e confere
uv run pytest -m benchmark -s
uv run python scripts\make_sample.py C:\spdf-teste\RH   # massa de teste manual
```

| Documento | Conteúdo |
|---|---|
| [Constituição](.specify/memory/constitution.md) | Princípios inegociáveis do projeto |
| [docs/CLI.md](docs/CLI.md) | Referência completa da linha de comando |
| [docs/ARQUITETURA.md](docs/ARQUITETURA.md) | Estilo, módulos, contratos e fitness functions |
| [docs/adr/](docs/adr/README.md) | Registro das decisões de arquitetura |
| [specs/001-extract-pages/](specs/001-extract-pages/spec.md) | Spec, plano, pesquisa e validação da v0.1.0 |
| [CHANGELOG.md](CHANGELOG.md) | Histórico de versões |

## Contribuindo

Contribuições são bem-vindas. Antes de começar, leia o [CONTRIBUTING.md](CONTRIBUTING.md). Os commits seguem o Conventional Commits (em inglês), as versões seguem SemVer, e nenhuma mudança pode quebrar a regra número um: **a pasta de entrada é somente leitura**.

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](LICENSE).
