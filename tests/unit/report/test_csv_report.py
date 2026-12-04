"""Contract: contracts/relatorio-csv.md."""

from pathlib import Path, PurePath

from spdf.report import write_csv
from spdf.shared import ExportResult, FailureReason, FileFailure, Match, PdfFile, RunReport


def _pdf(root: Path, rel: str) -> PdfFile:
    return PdfFile(path=root / rel, relative_path=PurePath(rel), size=1)


def _report(root: Path, run: Path) -> RunReport:
    marco, abril = _pdf(root, "2025/03/folha.pdf"), _pdf(root, "2025/04/folha.pdf")
    return RunReport(
        matches=(
            (marco, Match(1, "MARIA JOSÉ")),
            (marco, Match(4, 'MARIA; "JOSÉ"')),
            (abril, Match(2, "Maria José")),
        ),
        failures=(
            FileFailure(PurePath("2023/senha.pdf"), FailureReason.PASSWORD),
            FileFailure(PurePath("2023/z.pdf"), FailureReason.INTERRUPTED),
        ),
        exports=(
            ExportResult(marco.relative_path, (1, 4), run / "folha-maria-jose.pdf"),
            ExportResult(abril.relative_path, (2,), run / "folha-maria-jose (2).pdf"),
        ),
        output_run_dir=run,
    )


def test_format_and_rows(tmp_path: Path):
    root, run = tmp_path / "RH", tmp_path / "run"
    run.mkdir()
    path = write_csv(_report(root, run), run, root)
    assert path == run / "relatorio.csv"
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")          # UTF-8 BOM
    assert b"\r\n" in raw and b"\n\n" not in raw
    lines = raw.decode("utf-8-sig").split("\r\n")
    # 002 appended the via_ocr column at the end; the first 5 columns are unchanged.
    assert lines[0] == ("arquivo_origem;pagina;trecho_encontrado;arquivo_gerado;situacao;via_ocr;"
                        "tipo;similaridade")
    assert lines[1] == f"{root / '2025/03/folha.pdf'};1;MARIA JOSÉ;folha-maria-jose.pdf;ok;não;exato;100%"
    assert lines[2] == f'{root / "2025/03/folha.pdf"};4;"MARIA; ""JOSÉ""";folha-maria-jose.pdf;ok;não;exato;100%'
    assert lines[3] == f"{root / '2025/04/folha.pdf'};2;Maria José;folha-maria-jose (2).pdf;ok;não;exato;100%"
    assert lines[4] == f"{root / '2023/senha.pdf'};;;;não verificado: protegido por senha;;;"
    assert lines[5] == f"{root / '2023/z.pdf'};;;;não verificado: execução interrompida;;;"
    assert lines[6] == ""


def test_never_overwrites(tmp_path: Path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "relatorio.csv").write_text("x")
    try:
        write_csv(_report(tmp_path, run), run, tmp_path)
    except FileExistsError:
        pass
    assert (run / "relatorio.csv").read_text() == "x"
