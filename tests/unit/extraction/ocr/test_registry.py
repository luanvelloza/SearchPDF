import pytest

from spdf.extraction.ocr import registry
from tests.fake_ocr import FakeEngine, FakeEntryPoint


class OldEngine(FakeEngine):
    api_version = 99


def _install(monkeypatch, *eps):
    monkeypatch.setattr(registry, "discover_engines", lambda: {ep.name: ep for ep in eps})


def test_statuses_list_default_first_and_mark_it(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("zeta", FakeEngine), FakeEntryPoint("windows", FakeEngine))
    statuses = registry.engine_statuses()
    assert [s.name for s in statuses] == ["windows", "zeta"]
    assert statuses[0].is_default and not statuses[1].is_default
    assert all(s.ready and s.api_version == 1 for s in statuses)


def test_unknown_engine_lists_available(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("windows", FakeEngine), FakeEntryPoint("rapidocr", FakeEngine))
    with pytest.raises(ValueError, match=r"desconhecido: xyz\. Disponíveis: windows, rapidocr"):
        registry.load_engine("xyz")


def test_incompatible_api_version(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("velho", OldEngine))
    with pytest.raises(ValueError, match=r"outra versão do spdf \(API 99; esperado 1\)"):
        registry.load_engine("velho")
    [status] = registry.engine_statuses()
    assert not status.ready and "outra versão" in status.reason


def test_broken_engine_does_not_crash(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("quebrado", error=ImportError("modulo ausente")),
             FakeEntryPoint("windows", FakeEngine))
    statuses = {s.name: s for s in registry.engine_statuses()}
    assert not statuses["quebrado"].ready and "modulo ausente" in statuses["quebrado"].reason
    assert statuses["windows"].ready


def test_not_ready_engine_reports_reason(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("windows", lambda: FakeEngine(ready=False)))
    [status] = registry.engine_statuses()
    assert not status.ready and "motivo de teste" in status.reason


def test_third_party_engine_is_discovered(monkeypatch):
    _install(monkeypatch, FakeEntryPoint("windows", FakeEngine), FakeEntryPoint("terceiro", FakeEngine))
    assert "terceiro" in {s.name for s in registry.engine_statuses()}
    assert isinstance(registry.load_engine("terceiro"), FakeEngine)


def test_real_entry_points_include_builtins():
    assert {"windows", "rapidocr"} <= set(registry.discover_engines())
