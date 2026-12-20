"""Review, marked pages and saved lists in the window (013 US3, FR-016 to FR-018, SC-003)."""

from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from spdf.extraction.ocr import registry
from spdf.gui.api import GuiApi
from spdf.gui.store import WindowStore
from tests.conftest import FUZZY_TERM
from tests.fake_ocr import FakeEngine, FakeEntryPoint
from tests.integration.gui.test_input_untouched import finish, form
from tests.integration.gui.test_same_as_cli import TREES, _result

# The person chose to keep the text read (014): these tests are about the text kept.
pytestmark = pytest.mark.usefixtures("keeps_text")

cli_app = importlib.import_module("spdf.cli.app")
HEADER = "termo;arquivo;pagina;tipo;similaridade;via_ocr;situacao;modo"


class Boxes:
    """The "Salvar como" and "Abrir" boxes of Windows."""

    def __init__(self) -> None:
        self.answer: str | None = None
        self.asked: list[tuple] = []

    def save_list(self, start, name):
        self.asked.append((start, name))
        return self.answer

    def open_list(self, start):
        self.asked.append((start,))
        return self.answer


@pytest.fixture(autouse=True)
def setup(write_config, monkeypatch):
    write_config("[run]\nworkers = 1\n")
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", FakeEngine)})


@pytest.fixture
def api(tmp_path):
    return GuiApi(WindowStore(tmp_path / "dados-janela"), dialogs=Boxes())


def _run(api, kind: str, payload: dict) -> tuple[int, dict]:
    started = api.start_run(kind, payload)
    assert "run_id" in started, started
    messages = finish(api, started["run_id"])
    assert messages[-1]["kind"] == "done", messages[-1]
    return started["run_id"], messages[-1]


def _cli(*args: str) -> None:
    result = CliRunner().invoke(cli_app.app, list(args))
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        raise result.exception


def _files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


# -- review ----------------------------------------------------------------------------
def test_review_lists_every_page_found_and_writes_nothing(api, fuzzy_tree, tmp_path):
    before = _files(tmp_path)
    _, done = _run(api, "review", {"form": form(fuzzy_tree.root, tmp_path / "saida",
                                                term=FUZZY_TERM, fuzzy=True)})
    rows = done["list_rows"]
    assert done["rule"] == {"term": FUZZY_TERM, "mode": "normalized", "threshold": 85}
    assert done["notice"] == {"invalid": [], "unconfirmed": []}
    assert [r["id"] for r in rows] == list(range(len(rows)))
    assert set(rows[0]) == {"id", "path", "relative_path", "page", "kind", "similarity",
                            "via_ocr", "snippet", "marked"}
    assert all(r["marked"] is True and r["via_ocr"] is None for r in rows)
    first = rows[0]
    assert first["path"] == str(fuzzy_tree.root / first["relative_path"])
    assert (first["page"], first["kind"], first["similarity"]) == (1, "exact", 100)
    assert "MARIA JOSÉ" in first["snippet"]
    approximate = [r for r in rows if r["kind"] == "approximate"]
    assert approximate and min(r["similarity"] for r in approximate) < 100
    assert [f for f in _files(tmp_path) if f not in before
            and not f.startswith("dados-janela/")] == []
    # The destination is remembered as the folder of the PDFs is (FR-025), but not created.
    assert api.bootstrap()["history"]["pastas_destino"] == [
        {"path": str(tmp_path / "saida"), "available": True}]
    assert not (tmp_path / "saida").exists()


@pytest.mark.parametrize("inside", [True, False], ids=["inside the PDFs", "empty"])
def test_review_does_not_remember_a_refused_destination(api, clean_tree, inside):
    destination = clean_tree.root / "saida" if inside else ""
    _run(api, "review", {"form": form(clean_tree.root, destination)})
    history = api.bootstrap()["history"]
    assert history["pastas_destino"] == [] and len(history["pastas_pdf"]) == 1


def test_review_names_the_engine_of_scanned_pages(api, tmp_path):
    root = tmp_path / "RH"
    root.mkdir()
    TREES["ocr"](root)
    _, done = _run(api, "review", {"form": form(root, tmp_path / "saida", ocr=True,
                                                ocr_engine="fake")})
    assert {r["via_ocr"] for r in done["list_rows"]} == {None, "fake"}


# -- marked pages ------------------------------------------------------------------------
CASES = [
    ("sample", "maria jose", {}, {}, []),
    ("fuzzy", FUZZY_TERM, {"fuzzy": True, "fuzzy_threshold": 75}, {}, []),
    ("clean", "MARIA JOSÉ", {"mode": "exact"}, {}, []),
    ("clean", r"(?i)maria\s+jos[eé]", {"mode": "regex"}, {}, []),
    ("ocr", "maria jose", {"ocr": True, "ocr_engine": "fake"}, {}, []),
    ("ocr", "maria jose", {"ocr": True, "ocr_engine": "fake", "ocr_rotate": "none"}, {}, []),
    ("clean", "maria jose", {}, {"per_page": True, "write_report": False},
     ["--per-page", "--no-report"]),
]


@pytest.mark.parametrize("tree, term, changes, choices, options", CASES,
                         ids=["normalized", "fuzzy", "exact", "regex", "ocr", "ocr-rotate", "per-page"])
def test_marked_pages_give_the_result_of_from_csv(api, tmp_path, tree, term, changes, choices,
                                                  options):
    root = tmp_path / "RH"
    root.mkdir()
    TREES[tree](root)
    run_id, done = _run(api, "review", {"form": form(root, tmp_path / "x", term=term,
                                                     **changes)})
    ids = [r["id"] for r in done["list_rows"]][1:]  # the first one is unmarked
    assert ids
    api._dialogs.answer = str(tmp_path / "marcadas.csv")
    api.save_list(run_id, ids)
    _cli("extract", "--from-csv", str(tmp_path / "marcadas.csv"), "-o", str(tmp_path / "cli"),
         *options)

    _, marked = _run(api, "extract_marked", {
        "run_id": run_id, "ids": ids, "output_dir": str(tmp_path / "janela"), **choices})
    assert _result(tmp_path / "janela") == _result(tmp_path / "cli")
    assert Path(marked["output_dir"]).is_dir()
    assert (marked["report_file"] is None) == ("--no-report" in options)


def test_no_list_is_written_to_extract_the_marked_pages(api, clean_tree, tmp_path):
    run_id, done = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    before = _files(tmp_path)
    _run(api, "extract_marked", {"run_id": run_id, "ids": [0], "write_report": False,
                                 "output_dir": str(tmp_path / "saida")})
    new = [f for f in _files(tmp_path) if f not in before]
    assert [f for f in new if not f.startswith(("saida/", "dados-janela/"))] == []
    assert not [f for f in new if f.endswith(".csv")]
    assert api.bootstrap()["history"]["pastas_destino"][0]["path"] == str(tmp_path / "saida")


def test_marked_pages_can_be_extracted_again(api, clean_tree, tmp_path):
    """The list stays after an extraction: another choice of pages, another folder."""
    run_id, _ = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    for name, ids in (("a", [0]), ("b", [0, 1, 2])):
        _run(api, "extract_marked", {"run_id": run_id, "ids": ids,
                                     "output_dir": str(tmp_path / name)})
        assert len(list((tmp_path / name).rglob("*.pdf")))


@pytest.mark.parametrize("output, code", [("", "output_empty"), ("RH", "output_inside_input"),
                                          ("RH/vazia", "output_inside_input")])
def test_the_output_is_checked_before_starting(api, clean_tree, tmp_path, output, code):
    run_id, _ = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    folder = str(tmp_path / output) if output else ""
    result = api.start_run("extract_marked", {"run_id": run_id, "ids": [0],
                                              "output_dir": folder})
    assert (result["error"]["code"], result["error"]["field"]) == (code, "output_dir")


def test_only_the_last_list_of_the_window(api, clean_tree, tmp_path):
    payload = {"run_id": 99, "ids": [0], "output_dir": str(tmp_path / "saida")}
    assert api.start_run("extract_marked", payload)["error"]["code"] == "not_listed"
    assert api.save_list(99, [0])["error"]["code"] == "not_listed"


# -- saving ------------------------------------------------------------------------------
def test_save_only_the_marked_pages(api, clean_tree, tmp_path, monkeypatch):
    from spdf.gui import winsys

    monkeypatch.setattr(winsys, "documents_dir", lambda: tmp_path)
    run_id, done = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    assert api.save_list(run_id, [0]) == {"cancelled": True}
    assert api._dialogs.asked == [(str(tmp_path), "lista-maria-jose.csv")]

    folder = tmp_path / "listas"
    folder.mkdir()
    api._dialogs.answer = str(folder / "revisada")  # typed without the extension
    assert api.save_list(run_id, [0, 2]) == {"path": str(folder / "revisada.csv")}
    with open(folder / "revisada.csv", encoding="utf-8-sig", newline="") as fh:
        saved = list(csv.reader(fh, delimiter=";"))
    assert saved[0] == HEADER.split(";")
    rows = done["list_rows"]
    assert [(r[1], r[2]) for r in saved[1:]] == [
        (rows[i]["path"], str(rows[i]["page"])) for i in (0, 2)]

    assert api.save_list(run_id, [1])["error"]["code"] == "exists"
    assert len((folder / "revisada.csv").read_text(encoding="utf-8-sig").splitlines()) == 3
    assert api._dialogs.asked[-1][0] == str(folder)  # the folder of the last list


def test_a_list_is_never_saved_among_the_pdfs(api, clean_tree, tmp_path):
    run_id, _ = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    api._dialogs.answer = str(clean_tree.root / "2025" / "lista.csv")
    assert api.save_list(run_id, [0])["error"]["code"] == "list_inside_input"
    api._dialogs.answer = str(tmp_path / "nao" / "existe" / "lista.csv")
    assert api.save_list(run_id, [0])["error"]["code"] == "list_not_saved"


# -- opening a saved list ------------------------------------------------------------------
def test_choose_list(api, tmp_path):
    assert api.choose_list() == {"cancelled": True}
    api._dialogs.answer = str(tmp_path / "l.csv")
    assert api.choose_list() == {"path": str(tmp_path / "l.csv")}


def _write(path: Path, rows: list[str], header: str = HEADER) -> Path:
    path.write_bytes("\r\n".join([header, *rows, ""]).encode("utf-8-sig"))
    return path


def test_opening_an_edited_list_checks_it_now(api, clean_tree, tmp_path):
    march = clean_tree.root / "2025/03-Marco/folha.pdf"
    april = clean_tree.root / "2025/04-Abril/folha.pdf"
    tail = "exato;100%;não;ok;tolerante"
    lista = _write(tmp_path / "editada.csv", [
        f"maria jose;{march};1;{tail}",
        f"maria jose;{march};2;{tail}",                    # no longer matches
        f"maria jose;{april};abc;{tail}",                  # not a page
        f"maria jose;{april};2;{tail}",
        f"maria jose;{tmp_path / 'sumiu.pdf'};1;{tail}",   # the file is gone
        f"maria jose;{april};99;{tail}",                   # beyond the end
    ])
    before = _files(tmp_path)
    run_id, done = _run(api, "check_list", {"path": str(lista)})
    assert [(r["path"], r["page"]) for r in done["list_rows"]] == [(str(march), 1),
                                                                   (str(april), 2)]
    notice = done["notice"]
    assert sorted(n["lines"][0] for n in notice["invalid"]) == [4, 6, 7]
    [gone] = notice["unconfirmed"]
    assert (gone["lines"], gone["file"], gone["page"], gone["reason"]) == (
        [3], str(march), "2", "NOT_FOUND")
    assert _files(tmp_path) == before and done["rule"]["term"] == "maria jose"

    # The pages that no longer match are never extracted.
    _run(api, "extract_marked", {"run_id": run_id, "ids": [0, 1],
                                 "output_dir": str(tmp_path / "saida")})
    _cli("extract", "--from-csv", str(lista), "-o", str(tmp_path / "cli"))
    window, cli = _result(tmp_path / "saida"), _result(tmp_path / "cli")
    assert {k: v for k, v in window.items() if k.endswith(".pdf")} == \
        {k: v for k, v in cli.items() if k.endswith(".pdf")}


@pytest.mark.parametrize("content, words", [
    (None, "não existe"),
    ("", "vazia"),
    ("nome;caminho\r\nx;y\r\n", "colunas obrigatórias"),
    (f"{HEADER}\r\nmaria;D:\\a.pdf;1;;;;;\r\njoao;D:\\a.pdf;1;;;;;\r\n", "mais de um termo"),
])
def test_an_unusable_list(api, tmp_path, content, words):
    path = tmp_path / "ruim.csv"
    if content is not None:
        path.write_bytes(content.encode("utf-8-sig"))
    error = api.start_run("check_list", {"path": str(path)})["error"]
    assert error["code"] == "list_unusable" and words in error["params"]["detail"]
    detail = error["params"]["detail"]
    assert "spdf" not in detail and "--" not in detail and "\n" not in detail


def test_a_list_read_by_an_engine_that_is_not_ready(api, tmp_path, monkeypatch):
    root = tmp_path / "RH"
    root.mkdir()
    TREES["ocr"](root)
    lista = _write(tmp_path / "l.csv", [
        f"maria jose;{root / '2025/03-Marco/Ponto/ponto_marco.pdf'};2;exato;100%;fake;ok;tolerante"])
    monkeypatch.setattr(registry, "discover_engines", lambda: {
        "fake": FakeEntryPoint("fake", lambda: FakeEngine(ready=False))})
    error = api.start_run("check_list", {"path": str(lista)})["error"]
    assert error["code"] == "list_engine_missing" and error["params"] == {"engine": "fake"}


def test_one_run_at_a_time(api, clean_tree, tmp_path):
    run_id, _ = _run(api, "review", {"form": form(clean_tree.root, tmp_path / "x")})
    started = api.start_run("review", {"form": form(clean_tree.root, tmp_path / "x")})
    for kind, payload in (("review", {"form": form(clean_tree.root, tmp_path / "x")}),
                          ("extract_marked", {"run_id": run_id, "ids": [0],
                                              "output_dir": str(tmp_path / "s")}),
                          ("check_list", {"path": str(tmp_path / "l.csv")})):
        result = api.start_run(kind, payload)
        if "error" in result:  # the review may have ended already on a fast machine
            assert result["error"]["code"] in ("busy", "not_listed", "list_unusable")
    finish(api, started["run_id"])


# -- the complete log (US6, FR-032) ----------------------------------------------------------
def test_every_run_writes_its_own_complete_log(api, sample_tree, tmp_path):
    api.window_prefs({"log_completo": True})
    logs = tmp_path / "dados-janela" / "logs"
    data = form(sample_tree.root, tmp_path / "saida")

    def new_log(kind: str, payload: dict) -> tuple[int, dict]:
        before = set(logs.glob("log-*.txt"))
        run_id, done = _run(api, kind, payload)
        added = set(logs.glob("log-*.txt")) - before
        assert len(added) == 1, (kind, added)
        assert "start " in added.pop().read_text(encoding="utf-8")
        return run_id, done

    new_log("extract", {"form": data})
    review, done = new_log("review", {"form": data})
    ids = [row["id"] for row in done["list_rows"]]
    new_log("extract_marked", {"run_id": review, "ids": ids, "output_dir": data["output_dir"]})
    api._dialogs.answer = str(tmp_path / "lista.csv")
    api.save_list(review, ids)
    new_log("check_list", {"path": str(tmp_path / "lista.csv")})

    api.window_prefs({"log_completo": False})
    before = set(logs.glob("log-*.txt"))
    _run(api, "review", {"form": data})
    assert set(logs.glob("log-*.txt")) == before
