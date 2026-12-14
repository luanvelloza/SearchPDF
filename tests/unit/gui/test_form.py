"""The screen form becomes the right SearchRequest (013 data-model SearchForm, research R6)."""

import pytest

from spdf.gui.form import FormDefaults, form_to_request
from spdf.gui.records import Records
from spdf.gui.store import WindowStore
from spdf.search import SearchUsageError

DEFAULTS = FormDefaults(ocr=False, ocr_engine="windows", ocr_rotate="auto", fuzzy=False,
                        fuzzy_threshold=85, log_completo=False)


def _form(**changes):
    form = {"term": " Maria José ", "input_dir": " D:\\RH ", "output_dir": "C:\\Saida",
            "mode": "normalized", "ocr": False, "fuzzy": False, "fuzzy_threshold": 85,
            "recursive": True, "download_cloud": True, "include": "", "exclude": "",
            "ocr_engine": "windows", "ocr_rotate": "auto", "write_report": True,
            "per_page": False}
    form.update(changes)
    return form


def test_plain_form():
    request = form_to_request(_form(), DEFAULTS)
    assert request.term == "Maria José"
    assert request.input_dir == "D:\\RH" and request.output_dir == "C:\\Saida"
    assert request.mode.name == "NORMALIZED"
    assert (request.exact, request.regex) == (False, False)
    assert request.recursive and request.write_report and not request.per_page
    assert request.skip_cloud is False
    assert request.include == () and request.exclude == ()
    assert request.workers is None and request.log_file is None
    assert (request.quiet, request.verbose, request.dry_run) == (False, False, False)


@pytest.mark.parametrize("mode, exact, regex", [("normalized", False, False),
                                                ("exact", True, False), ("regex", False, True)])
def test_how_to_compare(mode, exact, regex):
    request = form_to_request(_form(mode=mode), DEFAULTS)
    assert (request.exact, request.regex) == (exact, regex)


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        form_to_request(_form(mode="tolerante"), DEFAULTS)


# -- OCR: the switch always sends a value -----------------------------------------------
def test_ocr_on_and_off():
    on = form_to_request(_form(ocr=True), DEFAULTS)
    assert (on.ocr, on.no_ocr) == (True, False)
    off = form_to_request(_form(ocr=False), DEFAULTS)
    assert (off.ocr, off.no_ocr) == (False, True)


def test_ocr_options_equal_to_the_preferences_go_as_none():
    request = form_to_request(_form(ocr=True), DEFAULTS)
    assert request.ocr_engine is None and request.ocr_rotate is None
    changed = form_to_request(_form(ocr=True, ocr_engine="rapidocr", ocr_rotate="cw"), DEFAULTS)
    assert changed.ocr_engine == "rapidocr" and changed.ocr_rotate == "cw"


def test_ocr_options_are_dropped_with_ocr_off():
    request = form_to_request(_form(ocr=False, ocr_engine="rapidocr", ocr_rotate="cw"), DEFAULTS)
    assert request.ocr_engine is None and request.ocr_rotate is None


# -- fuzzy search -----------------------------------------------------------------------
def test_fuzzy_equal_to_the_preferences_goes_as_none():
    request = form_to_request(_form(fuzzy=False), DEFAULTS)
    assert (request.fuzzy, request.no_fuzzy, request.fuzzy_threshold) == (False, False, None)
    request = form_to_request(_form(fuzzy=True), DEFAULTS.replace(fuzzy=True))
    assert (request.fuzzy, request.no_fuzzy, request.fuzzy_threshold) == (False, False, None)


def test_fuzzy_turned_on_and_off():
    request = form_to_request(_form(fuzzy=True), DEFAULTS)
    assert (request.fuzzy, request.no_fuzzy) == (True, False)
    request = form_to_request(_form(fuzzy=False), DEFAULTS.replace(fuzzy=True))
    assert (request.fuzzy, request.no_fuzzy) == (False, True)


def test_threshold():
    request = form_to_request(_form(fuzzy=True, fuzzy_threshold="90"), DEFAULTS)
    assert request.fuzzy and request.fuzzy_threshold == 90
    # a threshold other than the preference turns the fuzzy search on explicitly
    request = form_to_request(_form(fuzzy=True, fuzzy_threshold=70), DEFAULTS.replace(fuzzy=True))
    assert request.fuzzy and request.fuzzy_threshold == 70
    request = form_to_request(_form(fuzzy=False, fuzzy_threshold=70), DEFAULTS)
    assert request.fuzzy_threshold is None


def test_threshold_not_a_number():
    with pytest.raises(SearchUsageError) as info:
        form_to_request(_form(fuzzy=True, fuzzy_threshold="noventa"), DEFAULTS)
    assert (info.value.field, info.value.code) == ("fuzzy_threshold", "threshold_range")


def test_fuzzy_is_ignored_outside_the_normalized_mode():
    request = form_to_request(_form(mode="exact", fuzzy=True, fuzzy_threshold=70), DEFAULTS)
    assert (request.fuzzy, request.no_fuzzy, request.fuzzy_threshold) == (False, False, None)


# -- folders, filters, cloud, report ----------------------------------------------------
def test_filters_and_switches():
    request = form_to_request(_form(include="2024\\*; *folha*\n", exclude=" antigos\\* ",
                                    recursive=False, download_cloud=False, write_report=False,
                                    per_page=True), DEFAULTS)
    assert request.include == ("2024\\*", "*folha*") and request.exclude == ("antigos\\*",)
    assert not request.recursive and request.skip_cloud and not request.write_report
    assert request.per_page


@pytest.mark.parametrize("field, code", [("input_dir", "input_empty"),
                                         ("output_dir", "output_empty")])
def test_empty_folders(field, code):
    with pytest.raises(SearchUsageError) as info:
        form_to_request(_form(**{field: "  "}), DEFAULTS)
    assert (info.value.field, info.value.code) == (field, code)


def test_review_has_no_output_folder():
    request = form_to_request(_form(output_dir=""), DEFAULTS, need_output=False)
    assert request.output_dir is None


# -- workers and log --------------------------------------------------------------------
def test_workers_and_log_never_come_from_the_form(tmp_path):
    form = _form(workers=3, log_file="C:\\x.txt")
    assert form_to_request(form, DEFAULTS).workers is None
    assert form_to_request(form, DEFAULTS).log_file is None
    records = Records(WindowStore(tmp_path / "janela"))
    request = form_to_request(form, DEFAULTS.replace(log_completo=True), records)
    assert request.log_file is not None
    assert request.log_file.startswith(str(tmp_path / "janela" / "logs" / "log-"))


def test_log_only_when_asked(tmp_path):
    records = Records(WindowStore(tmp_path / "janela"))
    assert form_to_request(_form(), DEFAULTS, records).log_file is None
    assert not (tmp_path / "janela").exists()
