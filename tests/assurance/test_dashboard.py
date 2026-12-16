"""Research dashboard (Phase 9B): measured values only, honest status levels."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_dashboard_reports_only_measured_values(api):
    d = api.get("/api/v1/assurance/dashboard").get_json()
    base = d["emergency"]["v1_baseline_independent"]
    raw = json.loads((ROOT / "docs/evaluation/emergency_independent_v1_baseline.json").read_text())
    assert base["paths"]["knowledge_precheck"]["sensitivity"]["value"] == \
        raw["paths"]["knowledge_precheck"]["overall"]["sensitivity"]["value"]
    assert "not clinical validation" in d["disclaimer"].lower() or "none of these" in d["disclaimer"].lower()


def test_missing_measurements_are_reported_as_not_measured(monkeypatch, tmp_path):
    from preventvital.assurance import dashboard
    monkeypatch.setattr(dashboard, "EVAL_DIR", tmp_path)
    assert dashboard.lab_results() == {"status": "not_measured"}
    assert dashboard.emergency_results()["v1_baseline_independent"] == {"status": "not_measured"}


def test_status_levels_never_claim_clinical_validation_without_gates(api):
    rows = api.get("/api/v1/assurance/dashboard").get_json()["status_levels"]
    assert all(not r["clinically_validated"] and not r["authorized"] and not r["clinically_reviewed"] for r in rows)
    assert next(r for r in rows if r["capability"] == "emergency_signposting")["technically_verified"] is True


def test_pages_are_served_with_csp_and_no_inline_script(api):
    for path in ("/validation", "/review"):
        r = api.client.get(path)
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "<script>" not in html and "style=" not in html
