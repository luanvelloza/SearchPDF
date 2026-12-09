"""scripts/audit_deps.py with a simulated pip-audit report (005, research R6).

data-model.md: Exceção de vulnerabilidade.id, .package, .reason, .review_by;
Resultado da verificação de vulnerabilidades.situação; contracts/maintenance.md.
"""

from datetime import date

import pytest

TODAY = date(2026, 12, 8)


def report(*deps):
    """pip-audit --format json: {"dependencies": [{"name", "version", "vulns": [...]}]}."""
    return {"dependencies": list(deps), "fixes": []}


def dep(name, version, *vulns):
    return {"name": name, "version": version, "vulns": list(vulns)}


def vuln(vid, fix=(), aliases=()):
    return {"id": vid, "fix_versions": list(fix), "aliases": list(aliases), "description": ""}


@pytest.fixture
def exceptions_file(tmp_path):
    def write(text):
        path = tmp_path / "audit-exceptions.toml"
        path.write_text(text, encoding="utf-8")
        return path
    return write


# -- exceptions file ------------------------------------------------------------------------
def test_reads_the_exceptions(audit_deps, exceptions_file):
    path = exceptions_file(
        '[[exception]]\nid = "GHSA-aaaa"\npackage = "Foo_Bar"\n'
        'reason = "o código afetado não é usado pelo spdf"\nreview_by = 2027-01-31\n')
    [exc] = audit_deps.load_exceptions(path)
    assert (exc.id, exc.package, exc.review_by) == ("GHSA-aaaa", "foo-bar", date(2027, 1, 31))
    assert exc.reason == "o código afetado não é usado pelo spdf"


def test_empty_or_missing_file_means_no_exceptions(audit_deps, exceptions_file, tmp_path):
    assert audit_deps.load_exceptions(exceptions_file("# nada\n")) == []
    assert audit_deps.load_exceptions(tmp_path / "nao-existe.toml") == []


@pytest.mark.parametrize("text", [
    '[[exception]]\nid = "GHSA-aaaa"\npackage = "foo"\nreview_by = 2027-01-31\n',   # no reason
    '[[exception]]\nid = "GHSA-aaaa"\npackage = "foo"\nreason = "x"\nreview_by = "logo"\n',
])
def test_invalid_exception_is_an_error(audit_deps, exceptions_file, text):
    with pytest.raises(audit_deps.AuditError, match="audit-exceptions.toml"):
        audit_deps.load_exceptions(exceptions_file(text))


# -- classification (Resultado da verificação de vulnerabilidades.situação) -----------------
def test_classification(audit_deps):
    exceptions = [
        audit_deps.VulnException("GHSA-ok", "foo", "não usado", date(2027, 1, 31)),
        audit_deps.VulnException("CVE-2026-1", "bar", "não usado", date(2026, 12, 1)),  # expired
    ]
    findings = audit_deps.classify(report(
        dep("foo", "1.0", vuln("GHSA-ok", fix=["1.1"])),
        dep("bar", "2.0", vuln("PYSEC-9", aliases=["CVE-2026-1"])),
        dep("baz", "3.0", vuln("GHSA-new", fix=["3.0.1", "3.1"])),
        dep("clean", "1.0"),
    ), exceptions, TODAY)
    by_id = {f.id: f for f in findings}
    assert by_id["GHSA-ok"].status == "aceita"
    assert by_id["PYSEC-9"].status == "bloqueia"          # the exception expired
    assert by_id["GHSA-new"].status == "bloqueia" and by_id["GHSA-new"].fix == "3.0.1"
    assert len(findings) == 3


def test_exception_for_another_package_does_not_apply(audit_deps):
    exceptions = [audit_deps.VulnException("GHSA-ok", "other", "x", date(2027, 1, 31))]
    [finding] = audit_deps.classify(report(dep("foo", "1.0", vuln("GHSA-ok"))), exceptions, TODAY)
    assert finding.status == "bloqueia" and finding.fix == "sem correção"


# -- exit codes and messages (contracts/maintenance.md) ----------------------------------------
def test_nothing_found(audit_deps, exceptions_file, capsys):
    code = audit_deps.main([], run_audit=lambda: report(dep("a", "1"), dep("b", "2")),
                           exceptions_path=exceptions_file(""), today=TODAY)
    assert code == 0
    assert "✔ Nenhuma vulnerabilidade conhecida (2 pacotes verificados)." in capsys.readouterr().out


def test_blocking_and_accepted(audit_deps, exceptions_file, capsys):
    path = exceptions_file('[[exception]]\nid = "GHSA-ok"\npackage = "foo"\nreason = "x"\n'
                           'review_by = 2027-01-31\n')
    code = audit_deps.main([], run_audit=lambda: report(
        dep("foo", "1.0", vuln("GHSA-ok")), dep("pacote", "1.2.3", vuln("GHSA-xxxx", ["1.2.4"]))),
        exceptions_path=path, today=TODAY)
    out = capsys.readouterr().out
    assert code == 1
    assert "✖ 1 vulnerabilidade sem correção ou justificativa:" in out
    assert "    pacote 1.2.3 — GHSA-xxxx — corrigida em 1.2.4" in out
    assert "ℹ 1 exceção aceita (packaging/audit-exceptions.toml), revisar até 2027-01-31." in out


def test_only_accepted(audit_deps, exceptions_file, capsys):
    path = exceptions_file('[[exception]]\nid = "GHSA-ok"\npackage = "foo"\nreason = "x"\n'
                           'review_by = 2027-01-31\n')
    code = audit_deps.main([], run_audit=lambda: report(dep("foo", "1.0", vuln("GHSA-ok"))),
                           exceptions_path=path, today=TODAY)
    assert code == 0
    assert "ℹ 1 exceção aceita" in capsys.readouterr().out


def test_tool_failure(audit_deps, exceptions_file, capsys):
    def fail():
        raise audit_deps.AuditError("pip-audit falhou: sem internet")

    code = audit_deps.main([], run_audit=fail, exceptions_path=exceptions_file(""), today=TODAY)
    assert code == 2
    assert "pip-audit falhou: sem internet" in capsys.readouterr().err
