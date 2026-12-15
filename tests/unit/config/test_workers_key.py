"""The run.workers key (013, research R10; data-model.md: run.workers)."""

import os
from dataclasses import replace

import pytest

from spdf.config import ConfigValueError, find_key
from spdf.config.values import ValueKind, display, from_file, parse, to_file


@pytest.fixture
def key():
    return find_key("run.workers")


def test_the_key(key):
    assert key.kind is ValueKind.WORKERS and key.default == "auto"
    assert key.cli_option == "--workers" and key.section == "run"
    assert key.description == "Processos usados nas buscas: auto (um por núcleo) ou um número"


@pytest.mark.parametrize(("typed", "value"), [("auto", "auto"), ("AUTO", "auto"), ("1", 1),
                                              (" 8 ", 8)])
def test_accepted_values(key, typed, value):
    assert parse(key, typed) == value


@pytest.mark.parametrize("typed", ["0", "-1", "dois", "", "1.5"])
def test_refused_values(key, typed):
    with pytest.raises(ConfigValueError) as info:
        parse(key, typed)
    assert str(info.value) == (f"Valor inválido para run.workers: {typed}. "
                               "Aceito: auto ou inteiro, 1 ou mais.")


@pytest.mark.parametrize(("raw", "value"), [("auto", "auto"), (3, 3)])
def test_values_read_from_the_file(key, raw, value):
    assert from_file(key, raw) == value


@pytest.mark.parametrize("raw", [0, -2, "três", True, 2.0])
def test_values_refused_in_the_file(key, raw):
    with pytest.raises(ConfigValueError):
        from_file(key, raw)


def test_written_and_shown(key):
    assert to_file(key, "auto") == "auto" and to_file(key, 4) == 4
    assert display(key, "auto") == "auto" and display(key, 4) == "4"


# -- the effective number: -w typed > run.workers > one per processor -------------------
def test_default_is_one_per_processor():
    from spdf.search.workers import default_workers

    assert default_workers() == (os.cpu_count() or 1)


def test_the_key_sets_the_default(write_config):
    from spdf.search.workers import default_workers

    write_config("[run]\nworkers = 2\n")
    assert default_workers() == 2
    write_config('[run]\nworkers = "auto"\n')
    assert default_workers() == (os.cpu_count() or 1)


def test_an_invalid_value_in_the_file_falls_back_to_one_per_processor(write_config):
    from spdf.search.workers import default_workers

    write_config("[run]\nworkers = 0\n")
    assert default_workers() == (os.cpu_count() or 1)


def test_typed_workers_win_in_extract_and_find(write_config, tmp_path):
    from spdf.search.requests import SearchRequest, prepare_extract, prepare_find

    write_config("[run]\nworkers = 2\n")
    source = tmp_path / "pdfs"
    source.mkdir()
    request = SearchRequest(term="a", input_dir=str(source), output_dir=str(tmp_path / "out"))
    assert prepare_extract(request).options.workers == 2
    assert prepare_find(request).options.workers == 2
    assert prepare_extract(replace(request, workers=4)).options.workers == 4


def test_the_fill_uses_the_key(write_config, tmp_path):
    from spdf.search.requests import SearchRequest, prepare_fill

    write_config("[run]\nworkers = 3\n")
    request = SearchRequest(term="", input_dir=str(tmp_path))
    assert prepare_fill(request).options.workers == 3
    assert prepare_fill(replace(request, workers=5)).options.workers == 5
