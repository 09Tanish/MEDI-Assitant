"""Research admin overview (Phase 12, §19): admin-only, read-only, committed evidence reported as it is."""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from pathlib import Path

from tests.assurance.conftest import ADMIN, PASSWORD, make_admin
from tests.interpretation.conftest import staff

ROOT = Path(__file__).resolve().parents[2]
URL = f"{ADMIN}/research-overview"


def test_research_overview_is_admin_only(app, api, new_api):
    assert api.get(URL).status_code == 401
    api.register()
    assert api.get(URL).status_code == 403
    doc = staff(app, new_api, "clinician", "doc-ro@example.test")
    assert doc.get(URL).status_code == 403
    make_admin(app, "admin-ro@example.test")
    adm = new_api()
    assert adm.post("/api/v1/auth/login", {"email": "admin-ro@example.test", "password": PASSWORD}).status_code == 200
    d = adm.get(URL).get_json()
    assert d["security"]["status"] in ("recorded", "not_available")
    paths = {f["path"] for f in d["evidence"]["files"]}
    assert "docs/evaluation/emergency_independent_v1_baseline.json" in paths
    assert "not necessarily the date the measurement was run" in d["evidence"]["note"]


def test_missing_evidence_is_reported_not_estimated(monkeypatch, tmp_path):
    from preventvital.assurance import dashboard
    monkeypatch.setattr(dashboard, "EVAL_DIR", tmp_path / "evaluation")
    d = dashboard.research_overview()
    assert d["security"] == {"status": "not_available"}
    assert d["evidence"]["files"] == []


def test_security_summary_counts_unique_advisories(monkeypatch, tmp_path):
    from preventvital.assurance import dashboard
    (tmp_path / "evaluation").mkdir()
    (tmp_path / "security").mkdir()
    (tmp_path / "security" / "scan_results_2026-01-01.json").write_text(json.dumps({
        "scanned_at": "2026-01-01", "status": "synthetic",
        "pip_audit": {"vulnerabilities": [{"package": "a", "id": "X-1"}, {"package": "a", "id": "X-1"},
                                          {"package": "b", "id": "X-2"}]},
        "bandit": {"high": 0, "medium": 1, "low": 3, "medium_findings": [{"file": "f.py", "line": 1, "test": "B1",
                                                                          "text": "t"}]}}))
    monkeypatch.setattr(dashboard, "EVAL_DIR", tmp_path / "evaluation")
    s = dashboard.research_overview()["security"]
    assert s["dependency_advisories"] == 2 and s["affected_packages"] == ["a", "b"]
    assert s["static_analysis"] == {"high": 0, "medium": 1, "low": 3}
    assert s["medium_findings"][0]["file"] == "f.py"


def test_committed_evidence_index_matches_the_files():
    r = subprocess.run([sys.executable, "tools/build_evidence_index.py", "--check"], cwd=ROOT,  # nosec B603
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
