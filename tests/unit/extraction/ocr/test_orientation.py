"""Content orientation (FR-002b, FR-002c, SC-009; research R15)."""

from pathlib import Path, PurePath

import pytest

from spdf.extraction import iter_page_texts
from spdf.extraction.ocr.context import OcrContext, OcrSettings
from spdf.extraction.ocr.orientation import MODES, OrientationChooser, score_text
from spdf.shared import PdfFile, TextSource
from tests.pdf_factory import make_blank_pdf

GOOD = "RECIBO DE PAGAMENTO Colaborador MARIA JOSÉ Condomínio Edifício Período Salário base"
UPSIDE_DOWN = "ccg zzrv OOVL leuop aseq opqes leuop aseq opqes leuop eseq opqes"


def test_score_separates_real_text_from_upside_down_garbage():
    assert score_text(GOOD) >= 5
    assert score_text(UPSIDE_DOWN) == 0
    assert score_text("") == 0


def test_mode_mapping_describes_how_the_content_is_rotated():
    assert MODES == {"auto": None, "cw": 270, "ccw": 90, "180": 180, "none": 0}


def test_auto_starts_with_cw_and_learns():
    chooser = OrientationChooser("auto")
    assert chooser.candidates()[0] == 270
    for _ in range(3):
        chooser.accept(0)
    assert chooser.candidates()[0] == 0
    assert sorted(chooser.candidates()) == [0, 90, 180, 270]


def test_fixed_mode_has_a_single_candidate():
    assert OrientationChooser("cw").candidates() == [270]
    assert OrientationChooser("none").candidates() == [0]
    with pytest.raises(ValueError):
        OrientationChooser("xyz")


class RotationAwareEngine:
    """Reads good text only when the image comes in the expected rotation."""

    name = "fake"
    api_version = 1
    max_dimension = None
    max_workers = None

    def __init__(self, good_width_gt_height: bool) -> None:
        self.good_landscape = good_width_gt_height
        self.calls = 0

    def check(self):
        return True, ""

    def recognize(self, image):
        self.calls += 1
        landscape = image.width > image.height
        return GOOD if landscape == self.good_landscape else UPSIDE_DOWN


def _run(tmp_path: Path, engine, mode="auto", pages=10, chooser=None):
    path = make_blank_pdf(tmp_path / "b.pdf", pages)  # portrait pages, no text layer
    pdf = PdfFile(path, PurePath("b.pdf"), path.stat().st_size)
    ctx = OcrContext(pdf, engine, OcrSettings(engine_name="fake", rotate=mode), chooser=chooser)
    texts = list(iter_page_texts(pdf, ocr=ctx))
    return ctx, [t for t in texts if t.source is TextSource.OCR]


def test_homogeneous_rotated_batch_needs_about_one_ocr_per_page(tmp_path: Path):
    engine = RotationAwareEngine(good_width_gt_height=True)  # needs a 90/270 render
    ctx, ocr_texts = _run(tmp_path, engine)
    assert all(t.text == GOOD for t in ocr_texts) and len(ocr_texts) == 10
    assert engine.calls <= 12                                   # SC-009


def test_learning_moves_the_winning_orientation_first(tmp_path: Path):
    engine = RotationAwareEngine(good_width_gt_height=False)    # portrait is right: rotation 0
    chooser = OrientationChooser("auto")
    _run(tmp_path, engine, chooser=chooser)
    assert chooser.candidates()[0] == 0
    assert engine.calls <= 10 + 2                               # learns after the first pages


def test_no_good_orientation_keeps_the_best_and_tries_all(tmp_path: Path):
    class Garbage(RotationAwareEngine):
        def recognize(self, image):
            self.calls += 1
            return UPSIDE_DOWN
    engine = Garbage(True)
    ctx, ocr_texts = _run(tmp_path, engine, pages=1)
    assert engine.calls == 4 and len(ocr_texts) == 1


def test_fixed_mode_single_attempt(tmp_path: Path):
    engine = RotationAwareEngine(good_width_gt_height=False)
    _run(tmp_path, engine, mode="cw", pages=3)
    assert engine.calls == 3
