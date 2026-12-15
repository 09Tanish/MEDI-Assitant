"""Vital Score operator commands. The demonstration path never works in production and never approves."""
from __future__ import annotations

import json

from tests.score.conftest import (FIXTURE, SCORE, confirm_report, real_like, recent, set_production,
                                  submit_and_approve)


def test_import_list_demo_activate_and_readiness(app, patient):
    runner = app.test_cli_runner()
    out = runner.invoke(args=["preventvital", "score", "import", str(FIXTURE)])
    assert out.exit_code == 0 and "draft  synthetic-demo-vital-score v1" in out.output
    assert "draft SYNTHETIC" in runner.invoke(args=["preventvital", "score", "list"]).output
    assert "scoring_configuration_unavailable" in runner.invoke(args=["preventvital", "score", "readiness"]).output
    out = runner.invoke(args=["preventvital", "score", "demo-activate", "synthetic-demo-vital-score", "1"])
    assert out.exit_code == 0, out.output
    out = runner.invoke(args=["preventvital", "score", "readiness"])
    assert "available (demonstration)" in out.output and "DEMONSTRATION ONLY" in out.output
    confirm_report(patient, sample_date=recent())
    assert patient.get(SCORE).get_json()["demonstration"] is True
    out = runner.invoke(args=["preventvital", "score", "demo-deactivate", "synthetic-demo-vital-score", "1"])
    assert out.exit_code == 0
    assert patient.get(SCORE).get_json()["status"] == "scoring_configuration_unavailable"


def test_demo_activate_refused_in_production(app, monkeypatch):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["preventvital", "score", "import", str(FIXTURE)]).exit_code == 0
    set_production(app, monkeypatch)
    out = runner.invoke(args=["preventvital", "score", "demo-activate", "synthetic-demo-vital-score", "1"])
    assert out.exit_code != 0 and "demo_forbidden_in_production" in out.output


def test_cli_import_rejects_approval_fields_and_synthetic_in_production(app, monkeypatch, tmp_path):
    runner = app.test_cli_runner()
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**real_like(), "approver_name": "Dr Fake"}))
    out = runner.invoke(args=["preventvital", "score", "import", str(bad)])
    assert out.exit_code != 0 and "invalid_configuration" in out.output
    set_production(app, monkeypatch)
    out = runner.invoke(args=["preventvital", "score", "import", str(FIXTURE)])
    assert out.exit_code != 0 and "synthetic_rejected" in out.output


def test_approved_configuration_takes_precedence_over_demo(app, new_api, patient):
    runner = app.test_cli_runner()
    runner.invoke(args=["preventvital", "score", "import", str(FIXTURE)])
    runner.invoke(args=["preventvital", "score", "demo-activate", "synthetic-demo-vital-score", "1"])
    submit_and_approve(app, new_api, real_like())
    confirm_report(patient, sample_date=recent())
    body = patient.get(SCORE).get_json()
    assert body["demonstration"] is False and body["formula"]["formula_id"] == "test-governance-formula"
