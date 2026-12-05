"""FindOptions shares names and defaults with ExtractOptions (007 research R2)."""

from dataclasses import MISSING, fields

from spdf.shared import ExtractOptions, FindOptions


def _defaults(cls):
    out = {}
    for f in fields(cls):
        out[f.name] = f.default if f.default is not MISSING else MISSING
    return out


def test_common_fields_have_the_same_defaults():
    extract, find = _defaults(ExtractOptions), _defaults(FindOptions)
    common = set(extract) & set(find)
    assert {"target", "input_dir", "mode", "ocr", "fuzzy", "config_warnings"} <= common
    assert {name: find[name] for name in common} == {name: extract[name] for name in common}


def test_find_has_no_pdf_output_fields():
    names = {f.name for f in fields(FindOptions)}
    assert not names & {"output_dir", "started_at", "per_page", "write_report", "dry_run"}
    assert {"csv_path", "files_only"} <= names
