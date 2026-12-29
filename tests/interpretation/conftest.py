"""Fixtures for interpretation tests. Every report is synthetic (tools/lab_samples.py); no real patient data."""
from __future__ import annotations

import copy
import pytest

from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_admin, make_app, new_api  # noqa: F401
from tests.labs.conftest import consented, sample, upload, verify_unsure  # noqa: F401

LABS = "/api/v1/labs"
ADMIN = "/api/v1/admin/clinical/rules"

# A SYNTHETIC rule used only to exercise the framework. The numbers are arbitrary test values,
# deliberately not clinical: they must never be read as real thresholds.
SYNTHETIC_CRITICAL = {
    "rule_id": "synthetic-test-glucose-critical",
    "version": 1,
    "kind": "critical_value",
    "test_id": "glucose_fasting",
    "unit": "mg/dL",
    "population": {"description": "Synthetic test population (framework test only)"},
    "critical_high": "103",
    "critical_high_inclusive": True,
    "source_references": [{"title": "Synthetic fixture: not a clinical source", "organization": "Test suite"}],
    "limitations": ["Synthetic test rule. Not clinical guidance."],
    "effective_date": "2026-01-01",
    "synthetic": True,
}

SYNTHETIC_BORDERLINE = {
    "rule_id": "synthetic-test-hba1c-band",
    "version": 1,
    "kind": "borderline",
    "test_id": "hba1c",
    "unit": "%",
    "population": {"description": "Synthetic adults (framework test only)", "age_min_years": 18},
    "bands": [{"label": "synthetic band", "low": "6.0", "high": "6.5"}],
    "source_references": [{"title": "Synthetic fixture: not a clinical source", "organization": "Test suite"}],
    "limitations": ["Synthetic test rule. Not clinical guidance."],
    "effective_date": "2026-01-01",
    "synthetic": True,
}


def rule(base: dict, **changes) -> dict:
    out = copy.deepcopy(base)
    out.update(changes)
    return out


def observations(client: Api, rid: str) -> list[dict]:
    resp = client.get(f"{LABS}/reports/{rid}/observations")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["observations"]


def by_test(client: Api, rid: str) -> dict:
    return {o["effective"]["test_id"] or o["raw"]["printed_name"]: o for o in observations(client, rid)}


def confirm_report(client: Api, name: str = "report_text_basic", *, sample_date: str = "2026-03-12",
                   corrections: dict | None = None, exclude: tuple[str, ...] = ()) -> tuple[str, dict]:
    """Upload, optionally correct (keyed by test id), confirm. Returns (report id, {test_id: observation id})."""
    data, ext = sample(name)
    resp = upload(client, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    rid = resp.get_json()["report"]["id"]
    assert client.patch(f"{LABS}/reports/{rid}/metadata", {"sample_date": sample_date}).status_code == 200
    obs = by_test(client, rid)
    for key, fields in (corrections or {}).items():
        r = client.patch(f"{LABS}/reports/{rid}/observations/{obs[key]['id']}", fields)
        assert r.status_code == 200, r.get_json()
    excluded = [obs[k]["id"] for k in exclude]
    verify_unsure(client, rid, excluded)
    resp = client.post(f"{LABS}/reports/{rid}/confirm", {"exclude": excluded})
    assert resp.status_code == 200, resp.get_json()
    return rid, {k: o["id"] for k, o in obs.items()}


@pytest.fixture()
def patient(api):  # noqa: F811
    consented(api)
    return api


@pytest.fixture()
def confirmed(patient):
    rid, ids = confirm_report(patient)
    return patient, rid, ids


def staff(flask_app, new_api, role: str, email: str) -> Api:  # noqa: F811
    """A signed-in clinician/admin. Roles are assigned in the database: public registration cannot grant them."""
    from sqlalchemy import select

    from preventvital.models import Role, User

    ext = flask_app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        user = User(email=email, password_hash=ext.passwords.hash(PASSWORD))
        user.roles.append(s.scalar(select(Role).where(Role.name == role)))
        s.add(user)
        s.commit()
    client = new_api()
    assert client.login(email).status_code == 200
    return client


def submit_and_approve(flask_app, new_api, config: dict) -> None:  # noqa: F811
    """Admin submits a draft; a different (clinician) account approves it."""
    admin = staff(flask_app, new_api, "admin", f"admin-{config['rule_id']}-{config['version']}@example.test")
    assert admin.post(ADMIN, config).status_code == 201
    doc = staff(flask_app, new_api, "clinician", f"doc-{config['rule_id']}-{config['version']}@example.test")
    resp = doc.post(f"{ADMIN}/{config['rule_id']}/versions/{config['version']}/review",
                    {"decision": "approved", "approver_name": "Synthetic Reviewer (test fixture)",
                     "attestation": True})
    assert resp.status_code == 200, resp.get_json()
