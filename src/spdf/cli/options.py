"""Options shared by ``spdf extract`` and ``spdf find`` (007 research R7).

Each alias declares an option once: name, short flag and help text. A new common option is
added here and to the parameters of both commands.
"""

from __future__ import annotations

from typing import Annotated

import typer

# -- source ---------------------------------------------------------------------------------
Target = Annotated[
    list[str] | None,
    typer.Option("--target", "-t", help="Texto a procurar (nome, CPF, matrícula...)."),
]
InputDir = Annotated[
    str | None,
    typer.Option("--input", "-i", help="Pasta onde a busca começa. Padrão: pasta atual."),
]
NoRecursive = Annotated[
    bool, typer.Option("--no-recursive", "-n", help="Só a pasta de entrada, sem subpastas.")
]
Include = Annotated[
    list[str] | None,
    typer.Option("--include", help="Só caminhos que casem com o padrão (pode repetir)."),
]
Exclude = Annotated[
    list[str] | None,
    typer.Option("--exclude", help="Ignora caminhos que casem com o padrão (pode repetir)."),
]
SkipCloud = Annotated[
    bool, typer.Option("--skip-cloud", help="Não baixa arquivos que estão só na nuvem do OneDrive.")
]

# -- search ---------------------------------------------------------------------------------
Exact = Annotated[
    bool, typer.Option("--exact", help="Busca literal (maiúsculas, acentos e espaços).")
]
Regex = Annotated[bool, typer.Option("--regex", help="Trata o termo como expressão regular.")]
Fuzzy = Annotated[
    bool,
    typer.Option("--fuzzy", help="Busca aproximada: aceita erros de OCR; os resultados vão "
                                 "para a subpasta aproximados, para revisão."),
]
FuzzyFind = Annotated[
    bool,
    typer.Option("--fuzzy", help="Busca aproximada: aceita erros de OCR; as páginas aparecem "
                                 "como aproximadas, para revisão."),
]
NoFuzzy = Annotated[
    bool,
    typer.Option("--no-fuzzy", help="Desliga a busca aproximada nesta busca, mesmo com "
                                    "fuzzy.enabled na configuração."),
]
FuzzyThreshold = Annotated[
    int | None,
    typer.Option("--fuzzy-threshold", help="Similaridade mínima da busca aproximada, 0 a 100 "
                                           "(padrão 85)."),
]

# -- run ------------------------------------------------------------------------------------
Workers = Annotated[
    int | None, typer.Option("--workers", "-w", help="Quantos PDFs processar em paralelo.")
]
Quiet = Annotated[bool, typer.Option("--quiet", "-q", help="Mostra só o resumo final.")]
Verbose = Annotated[
    bool, typer.Option("--verbose", "-v", help="Mostra uma linha por arquivo processado.")
]
LogFile = Annotated[
    str | None,
    typer.Option("--log", help="Salva o log completo neste arquivo (fora da entrada)."),
]

# -- OCR ------------------------------------------------------------------------------------
Ocr = Annotated[bool, typer.Option("--ocr", help="Lê também páginas escaneadas (OCR).")]
NoOcr = Annotated[
    bool,
    typer.Option("--no-ocr", help="Desliga o OCR nesta busca, mesmo com ocr.enabled na "
                                  "configuração."),
]
OcrEngine = Annotated[
    str | None,
    typer.Option("--ocr-engine", help="Motor de OCR (padrão: windows). Ver: spdf check-ocr."),
]
OcrForce = Annotated[
    bool, typer.Option("--ocr-force", help="OCR também em páginas ≥ 80% imagem, mesmo com texto.")
]
OcrMinChars = Annotated[
    int | None,
    typer.Option("--ocr-min-chars", help="Abaixo desse nº de caracteres, faz OCR (padrão 50)."),
]
OcrDpi = Annotated[
    int | None, typer.Option("--ocr-dpi", help="Resolução para o OCR, 72 a 600 (padrão 300).")
]
NoCache = Annotated[
    bool, typer.Option("--no-cache", help="Refaz o OCR sem reaproveitar o texto guardado.")
]
OcrRotate = Annotated[
    str | None,
    typer.Option(
        "--ocr-rotate",
        help="Orientação do conteúdo na folha: auto (padrão), cw (girado no sentido "
             "horário), ccw, 180 ou none.",
    ),
]
