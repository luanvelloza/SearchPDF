"""spdf.search.requests: the options of a run, for the command line and the window (013 R6).

data-model.md: SearchRequest, SearchUsageError. The command line keeps its exact messages
(tests/golden); here the codes and fields the window needs, and the same options.
"""

import os
from pathlib import Path

import pytest

from spdf.search.requests import SearchRequest, SearchUsageError, prepare_extract, prepare_find
from spdf.shared import ExtractOptions, FindOptions, MatchMode, Verbosity


@pytest.fixture
def folders(tmp_path):
    source = tmp_path / "pdfs"
    source.mkdir()
    return source, tmp_path / "saida"


def _error(call, *args, **kwargs) -> SearchUsageError:
    with pytest.raises(SearchUsageError) as info:
        call(*args, **kwargs)
    return info.value


# -- the options --------------------------------------------------------------------------
def test_extract_options_with_the_defaults(folders):
    source, out = folders
    run = prepare_extract(SearchRequest(term="Maria", input_dir=str(source), output_dir=str(out)))
    options = run.options
    assert isinstance(options, ExtractOptions)
    assert (options.target, options.input_dir, options.output_dir) == ("Maria", source.resolve(),
                                                                      out.resolve())
    assert options.mode is MatchMode.NORMALIZED and options.recursive
    assert (options.include, options.exclude, options.skip_cloud) == ((), (), False)
    assert (options.per_page, options.write_report, options.dry_run) == (False, True, False)
    assert options.workers == (os.cpu_count() or 1)
    assert options.verbosity is Verbosity.NORMAL and options.log_file is None
    assert (options.ocr, options.fuzzy, options.fuzzy_threshold) == (False, False, 85)
    assert (options.ocr_dpi, options.ocr_rotate, options.ocr_min_chars) == (300, "auto", 50)
    assert options.use_cache and run.warnings == ()
    assert run.guard is not None


def test_every_choice_reaches_the_options(folders):
    source, out = folders
    request = SearchRequest(
        term="Maria", input_dir=str(source), output_dir=str(out), exact=True, recursive=False,
        include=("2024*",), exclude=("*backup*",), skip_cloud=True, per_page=True,
        write_report=False, dry_run=True, ocr=True, ocr_dpi=200, ocr_rotate="cw",
        ocr_min_chars=10, ocr_force=True, no_cache=True, workers=2, quiet=True)
    options = prepare_extract(request).options
    assert options.mode is MatchMode.EXACT and not options.recursive
    assert (options.include, options.exclude) == (("2024*",), ("*backup*",))
    assert options.skip_cloud and options.per_page and not options.write_report
    assert options.dry_run and options.workers == 2 and options.verbosity is Verbosity.QUIET
    assert options.ocr and options.ocr_source == "cli" and options.ocr_force
    assert (options.ocr_dpi, options.ocr_rotate, options.ocr_min_chars) == (200, "cw", 10)
    assert not options.use_cache


def test_the_configuration_fills_what_was_not_chosen(folders, write_config):
    source, out = folders
    write_config("[ocr]\nenabled = true\ndpi = 150\n[fuzzy]\nenabled = true\nthreshold = 90\n")
    options = prepare_extract(SearchRequest(term="Maria", input_dir=str(source),
                                            output_dir=str(out))).options
    assert options.ocr and options.ocr_source == "config" and options.ocr_dpi == 150
    assert options.fuzzy and options.fuzzy_source == "config" and options.fuzzy_threshold == 90


def test_a_typed_choice_wins_over_the_configuration(folders, write_config):
    source, out = folders
    write_config("[ocr]\nenabled = true\n")
    options = prepare_extract(SearchRequest(term="Maria", input_dir=str(source),
                                            output_dir=str(out), no_ocr=True)).options
    assert not options.ocr


def test_configuration_warnings_come_back(folders, write_config):
    source, out = folders
    write_config("[ocr]\ndpi = 5000\n")
    run = prepare_extract(SearchRequest(term="Maria", input_dir=str(source), output_dir=str(out)))
    assert run.warnings and "ocr.dpi" in run.warnings[0]
    assert run.options.ocr_dpi == 300


def test_find_options(folders):
    source, _ = folders
    run = prepare_find(SearchRequest(term="a.b", input_dir=str(source), regex=True))
    assert isinstance(run.options, FindOptions)
    assert run.options.mode is MatchMode.REGEX and run.options.target == "a.b"


def test_the_list_extraction_uses_the_given_guard(folders, tmp_path):
    from spdf.shared import InputGuard

    source, _ = folders
    other = tmp_path / "outra"
    other.mkdir()
    guard = InputGuard(source, other, from_list=True)
    error = _error(prepare_extract, SearchRequest(term="Maria", input_dir=str(source),
                                                  output_dir=str(other / "x"), from_list=True),
                   guard=guard)
    assert (error.field, error.code) == ("output_dir", "output_inside_input")


# -- the errors: field and code for the window, the command line's message ------------------
def test_empty_term(folders):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="  ", input_dir=str(source),
                                                  output_dir=str(out)))
    assert (error.field, error.code, error.message) == ("term", "term_empty",
                                                        "O termo não pode ser vazio.")


def test_input_folder_missing_or_not_a_folder(folders, tmp_path):
    _, out = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(tmp_path / "nada"),
                                                  output_dir=str(out)))
    assert (error.field, error.code) == ("input_dir", "input_missing")
    assert error.message.startswith("A pasta de entrada não existe: ")
    file = tmp_path / "arquivo.txt"
    file.write_text("x", encoding="utf-8")
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(file),
                                                  output_dir=str(out)))
    assert (error.field, error.code) == ("input_dir", "input_not_folder")
    assert error.message.startswith("A entrada precisa ser uma pasta: ")


def test_output_inside_the_input(folders):
    source, _ = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(source / "resultado")))
    assert (error.field, error.code) == ("output_dir", "output_inside_input")
    assert "está dentro da pasta de entrada" in error.message


def test_invalid_regex(folders):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="(", input_dir=str(source),
                                                  output_dir=str(out), regex=True))
    assert (error.field, error.code) == ("term", "regex_invalid")


def test_threshold_out_of_range(folders):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), fuzzy=True,
                                                  fuzzy_threshold=150))
    assert (error.field, error.code) == ("fuzzy_threshold", "threshold_range")
    assert error.message == "--fuzzy-threshold fora da faixa permitida (0 a 100)."


@pytest.mark.parametrize(("choices", "message"), [
    (dict(exact=True, regex=True), "--exact e --regex não podem ser usados juntos."),
    (dict(quiet=True, verbose=True), "--quiet e --verbose não podem ser usados juntos."),
    (dict(ocr=True, no_ocr=True), "--ocr e --no-ocr não podem ser usados juntos."),
    (dict(fuzzy=True, exact=True), "--fuzzy e --exact não podem ser usados juntos."),
])
def test_choices_that_do_not_combine(folders, choices, message):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), **choices))
    assert (error.code, error.message) == ("options_conflict", message)


def test_workers_below_one(folders):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), workers=0))
    assert (error.field, error.code, error.message) == ("workers", "workers_range",
                                                        "--workers deve ser 1 ou mais.")


def test_log_inside_the_input_or_a_folder(folders, tmp_path):
    source, out = folders
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out),
                                                  log_file=str(source / "log.txt")))
    assert (error.field, error.code) == ("log_file", "log_inside_input")
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), log_file=str(tmp_path)))
    assert (error.field, error.code) == ("log_file", "log_is_folder")


def test_the_log_cannot_be_the_list(folders, tmp_path):
    source, out = folders
    listed = tmp_path / "lista.csv"
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), log_file=str(listed)),
                   list_path=listed)
    assert (error.field, error.code) == ("log_file", "log_is_list")
    assert error.message == "--log não pode ser a própria lista: a lista é somente leitura."


def test_warnings_come_with_an_error_found_after_reading_the_configuration(folders,
                                                                            write_config):
    source, out = folders
    write_config("[ocr]\ndpi = 5000\n")
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(source / "x")))
    assert error.code == "output_inside_input" and error.warnings


def test_no_warnings_with_an_error_in_the_choices(folders, write_config):
    """The command line prints the warnings only after the choices were accepted (0.6.0)."""
    source, out = folders
    write_config("[ocr]\ndpi = 5000\n")
    error = _error(prepare_extract, SearchRequest(term="a", input_dir=str(source),
                                                  output_dir=str(out), ocr=True, no_ocr=True))
    assert error.warnings == ()


def test_the_error_is_a_value_error_with_the_message():
    error = SearchUsageError("term", "term_empty", "O termo não pode ser vazio.")
    assert isinstance(error, ValueError) and str(error) == "O termo não pode ser vazio."


def test_default_output_is_the_current_folder(folders, monkeypatch, tmp_path):
    source, _ = folders
    elsewhere = tmp_path / "aqui"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    options = prepare_extract(SearchRequest(term="a", input_dir=str(source))).options
    assert options.output_dir == Path(elsewhere).resolve()
