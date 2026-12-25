"""Fixtures for Health Risk Engine tests. Every rule here is SYNTHETIC and every report is synthetic."""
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

RISKS = "/api/v1/risks"
ADMIN = "/api/v1/admin/risk/rules"
FIXTURE = Path(__file__).resolve().parents[2] / "preventvital" / "risk" / "fixtures" / "synthetic_demo_rules.json"
DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic risk rules, not medically validated."


def synthetic_rules() -> list[dict]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def synthetic(name: str = "synthetic-demo-lipid-pattern", **changes) -> dict:
    rule = copy.deepcopy(next(r for r in synthetic_rules() if r["rule_id"] == name))
    rule.update(copy.deepcopy(changes))
    return rule


def real_like(**changes) -> dict:
    """A NON-synthetic rule shape for governance tests. Its numbers are the arbitrary synthetic ones; it exists only
    so the approval workflow can be exercised and is never shipped."""
    rule = synthetic(rule_id="test-governance-lipid-rule", synthetic=False, title="Governance test rule (test only)",
                     flag_label="Governance test pattern for follow-up")
    rule.update(copy.deepcopy(changes))
    return rule


def recent(days: int = 30) -> str:
    return (utcnow().date() - timedelta(days=days)).isoformat()


def store_rule(flask_app, rule: dict, *, status: str = "draft", **cols) -> str:
    """Insert a rule row directly (as an operator or attacker with database access could)."""
    from preventvital.clinical.service import checksum
    from preventvital.risk.config import parse_config
    from preventvital.risk.models import RiskRuleRecord
    conf = parse_config(rule)
    stored = conf.model_dump(mode="json")
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        rec = RiskRuleRecord(rule_id=conf.rule_id, version=conf.version, category=conf.category,
                             synthetic=conf.synthetic, config=stored, checksum=checksum(stored),
                             effective_date=conf.effective_date, expiry_date=conf.expiry_date, status=status, **cols)
        s.add(rec)
        s.commit()
        return rec.id


def demo_activate(flask_app, rules: list[dict] | None = None) -> None:
    from preventvital.risk import service
    ext = flask_app.extensions["preventvital"]
    for rule in rules if rules is not None else synthetic_rules():
        store_rule(flask_app, rule)
        with ext.db.session_factory() as s:
            service.demo_activate(s, ext.cfg, rule["rule_id"], rule["version"])
            s.commit()


def submit_and_approve(flask_app, new_api, rule: dict) -> None:  # noqa: F811
    tag = f"{rule['rule_id']}-{rule['version']}"
    admin = staff(flask_app, new_api, "admin", f"admin-{tag}@example.test")
    assert admin.post(ADMIN, rule).status_code == 201
    doc = staff(flask_app, new_api, "clinician", f"doc-{tag}@example.test")
    resp = doc.post(f"{ADMIN}/{rule['rule_id']}/versions/{rule['version']}/review",
                    {"decision": "approved", "approver_name": "Synthetic Reviewer (test fixture)", "attestation": True})
    assert resp.status_code == 200, resp.get_json()


def set_production(flask_app, monkeypatch):
    monkeypatch.setitem(flask_app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    from tests.assurance.helpers import pass_all_gates
    pass_all_gates(flask_app, "health_risk_rules")          # SYNTHETIC: the outer lock is open, so the test meets the check inside


def by_rule(body: dict) -> dict:
    return {r["rule_id"]: r for c in body["categories"] for r in c["rules"]}


@pytest.fixture()
def patient(api):  # noqa: F811
    consented(api)
    return api
