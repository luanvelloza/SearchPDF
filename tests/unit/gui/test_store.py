"""WindowStore: janela.json and the protected historico.dat (013 research R11, 014 ADR 0021)."""

import json
import threading
from pathlib import Path

import pytest

from spdf.gui import store as store_module
from spdf.gui.store import HISTORY_MAX, History, WindowPrefs, WindowStore, gui_dir
from spdf.shared import ProtectError, protect, protection, unprotect


@pytest.fixture
def store(tmp_path):
    return WindowStore(tmp_path / "janela")


# -- location ---------------------------------------------------------------------------
def test_folder_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("SPDF_GUI_DIR", str(tmp_path / "x"))
    assert gui_dir() == tmp_path / "x"


def test_folder_in_the_local_profile(monkeypatch, tmp_path):
    monkeypatch.delenv("SPDF_GUI_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert gui_dir() == tmp_path / "spdf" / "janela"


def test_subfolders(store):
    assert store.errors_dir == store.directory / "erros"
    assert store.logs_dir == store.directory / "logs"
    assert store.webview_dir == store.directory / "webview"


# -- janela.json ------------------------------------------------------------------------
def test_default_prefs_without_file(store):
    assert store.prefs() == WindowPrefs("sistema", True, False, False)
    assert not store.directory.exists()  # reading creates nothing


def test_prefs_are_saved(store):
    prefs = store.update_prefs(tema="escuro", log_completo=True)
    assert prefs == WindowPrefs("escuro", True, True, False)
    data = json.loads((store.directory / "janela.json").read_text(encoding="utf-8"))
    assert data == {"versao": 1, "tema": "escuro", "lembrar_termos": True,
                    "log_completo": True, "apagar_webview": False, "previa_largura": 0}
    assert WindowStore(store.directory).prefs() == prefs


def test_invalid_pref_is_refused(store):
    with pytest.raises(ValueError):
        store.update_prefs(tema="azul")
    with pytest.raises(ValueError):
        store.update_prefs(cor="azul")


@pytest.mark.parametrize("width", [-1, 50.1, True, "40", None, float("nan")])
def test_invalid_width_of_the_page_is_refused(store, width):
    with pytest.raises(ValueError):
        store.update_prefs(previa_largura=width)
    store.update_prefs(previa_largura=50)
    path = store.directory / "janela.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "previa_largura": width}), encoding="utf-8")
    assert store.prefs().previa_largura == 0  # and the rest of the file still counts


@pytest.mark.parametrize("text", ["{não é json", '{"versao": 2, "tema": "escuro"}', "[]",
                                  '{"versao": 1, "tema": "azul", "log_completo": "sim"}'])
def test_unreadable_or_other_version_is_ignored_and_replaced(store, text):
    store.directory.mkdir(parents=True)
    path = store.directory / "janela.json"
    path.write_text(text, encoding="utf-8")
    assert store.prefs() == WindowPrefs()
    store.update_prefs(tema="claro")
    assert json.loads(path.read_text(encoding="utf-8"))["tema"] == "claro"


def test_turning_off_remembered_terms_erases_them(store, tmp_path):
    store.remember_run(str(tmp_path), str(tmp_path / "out"), "Maria")
    store.update_prefs(lembrar_termos=False)
    history = store.history()
    assert history.termos == () and history.pastas_pdf == (str(tmp_path),)
    store.remember_run(str(tmp_path), None, "José")
    assert store.history().termos == ()


# -- historico.dat ----------------------------------------------------------------------
def test_history_most_recent_first_without_repeats(store, tmp_path):
    folders = [tmp_path / f"p{i}" for i in range(12)]
    for i, folder in enumerate(folders):
        folder.mkdir()
        store.remember_run(str(folder), str(folder), f"termo {i}")
    store.remember_run(str(folders[3]).upper(), None, "TERMO 5")
    history = store.history()
    assert len(history.pastas_pdf) == HISTORY_MAX == 10
    assert history.pastas_pdf[0] == str(folders[3]).upper()
    assert sum(1 for p in history.pastas_pdf if p.lower() == str(folders[3]).lower()) == 1
    assert history.pastas_destino[0] == str(folders[11])
    assert history.termos[0] == "TERMO 5" and "termo 5" not in history.termos
    assert len(history.termos) == 10


def test_a_destination_not_created_yet_can_be_chosen(store, tmp_path):
    """It is created when the result is written; without the drive, it cannot be."""
    drive = next(f"{c}:\\" for c in "ZYXWVUTSRQ" if not Path(f"{c}:\\").exists())
    store.remember_run(None, drive + "saida", None)
    store.remember_run(None, str(tmp_path / "nova"), None)
    assert store.history_view()["pastas_destino"] == [
        {"path": str(tmp_path / "nova"), "available": True},
        {"path": drive + "saida", "available": False}]


def test_missing_folder_is_unavailable(store, tmp_path):
    gone = tmp_path / "sumiu"
    store.remember_run(str(gone), str(tmp_path), "a")
    view = store.history_view()
    assert view["pastas_pdf"] == [{"path": str(gone), "available": False}]
    assert view["pastas_destino"] == [{"path": str(tmp_path), "available": True}]
    assert view["termos"] == ["a"]


def test_clear_history(store, tmp_path):
    store.remember_run(str(tmp_path), None, "a")
    store.clear_history()
    assert store.history() == History()
    assert list(store.directory.iterdir()) == []
    store.clear_history()  # twice is fine


def test_unreadable_history_is_ignored(store, tmp_path):
    store.directory.mkdir(parents=True)
    (store.directory / "historico.dat").write_bytes(b"\xff\xfe lixo")
    assert store.history() == History()
    store.remember_run(str(tmp_path), None, "a")
    assert store.history().termos == ("a",)


def test_history_items_of_the_wrong_type_are_dropped(store):
    store.directory.mkdir(parents=True)
    (store.directory / "historico.dat").write_bytes(protect(
        json.dumps({"versao": 1, "pastas_pdf": ["C:\\a", 3, None], "termos": "x"}).encode()))
    assert store.history() == History(pastas_pdf=("C:\\a",))


def _readable(folder, *words):
    return [(p.name, w) for p in folder.rglob("*") if p.is_file() for w in words
            for encoding in ("utf-8", "utf-16-le")
            if w.lower().encode(encoding) in p.read_bytes().lower()]


def test_the_history_is_not_readable(store, tmp_path):
    folder = tmp_path / "Pasta Sigilosa"
    folder.mkdir()
    store.remember_run(str(folder), str(folder / "saída"), "Maria da Conceição")
    assert store.history().termos == ("Maria da Conceição",)
    assert _readable(store.directory, "Sigilosa", "Maria", "Conceição") == []


def _old_history(store, **items):
    store.directory.mkdir(parents=True)
    path = store.directory / "historico.json"
    path.write_text(json.dumps({"versao": 1, **items}), encoding="utf-8")
    return path


def test_the_readable_history_of_older_versions_is_converted(store, tmp_path):
    old = _old_history(store, pastas_pdf=[str(tmp_path)], pastas_destino=["C:\\b"],
                       termos=["Maria", "José"])
    expected = History((str(tmp_path),), ("C:\\b",), ("Maria", "José"))
    assert store.history() == expected
    assert not old.exists() and store.history() == expected
    assert _readable(store.directory, "Maria") == []


def test_the_new_history_wins_over_an_old_file(store, tmp_path):
    """An older version used again after the update leaves a readable file behind."""
    store.remember_run(str(tmp_path), None, "novo")
    old = store.directory / "historico.json"
    old.write_text(json.dumps({"versao": 1, "termos": ["velho"]}), encoding="utf-8")
    assert store.history().termos == ("novo",)
    assert not old.exists()


def test_an_old_history_with_a_defect_is_deleted(store):
    store.directory.mkdir(parents=True)
    (store.directory / "historico.json").write_bytes(b"\xff\xfe Maria")
    assert store.history() == History()
    assert not (store.directory / "historico.json").exists()


def test_without_protection_nothing_is_written(store, tmp_path, monkeypatch):
    def fail(data):
        raise ProtectError("sem proteção")

    monkeypatch.setattr(store_module, "protect", fail)
    store.remember_run(str(tmp_path), None, "Maria")  # no exception
    assert store.history() == History()
    assert _readable(tmp_path, "Maria") == []


def test_an_old_history_that_cannot_be_converted_does_not_stay_readable(store, monkeypatch):
    def fail(data):
        raise ProtectError("sem proteção")

    old = _old_history(store, termos=["Maria"])
    monkeypatch.setattr(protection, "protect", fail)
    assert store.history() == History()
    assert not old.exists() and _readable(store.directory, "Maria") == []


def test_clearing_also_deletes_the_file_of_older_versions(store):
    old = _old_history(store, termos=["Maria"])
    store.clear_history()
    assert not old.exists() and store.history() == History()


# -- writing ----------------------------------------------------------------------------
def test_writing_is_atomic(store, monkeypatch, tmp_path):
    store.update_prefs(tema="claro")
    import spdf.gui.store as module

    def broken_replace(src, dst):
        raise OSError("disco cheio")

    monkeypatch.setattr(module.os, "replace", broken_replace)
    store.update_prefs(tema="escuro")  # no exception (FR-027)
    monkeypatch.undo()
    assert store.prefs().tema == "claro"
    assert [p.name for p in store.directory.iterdir()] == ["janela.json"]  # no temp left


def test_two_windows_writing_at_once(tmp_path):
    first, second = WindowStore(tmp_path / "j"), WindowStore(tmp_path / "j")
    errors = []

    def write(store, n):
        try:
            for i in range(40):
                store.remember_run(str(tmp_path), None, f"{n}-{i}")
                store.update_prefs(tema=("claro", "escuro")[i % 2])
        except Exception as exc:  # pragma: no cover - the failure we look for
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(s, n)) for n, s in enumerate((first, second))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    prefs = (tmp_path / "j" / "janela.json").read_bytes()
    saved = unprotect((tmp_path / "j" / "historico.dat").read_bytes())
    assert json.loads(prefs)["versao"] == json.loads(saved)["versao"] == 1
    assert len(first.history().termos) == 10
    assert not [p for p in (tmp_path / "j").iterdir() if p.suffix == ".tmp"]


def test_nothing_goes_to_the_config_file(store, tmp_path, isolated_config):
    store.update_prefs(tema="escuro")
    store.remember_run(str(tmp_path), None, "Maria")
    assert not (isolated_config / "config.toml").exists()
