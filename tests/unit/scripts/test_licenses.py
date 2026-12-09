"""scripts/licenses.py with fake distributions (005, research R7, contracts/maintenance.md).

data-model.md: Item da lista de licenças.licença, .relação, .situação.
"""

import pytest

APACHE = "License :: OSI Approved :: Apache Software License"


@pytest.fixture
def dist(licenses):
    def make(name, version="1.0", *, expression=None, classifiers=(), license_field=None,
             requires=(), extras=()):
        return licenses.Dist(name=name, version=version, license_expression=expression,
                             classifiers=tuple(classifiers), license_field=license_field,
                             requires=tuple(requires), extras=tuple(extras))
    return make


@pytest.fixture
def environment(dist):
    """spdf with a direct dependency, an extra, an indirect one and dev tools beside them."""
    return [
        dist("spdf", "0.9.0", expression="MIT",
             requires=["rich>=15,<16", 'winrt-runtime>=4; extra == "windows-ocr"',
                       'spdf[windows-ocr]; extra == "ocr"'],
             extras=["windows-ocr", "ocr"]),
        dist("rich", "15.0.0", expression="MIT", requires=["pygments>=2"]),
        dist("pygments", "2.19", classifiers=["License :: OSI Approved :: BSD License"]),
        dist("winrt-runtime", "4.2.1", expression="MIT"),
        dist("pytest", "9.2.0", expression="MIT", requires=["pluggy"]),
        dist("pluggy", "1.6", expression="MIT"),
    ]


# -- where the license comes from, in order (Item da lista de licenças.licença) ---------------
def test_license_expression_comes_first(licenses, dist):
    d = dist("a", expression="MIT", classifiers=[APACHE])
    assert licenses.license_of(d, {}) == ("MIT", "License-Expression")


def test_then_the_classifiers(licenses, dist):
    d = dist("a", classifiers=["Programming Language :: Python", APACHE])
    assert licenses.license_of(d, {"a": "MIT"}) == ("Apache-2.0", "classificador")


def test_then_the_overrides_file(licenses, dist):
    d = dist("Some_Pkg", license_field="see LICENSE file")
    assert licenses.license_of(d, {"some-pkg": "BSD-3-Clause"}) == (
        "BSD-3-Clause", "license-overrides.toml")


def test_without_any_source_it_is_unknown(licenses, dist):
    assert licenses.license_of(dist("a"), {}) == (None, "")


# -- direct x indirect (Item da lista de licenças.relação) -------------------------------------
def test_relation_follows_spdf_requirements_and_leaves_tools_out(licenses, environment):
    items = licenses.program_items(environment, {})
    relations = {item.name: item.relation for item in items}
    assert relations == {"rich": "direta", "winrt-runtime": "direta", "pygments": "indireta"}


# -- status (Item da lista de licenças.situação) ----------------------------------------------
@pytest.mark.parametrize(("expression", "relation", "expected"), [
    ("MIT", "direta", "permitida"),
    ("Apache-2.0", "indireta", "permitida"),
    ("MIT OR Apache-2.0", "direta", "permitida"),
    ("MPL-2.0", "indireta", "permitida-indireta"),
    ("MPL-2.0", "direta", "proibida"),
    ("GPL-3.0-only", "indireta", "proibida"),
    ("AGPL-3.0-or-later", "direta", "proibida"),
    ("MIT OR GPL-3.0-only", "direta", "permitida"),
    ("MIT AND GPL-3.0-only", "direta", "proibida"),
    ("(MIT OR Apache-2.0) AND BSD-3-Clause", "direta", "permitida"),
    ("Apache-2.0 WITH LLVM-exception", "direta", "permitida"),
    ("LicenseRef-Proprietary", "direta", "desconhecida"),
    (None, "direta", "desconhecida"),
])
def test_status_of_the_program_dependencies(licenses, expression, relation, expected):
    assert licenses.program_status(expression, relation) == expected


# -- --check and --output ------------------------------------------------------------------
def test_check_passes_with_compatible_licenses(licenses, environment, tmp_path, capsys):
    out = tmp_path / "THIRD_PARTY_LICENSES.md"
    code = licenses.main(["--check", "--output", str(out)], dists=environment, overrides={})
    assert code == 0, capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert "| rich | 15.0.0 | MIT | direta |" in text
    assert "| pygments | 2.19 | BSD | indireta |" in text
    assert "pytest" not in text and "pluggy" not in text   # tools are not distributed


def test_check_fails_with_a_forbidden_or_unknown_license(licenses, environment, dist, capsys):
    environment[1] = dist("rich", "15.0.0", expression="GPL-3.0-only", requires=["pygments"])
    environment[2] = dist("pygments", "2.19")
    assert licenses.main(["--check"], dists=environment, overrides={}) == 1
    out = capsys.readouterr().out
    assert "rich 15.0.0: GPL-3.0-only (proibida)" in out
    assert "pygments 2.19: sem licença identificada (desconhecida)" in out


def test_plain_text_list_for_the_package(licenses, environment, tmp_path):
    out = tmp_path / "LICENCAS.txt"
    assert licenses.main(["--output", str(out)], dists=environment, overrides={}) == 0
    text = out.read_text(encoding="utf-8")
    assert "rich 15.0.0 · MIT · direta" in text and "|" not in text


# -- --tools (constitution 2.3.0: weak copyleft accepted in tools only) -------------------
@pytest.mark.parametrize(("expression", "expected"), [
    ("MIT", 0), ("LGPL-3.0-or-later", 0), ("MPL-2.0", 0), ("GPL-2.0-only", 1),
    ("AGPL-3.0-only", 1), (None, 1),
])
def test_tools_mode(licenses, environment, dist, expression, expected, capsys):
    environment[4] = dist("pytest", "9.2.0", expression=expression, requires=["pluggy"])
    assert licenses.main(["--tools"], dists=environment, overrides={}) == expected
    out = capsys.readouterr().out
    assert "pytest" in out and "rich" not in out   # only the tools are checked
