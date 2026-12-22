"""spdf.shared.edition: the executable's edition (005, research R9).

data-model.md: Edição.name, Edição.engines.
"""

import json

import pytest

from spdf.shared import OTHER_ENGINES_HINT, Edition, current_edition


@pytest.fixture
def edition_file(tmp_path, monkeypatch):
    def write(content: str):
        path = tmp_path / "edition.json"
        path.write_text(content, encoding="utf-8")
        monkeypatch.setenv("SPDF_EDITION_FILE", str(path))
        current_edition.cache_clear()
        return path

    yield write
    current_edition.cache_clear()


def test_without_the_file_there_is_no_edition(tmp_path, monkeypatch):
    monkeypatch.setenv("SPDF_EDITION_FILE", str(tmp_path / "nao-existe.json"))
    current_edition.cache_clear()
    assert current_edition() is None
    monkeypatch.delenv("SPDF_EDITION_FILE")
    current_edition.cache_clear()
    assert current_edition() is None  # the development install has no edition.json
    current_edition.cache_clear()


def test_the_executable_edition(edition_file):
    edition_file(json.dumps({"name": "executável", "engines": ["windows"]}))
    assert current_edition() == Edition(name="executável", engines=("windows",))


def test_read_once_per_process(edition_file):
    path = edition_file(json.dumps({"name": "executável", "engines": ["windows"]}))
    first = current_edition()
    path.write_text("quebrado", encoding="utf-8")
    assert current_edition() is first


@pytest.mark.parametrize(("content", "problem"), [
    ("{quebrado", "JSON"),
    (json.dumps({"engines": ["windows"]}), "name"),
    (json.dumps({"name": "executável"}), "engines"),
    (json.dumps({"name": "executável", "engines": []}), "engines"),
    (json.dumps({"name": "executável", "engines": "windows"}), "engines"),
    (json.dumps({"name": "", "engines": ["windows"]}), "name"),
])
def test_invalid_file_is_a_package_error(edition_file, content, problem):
    edition_file(content)
    with pytest.raises(RuntimeError, match=f"edition.json.*{problem}"):
        current_edition()


def test_other_engines_hint_text():
    assert OTHER_ENGINES_HINT == ('Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: '
                                  'veja "Motores de OCR" no guia de instalação (INSTALACAO.md).')


def test_the_hint_does_not_name_one_form_of_installation():
    """The same line in the executable and in the app of the Store (014 R10)."""
    assert "executável" not in OTHER_ENGINES_HINT and "Store" not in OTHER_ENGINES_HINT


def test_the_edition_of_the_store(edition_file):
    edition_file('{"name": "Microsoft Store", "engines": ["windows"]}')
    assert current_edition() == Edition(name="Microsoft Store", engines=("windows",))
