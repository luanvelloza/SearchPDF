"""Records: erros\\ and logs\\ of the window (013 research R12, data-model ErrorRecord/LogRecord)."""

import os
import re
import threading
import time
from datetime import datetime, timedelta

import pytest

from spdf import __version__
from spdf.gui.records import RECORDS_MAX, Records
from spdf.gui.store import WindowStore


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 14, 10, 0, 0)

    def __call__(self):
        return self.now

    def tick(self, seconds=1):
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


@pytest.fixture
def records(store, clock):
    return Records(store, clock=clock)


def _raise(message="falhou", kind=RuntimeError):
    try:
        raise kind(message)
    except BaseException as exc:
        return exc


def _boom_here():
    return _raise("em outro lugar")


# -- error records ----------------------------------------------------------------------
def test_error_record_name_and_content(records, store):
    path = records.error("start_run", _raise())
    assert path == store.errors_dir / "erro-20261214-100000.txt"
    text = path.read_text(encoding="utf-8")
    assert f"Versão: {__version__}" in text
    assert "Edição: " in text and "Windows: " in text
    assert "Operação: start_run" in text
    assert "Quando: 14/12/2026 10:00:00" in text
    assert "Traceback (most recent call last)" in text and "RuntimeError: falhou" in text


def test_same_error_again_is_counted_in_the_last_file(records, store, clock):
    first = records.error("start_run", _raise())
    clock.tick()
    assert records.error("start_run", _raise()) == first
    clock.tick()
    assert records.error("start_run", _raise()) == first
    assert len(list(store.errors_dir.iterdir())) == 1
    text = first.read_text(encoding="utf-8")
    assert "Aconteceu de novo em 14/12/2026 10:00:01 (2 vezes no total)." in text
    assert "Aconteceu de novo em 14/12/2026 10:00:02 (3 vezes no total)." in text


@pytest.mark.parametrize("other", [lambda: _raise("outra mensagem"),
                                   lambda: _raise(kind=ValueError),
                                   _boom_here])
def test_a_different_error_gets_a_new_file(records, store, clock, other):
    records.error("start_run", _raise())
    clock.tick()
    records.error("start_run", other())
    assert len(list(store.errors_dir.iterdir())) == 2


def test_two_errors_in_the_same_second(records, store):
    records.error("a", _raise("um"))
    second = records.error("a", _raise("dois"))
    assert second is not None and second.name.startswith("erro-20261214-100000")
    assert len(list(store.errors_dir.iterdir())) == 2


def test_at_most_ten_files(records, store, clock):
    for i in range(100):
        records.error("start_run", _raise(f"erro {i}"))
        clock.tick()
    files = sorted(store.errors_dir.iterdir())
    assert len(files) == RECORDS_MAX == 10
    assert "erro 99" in files[-1].read_text(encoding="utf-8")


def test_old_files_are_pruned_when_opening(records, store, clock):
    old = records.error("a", _raise("velho"))
    clock.tick()
    new = records.error("a", _raise("novo"))
    log = records.new_log()
    log.write_text("x", encoding="utf-8")
    month_ago = time.time() - 31 * 24 * 3600
    os.utime(old, (month_ago, month_ago))
    os.utime(log, (month_ago, month_ago))
    records.prune()
    assert not old.exists() and not log.exists() and new.exists()


def test_writing_fails_quietly(store, clock, monkeypatch):
    store.directory.mkdir(parents=True)
    store.errors_dir.write_text("um arquivo no lugar da pasta", encoding="utf-8")
    assert Records(store, clock=clock).error("a", _raise()) is None


# -- logs -------------------------------------------------------------------------------
def test_new_log(records, store, clock):
    log = records.new_log()
    assert log == store.logs_dir / "log-20261214-100000.txt"
    assert store.logs_dir.is_dir() and not log.exists()  # the pipeline writes it


def test_new_log_keeps_ten(records, store, clock):
    for _ in range(12):
        records.new_log().write_text("x", encoding="utf-8")
        clock.tick()
    assert len(list(store.logs_dir.iterdir())) == RECORDS_MAX  # each new name leaves room for itself
    assert re.fullmatch(r"log-\d{8}-\d{6}\.txt", records.new_log().name)


# -- space and clearing -----------------------------------------------------------------
def test_usage_and_clear(records, store):
    assert records.usage() == {"bytes": 0, "files": 0}
    records.error("a", _raise())
    records.new_log().write_text("12345", encoding="utf-8")
    usage = records.usage()
    assert usage["files"] == 2 and usage["bytes"] > 5
    records.clear()
    assert records.usage() == {"bytes": 0, "files": 0}
    assert store.prefs().apagar_webview is True


def test_two_windows_writing_and_clearing(store):
    first, second = Records(store), Records(store)
    errors = []

    def work(records, n):
        try:
            for i in range(30):
                records.error("x", _raise(f"{n}-{i}"))
                records.prune()
                if i % 7 == 0:
                    records.clear()
                records.usage()
        except Exception as exc:  # pragma: no cover - the failure we look for
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(r, n)) for n, r in enumerate((first, second))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(list(store.errors_dir.iterdir())) <= RECORDS_MAX


# -- what the records may hold (014 FR-013) ---------------------------------------------
SECRET = "RECIBO DE PAGAMENTO Funcionário: TEXTO SIGILOSO DA PAGINA 7319 Salário base"


def test_an_error_in_the_middle_of_the_ocr_leaves_no_page_text(store, write_config,
                                                               keeps_text, monkeypatch,
                                                               tmp_path):
    """The page was read, then something unexpected broke: the record of the error and the
    full record name the error and the folder, never what the page said."""
    from spdf.extraction.ocr import registry
    from spdf.extraction.ocr.context import OcrContext
    from spdf.gui.api import GuiApi
    from tests.fake_ocr import FakeEngine, FakeEntryPoint
    from tests.pdf_factory import make_scanned_pdf, scanned_receipt

    from spdf.search import worker

    write_config('[run]\nworkers = 1\n[ocr]\nengine = "fake"\n')
    fake = FakeEngine(text=SECRET)
    monkeypatch.setattr(registry, "discover_engines",
                        lambda: {"fake": FakeEntryPoint("fake", lambda: fake)})
    worker._engine.cache_clear()  # one engine per process: not the one of another test
    read = OcrContext.page_texts

    def breaks_after_reading(self, *args, **kwargs):
        texts = read(self, *args, **kwargs)
        if any(SECRET in t.text for t in texts):
            raise RuntimeError("falha inesperada depois de ler a página")
        return texts

    monkeypatch.setattr(OcrContext, "page_texts", breaks_after_reading)
    root = tmp_path / "Ponto"
    make_scanned_pdf(root / "janeiro.pdf", [scanned_receipt("Pessoa do teste dos registros")])
    store.update_prefs(log_completo=True)
    api = GuiApi(store)
    form = {"term": "sigiloso", "input_dir": str(root), "output_dir": str(tmp_path / "saida"),
            "mode": "normalized", "ocr": True, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "fake", "ocr_rotate": "auto", "write_report": True, "per_page": False}
    started = api.start_run("extract", {"form": form})
    assert "run_id" in started, started
    run_id = started["run_id"]
    deadline, after, ended = time.monotonic() + 60, 0, None
    while ended is None and time.monotonic() < deadline:
        batch = api.next_events(run_id, after)
        after = batch["last"]
        ended = next((m for m in batch["messages"] if m["kind"] in ("done", "failed")), None)
    assert ended is not None and fake.calls
    written = [p for folder in (store.errors_dir, store.logs_dir) if folder.exists()
               for p in folder.iterdir()]
    assert any("falha inesperada" in p.read_text(encoding="utf-8") for p in written)
    for path in written:
        text = path.read_text(encoding="utf-8")
        assert "SIGILOSO DA PAGINA" not in text and "7319" not in text, path.name
    worker._engine.cache_clear()
