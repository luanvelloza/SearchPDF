"""The rules of the MSIX manifest (014, contracts/pacote-e-publicacao.md §3)."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "packaging" / "msix" / "AppxManifest.xml"
IMAGES = ROOT / "packaging" / "icon" / "msix"
NS = {"m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
      "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
      "uap5": "http://schemas.microsoft.com/appx/manifest/uap/windows10/5",
      "desktop4": "http://schemas.microsoft.com/appx/manifest/desktop/windows10/4",
      "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"}
DESKTOP4 = "{" + NS["desktop4"] + "}"


def _root():
    return ET.parse(MANIFEST).getroot()


def test_one_application_the_window():
    apps = _root().findall("m:Applications/m:Application", NS)
    assert len(apps) == 1
    app = apps[0]
    assert (app.get("Id"), app.get("Executable"), app.get("EntryPoint")) == (
        "SearchPDF", "spdf-gui.exe", "Windows.FullTrustApplication")
    assert app.get(DESKTOP4 + "SupportsMultipleInstances") == "true"  # needed by the alias


def test_the_spdf_command_is_a_console_alias():
    extensions = _root().findall(".//uap5:Extension", NS)
    assert [e.get("Category") for e in extensions] == ["windows.appExecutionAlias"]
    alias = extensions[0]
    assert alias.get("Executable") == "spdf.exe"
    execution = alias.find("uap5:AppExecutionAlias", NS)
    assert execution.get(DESKTOP4 + "Subsystem") == "console"
    assert [a.get("Alias") for a in execution.findall("uap5:ExecutionAlias", NS)] == ["spdf.exe"]


def test_only_run_full_trust():
    capabilities = list(_root().find("m:Capabilities", NS))
    assert [(c.tag.split("}")[0] + "}", c.get("Name")) for c in capabilities] == [
        ("{" + NS["rescap"] + "}", "runFullTrust")]


def test_portuguese_only():
    assert [r.get("Language") for r in _root().findall("m:Resources/m:Resource", NS)] == ["pt-BR"]


def test_identity_and_version_are_filled_by_the_script():
    identity = _root().find("m:Identity", NS)
    assert (identity.get("Name"), identity.get("Publisher"), identity.get("Version")) == (
        "@NAME@", "@PUBLISHER@", "@VERSION@")
    assert identity.get("ProcessorArchitecture") == "x64"
    text = MANIFEST.read_text(encoding="utf-8")
    assert set(re.findall(r"@[A-Z_]+@", text)) == {
        "@NAME@", "@PUBLISHER@", "@VERSION@", "@DISPLAY_NAME@", "@PUBLISHER_DISPLAY_NAME@"}


def test_every_image_exists():
    images = set(re.findall(r'Assets\\(\w+)\.png', MANIFEST.read_text(encoding="utf-8")))
    assert images >= {"StoreLogo", "Square150x150Logo", "Square44x44Logo", "Wide310x150Logo",
                      "SmallTile", "LargeTile"}
    for name in images:
        scales = {p.name for p in IMAGES.glob(f"{name}.scale-*.png")}
        assert {f"{name}.scale-{s}.png" for s in (100, 125, 150, 200, 400)} <= scales, name
