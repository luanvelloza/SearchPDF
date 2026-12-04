"""US2 acceptance scenarios (spec.md, User Story 2)."""

import csv
from pathlib import Path

from tests.conftest import run_dirs

W = ("-w", "2")


def _extract(run_spdf, tree, out: Path, *extra: str):
    return run_spdf("extract", "-t", "maria jose", "-i", str(tree.root), "-o", str(out), *W, *extra)


def test_dry_run_creates_nothing_and_returns_same_code(sample_tree, run_spdf, tmp_path):
    out = tmp_path / "saida"
    dry = _extract(run_spdf, sample_tree, out, "--dry-run")
    assert not out.exists()
    assert "2025\\03-Marco\\Folha de Pagamento\\folha.pdf" in dry.stdout
    assert "páginas 1, 4" in dry.stdout
    assert "Resultado em" not in dry.stdout
    real = _extract(run_spdf, sample_tree, out)
    assert dry.code == real.code == 3


def test_report_has_one_row_per_page_and_failures(sample_tree, run_spdf, tmp_path):
    out = tmp_path / "saida"
    _extract(run_spdf, sample_tree, out)
    [run] = run_dirs(out)
    with open(run / "relatorio.csv", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    ok = [r for r in rows if r["situacao"] == "ok"]
    assert len(ok) == sum(len(p) for p in sample_tree.expected.values())
    abril = [r for r in ok if "04-Abril" in r["arquivo_origem"]]
    assert abril == [{
        "arquivo_origem": str(sample_tree.root / "2025/04-Abril/Folha de Pagamento/folha.pdf"),
        "pagina": "3",
        "trecho_encontrado": "MARIA JOSÉ",
        "arquivo_gerado": "folha-maria-jose (2).pdf",
        "situacao": "ok",
        "via_ocr": "não",
        "tipo": "exato",          # 003: columns appended at the end
        "similaridade": "100%",
    }]
    failed = {Path(r["arquivo_origem"]).name: r["situacao"] for r in rows if r["situacao"] != "ok"}
    assert failed == {
        "senha.pdf": "não verificado: protegido por senha",
        "corrompido.pdf": "não verificado: arquivo corrompido ou inválido",
    }


def test_no_report(clean_tree, run_spdf, tmp_path):
    out = tmp_path / "saida"
    r = _extract(run_spdf, clean_tree, out, "--no-report")
    assert r.code == 0
    [run] = run_dirs(out)
    assert not (run / "relatorio.csv").exists()
    assert "PDFs verificados" in r.stdout


def test_quiet_and_verbose(clean_tree, run_spdf, tmp_path):
    quiet = _extract(run_spdf, clean_tree, tmp_path / "q", "--quiet")
    assert quiet.code == 0 and "PDFs verificados" in quiet.stdout
    assert "páginas," not in quiet.stdout
    verbose = _extract(run_spdf, clean_tree, tmp_path / "v", "--verbose")
    assert verbose.code == 0
    assert "2025\\04-Abril\\ponto.pdf (1 páginas, 0 encontradas)" in verbose.stdout
    both = _extract(run_spdf, clean_tree, tmp_path / "x", "-q", "-v")
    assert both.code == 2 and "não podem ser usados juntos" in both.stderr


def test_log_file(clean_tree, run_spdf, tmp_path):
    log = tmp_path / "logs" / "spdf.log"
    r = _extract(run_spdf, clean_tree, tmp_path / "saida", "--log", str(log))
    assert r.code == 0
    text = log.read_text(encoding="utf-8")
    assert "2025\\03-Marco\\folha.pdf" in text and "matches=2" in text
    inside = _extract(run_spdf, clean_tree, tmp_path / "saida2", "--log", str(clean_tree.root / "x.log"))
    assert inside.code == 2 and "log" in inside.stderr
    assert not (clean_tree.root / "x.log").exists()
