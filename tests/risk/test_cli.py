"""Health risk operator commands. Demonstration never works in production; there is no approval command."""

from __future__ import annotations

from tests.risk.conftest import FIXTURE, RISKS, by_rule, confirm_report, recent, set_production


def test_import_demo_activate_readiness(app, patient):
    runner = app.test_cli_runner()
    out = runner.invoke(args=["preventvital", "risk", "import", str(FIXTURE)])
    assert out.exit_code == 0 and out.output.count("draft  synthetic-demo-") == 4
    assert "SYNTHETIC" in runner.invoke(args=["preventvital", "risk", "list"]).output
    for rid in ("synthetic-demo-lipid-pattern", "synthetic-demo-hdl-pattern"):
        assert runner.invoke(args=["preventvital", "risk", "demo-activate", rid, "1"]).exit_code == 0
    out = runner.invoke(args=["preventvital", "risk", "readiness"])
    assert "available (demonstration)" in out.output and "DEMONSTRATION ONLY" in out.output
    confirm_report(patient, sample_date=recent())
    assert set(by_rule(patient.get(RISKS).get_json())) == {"synthetic-demo-lipid-pattern", "synthetic-demo-hdl-pattern"}
    assert (
        runner.invoke(args=["preventvital", "risk", "demo-deactivate", "synthetic-demo-hdl-pattern", "1"]).exit_code
        == 0
    )
    assert set(by_rule(patient.get(RISKS).get_json())) == {"synthetic-demo-lipid-pattern"}


def test_demo_refused_in_production(app, monkeypatch):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["preventvital", "risk", "import", str(FIXTURE)]).exit_code == 0
    set_production(app, monkeypatch)
    out = runner.invoke(args=["preventvital", "risk", "demo-activate", "synthetic-demo-lipid-pattern", "1"])
    assert out.exit_code != 0 and "demo_forbidden_in_production" in out.output
    out = runner.invoke(args=["preventvital", "risk", "import", str(FIXTURE)])
    assert out.exit_code != 0 and "synthetic_rejected" in out.output
