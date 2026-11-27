"""Content orientation for OCR (FR-002b, FR-002c; research R15).

Real archives scan landscape forms on portrait sheets, so the content is rotated 90° and
engines like the Windows OCR read nothing. The core renders the page in candidate rotations
and keeps the first one whose text has enough real Portuguese words. Counting words alone
is not enough: upside-down text reads as plausible junk ("leuop aseq opqes").
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

# --ocr-rotate describes how the CONTENT appears rotated on the sheet; values are the
# clockwise rotation applied to the rendered image to undo it (PDFium convention).
MODES: dict[str, int | None] = {"auto": None, "cw": 270, "ccw": 90, "180": 180, "none": 0}
AUTO_ORDER = (270, 0, 90, 180)  # the archive's common case (content rotated clockwise) first
GOOD_SCORE = 3

# Common Portuguese words and HR/payroll terms, accent-free and lowercase (>= 3 letters).
_LEXICON = frozenset("""
que com para por uma uns umas dos das nos nas pelo pela pelos pelas sem sob sobre entre
nao sim mais menos como quando onde qual quais seu sua seus suas este esta esse essa isso
ano anos mes meses dia dias hora horas data total valor valores numero nome codigo
recibo pagamento pagamentos salario salarios base adicional adicionais noturno hora extra extras
desconto descontos liquido bruto vencimentos proventos inss fgts irrf imposto renda
ferias decimo terceiro vale transporte alimentacao refeicao beneficio beneficios
funcionario funcionarios empregado empregador empresa colaborador colaboradora
cargo funcao setor departamento admissao demissao periodo referencia competencia
condominio edificio residencial bloco apartamento rua avenida bairro cidade estado
cpf rg pis ctps matricula registro assinatura declaro recebi importancia quantia
folha ponto entrada saida jornada trabalho trabalhado trabalhados falta faltas atraso
porteiro zelador faxineiro sindico administradora servicos limpeza manutencao seguranca
janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro
segunda terca quarta quinta sexta sabado domingo observacao observacoes reais
""".split())

_WORD = re.compile(r"[^\W\d_]{3,}")


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def score_text(text: str) -> int:
    """How many known Portuguese words the text contains (0 for junk or empty text)."""
    return sum(1 for word in _WORD.findall(_fold(text)) if word in _LEXICON)


def letters(text: str) -> int:
    return sum(ch.isalpha() for ch in text)


class OrientationChooser:
    """Rotation candidates for a page; in auto mode, learns which rotation keeps winning.

    One chooser lives per worker process, so learning spans the files of a run.
    """

    def __init__(self, mode: str = "auto") -> None:
        if mode not in MODES:
            raise ValueError(f"--ocr-rotate aceita: {', '.join(MODES)}.")
        self.mode = mode
        self._wins: Counter[int] = Counter()

    def candidates(self) -> list[int]:
        fixed = MODES[self.mode]
        if fixed is not None:
            return [fixed]
        position = {rotation: i for i, rotation in enumerate(AUTO_ORDER)}
        return sorted(AUTO_ORDER, key=lambda r: (-self._wins[r], position[r]))

    def accept(self, rotation: int) -> None:
        self._wins[rotation] += 1
