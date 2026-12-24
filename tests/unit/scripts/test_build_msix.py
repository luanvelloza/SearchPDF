"""scripts/build_msix.py without building anything (014, contracts/pacote-e-publicacao.md §1)."""

import hashlib
import io
import re
import zipfile

import pytest

GOOD = ("Luan.SearchPDF", "CN=1234ABCD-0000-0000-0000-000000000000", "Luan Velloza")


def _identity(build_msix, values=GOOD):
    return build_msix.Identity(*values)


@pytest.mark.parametrize("version, expected", [("1.0.0", "1.0.0.0"), ("0.11.0", "0.11.0.0"),
                                               ("12.3.45", "12.3.45.0")])
def test_the_fourth_number_is_zero(build_msix, version, expected):
    assert build_msix.package_version(version) == expected


@pytest.mark.parametrize("version", ["1.0", "1.0.0-dev", "1.0.0.1", "v1.0.0"])
def test_other_versions_are_refused(build_msix, version):
    with pytest.raises(build_msix.BuildError):
        build_msix.package_version(version)


def test_a_release_on_its_tag_can_go_to_the_store(build_msix):
    assert build_msix.store_problems("1.0.0", _identity(build_msix), True, ["v1.0.0"]) == []


@pytest.mark.parametrize("version, clean, tags, problem", [
    ("1.0.0", False, ["v1.0.0"], "mudanças não salvas"),
    ("1.0.0", True, [], "não tem a tag v1.0.0"),
    ("1.0.0", True, ["v0.11.0"], "não tem a tag v1.0.0"),
    ("0.11.0", True, ["v0.11.0"], "primeira é 1.0.0"),
])
def test_the_store_refuses(build_msix, version, clean, tags, problem):
    problems = build_msix.store_problems(version, _identity(build_msix), clean, tags)
    assert len(problems) == 1 and problem in problems[0]


@pytest.mark.parametrize("values, problem", [
    (("", "", ""), "ainda não foi preenchido"),
    (("Luan.SearchPDF", "", "Luan Velloza"), "ainda não foi preenchido"),
    (("SearchPDF.Teste", "CN=SearchPDF Teste", "Luan Velloza"), "identidade de teste"),
])
def test_the_store_refuses_the_identity(build_msix, values, problem):
    problems = build_msix.store_problems("1.0.0", _identity(build_msix, values), True, ["v1.0.0"])
    assert len(problems) == 1 and problem in problems[0]


def test_the_identity_file_has_the_partner_center_identity(build_msix):
    """Filled from Product identity after the name was reserved (014 T064)."""
    identity = build_msix.read_identity()
    assert identity.name.endswith(".SearchPDF")
    assert re.fullmatch(r"CN=[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}", identity.publisher)
    assert identity.publisher_display_name == "Luan Velloza"
    assert build_msix.store_problems("1.0.0", identity, True, ["v1.0.0"]) == []


def test_the_identity_is_read_as_written(build_msix, tmp_path):
    path = tmp_path / "identity.toml"
    path.write_text('name = " Luan.SearchPDF "\npublisher = "CN=ABC"\n'
                    'publisher_display_name = "Luan Velloza"\n', encoding="utf-8")
    assert build_msix.read_identity(path) == build_msix.Identity("Luan.SearchPDF", "CN=ABC",
                                                                 "Luan Velloza")


def test_the_manifest_is_filled(build_msix):
    template = (build_msix.MSIX / "AppxManifest.xml").read_text(encoding="utf-8")
    filled = build_msix.fill_manifest(template, build_msix.TEST_IDENTITY, "0.11.0")
    assert not re.search(r"@[A-Z_]+@", filled)
    assert 'Name="SearchPDF.Teste" Publisher="CN=SearchPDF Teste" Version="0.11.0.0"' in filled
    assert "<DisplayName>SearchPDF (teste)</DisplayName>" in filled
    store = build_msix.fill_manifest(template, _identity(build_msix), "1.0.0")
    assert "<DisplayName>SearchPDF</DisplayName>" in store and 'Version="1.0.0.0"' in store


def test_the_store_refuses_another_version_before_anything(build_msix, monkeypatch):
    monkeypatch.setattr(build_msix, "fetch_tools", lambda: pytest.fail("baixou as ferramentas"))
    with pytest.raises(build_msix.BuildError, match="só para o pacote de teste"):
        build_msix.build(True, "1.0.1", None)


def test_the_store_checks_before_downloading(build_msix, monkeypatch):
    monkeypatch.setattr(build_msix, "git_state", lambda: (False, []))
    monkeypatch.setattr(build_msix, "fetch_tools", lambda: pytest.fail("baixou as ferramentas"))
    with pytest.raises(build_msix.BuildError, match="mudanças não salvas.*não tem a tag"):
        build_msix.build(True, None, None)


# -- the tools ---------------------------------------------------------------------------------
def _nupkg(build_msix):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name in ("makeappx.exe", "makepri.exe"):
            archive.writestr(f"{build_msix.TOOLS_BIN}/{name}", b"MZ")
        archive.writestr("lib/outro.txt", b"x")
    return data.getvalue()


def test_a_wrong_sha256_stops_before_extracting(build_msix, tmp_path):
    def download(url, target):
        assert url == build_msix.TOOLS_URL
        target.write_bytes(_nupkg(build_msix))

    with pytest.raises(build_msix.BuildError, match="SHA-256 inesperado"):
        build_msix.fetch_tools(tmp_path, download)
    assert not (tmp_path / build_msix.TOOLS_VERSION).exists()
    assert list(tmp_path.glob("*.nupkg")) == []  # downloaded again next time


def test_the_right_sha256_extracts_only_the_tools(build_msix, tmp_path, monkeypatch):
    data = _nupkg(build_msix)
    monkeypatch.setattr(build_msix, "TOOLS_SHA256", hashlib.sha256(data).hexdigest())
    calls = []

    def download(url, target):
        calls.append(url)
        target.write_bytes(data)

    tools = build_msix.fetch_tools(tmp_path, download)
    assert sorted(p.name for p in tools.iterdir()) == ["makeappx.exe", "makepri.exe"]
    assert not (tmp_path / build_msix.TOOLS_VERSION / "lib").exists()
    assert build_msix.fetch_tools(tmp_path, download) == tools and len(calls) == 1
