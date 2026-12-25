"""Fixtures for Vital Score tests. Every configuration here is SYNTHETIC and every report is synthetic."""
from __future__ import annotations

import copy
import json
from datetime import timedelta
from pathlib import Path

import pytest

from preventvital.core.db import utcnow
from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_admin, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import confirm_report, staff  # noqa: F401
from tests.labs.conftest import consented, sample, upload  # noqa: F401

SCORE = "/api/v1/vital-score"
ADMIN = "/api/v1/admin/score/configs"
FIXTURE = Path(__file__).resolve().parents[2] / "preventvital" / "score" / "fixtures" / "synthetic_demo_config.json"
DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic score, not medically validated."


def synthetic(**changes) -> dict:
    cfg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cfg.update(copy.deepcopy(changes))
    return cfg


def real_like(**changes) -> dict:
    """A NON-synthetic configuration shape for governance tests. Its numbers are the arbitrary synthetic ones;
    it exists only so the approval workflow can be exercised and is never shipped."""
    cfg = synthetic(formula_id="test-governance-formula", synthetic=False,
                    title="Governance test formula (arbitrary numbers, test only)")
    cfg.update(copy.deepcopy(changes))
    return cfg


def recent(days: int = 30) -> str:
    return (utcnow().date() - timedelta(days=days)).isoformat()


def store_config(flask_app, config: dict, *, status: str = "draft", **cols):
    """Insert a configuration row directly (as an operator or attacker with database access could)."""
    from preventvital.clinical.service import checksum
    from preventvital.score.config import parse_config
    from preventvital.score.models import ScoringConfigRecord
    stored = parse_config(config).model_dump(mode="json")
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        rec = ScoringConfigRecord(formula_id=stored["formula_id"], version=stored["version"],
                                  synthetic=stored["synthetic"], config=stored, checksum=checksum(stored),
                                  effective_date=parse_config(config).effective_date,
                                  expiry_date=parse_config(config).expiry_date, status=status, **cols)
        s.add(rec)
        s.commit()
        return rec.id


def demo_activate(flask_app, config: dict | None = None) -> None:
    from preventvital.score import service
    config = config or synthetic()
    store_config(flask_app, config)
    ext = flask_app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        service.demo_activate(s, ext.cfg, config["formula_id"], config["version"])
        s.commit()


def submit_and_approve(flask_app, new_api, config: dict) -> None:  # noqa: F811
    tag = f"{config['formula_id']}-{config['version']}"
    admin = staff(flask_app, new_api, "admin", f"admin-{tag}@example.test")
    assert admin.post(ADMIN, config).status_code == 201
    doc = staff(flask_app, new_api, "clinician", f"doc-{tag}@example.test")
    resp = doc.post(f"{ADMIN}/{config['formula_id']}/versions/{config['version']}/review",
                    {"decision": "approved", "approver_name": "Synthetic Reviewer (test fixture)",
                     "attestation": True})
    assert resp.status_code == 200, resp.get_json()


@pytest.fixture()
def patient(api):  # noqa: F811
    consented(api)
    return api


def set_production(flask_app, monkeypatch):
    monkeypatch.setitem(flask_app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    from tests.assurance.helpers import pass_all_gates
    pass_all_gates(flask_app, "vital_score")          # SYNTHETIC: the outer lock is open, so the test meets the check inside
