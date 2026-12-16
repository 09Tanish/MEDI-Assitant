"""Fixtures for preventive program tests. Every program, policy and report here is SYNTHETIC."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_admin, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import confirm_report, staff  # noqa: F401
from tests.labs.conftest import consented, sample, upload  # noqa: F401
from tests.risk.conftest import demo_activate as risk_demo_activate  # noqa: F401
from tests.risk.conftest import recent, set_production  # noqa: F401

PROGRAMS = "/api/v1/programs"
RECS = f"{PROGRAMS}/recommendations"
ENROLL = f"{PROGRAMS}/enrollments"
ADMIN = "/api/v1/admin/programs"
FIXTURES = Path(__file__).resolve().parents[2] / "preventvital" / "programs" / "fixtures"
DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic program criteria, not medically validated."
DIABETES = "synthetic-demo-diabetes-prevention"
HEART = "synthetic-demo-heart-health"
WEIGHT = "synthetic-demo-weight-management"
VITAMIN = "synthetic-demo-vitamin-education"
NUTRITION = "synthetic-demo-nutrition-basics"


def synthetic_programs() -> list[dict]:
    return json.loads((FIXTURES / "synthetic_demo_programs.json").read_text(encoding="utf-8"))


def synthetic_policy(**changes) -> dict:
    pol = json.loads((FIXTURES / "synthetic_demo_policy.json").read_text(encoding="utf-8"))
    pol.update(copy.deepcopy(changes))
    return pol


def program(pid: str = HEART, **changes) -> dict:
    p = copy.deepcopy(next(x for x in synthetic_programs() if x["program_id"] == pid))
    p.update(copy.deepcopy(changes))
    return p


def real_like(**changes) -> dict:
    """A NON-synthetic program shape for governance tests only (arbitrary synthetic numbers; never shipped)."""
    p = program(
        HEART, program_id="test-governance-heart-program", synthetic=False, name="Governance test program (test only)"
    )
    p.update(copy.deepcopy(changes))
    return p


def real_policy(**changes) -> dict:
    return synthetic_policy(policy_id="test-governance-policy", synthetic=False, **changes)


def store(flask_app, kind: str, data: dict, *, status: str = "draft", **cols) -> str:
    """Insert a configuration row directly (as an operator or attacker with database access could)."""
    from preventvital.clinical.service import checksum
    from preventvital.programs import service

    reg = service.REGISTRIES[kind]
    conf = reg.parse(data)
    stored = conf.model_dump(mode="json")
    extra = {"category": conf.category} if kind == "program" else {}
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        rec = reg.model(
            **{reg.key: getattr(conf, reg.key)},
            version=conf.version,
            synthetic=conf.synthetic,
            config=stored,
            checksum=checksum(stored),
            effective_date=conf.effective_date,
            expiry_date=conf.expiry_date,
            status=status,
            **extra,
            **cols,
        )
        s.add(rec)
        s.commit()
        return rec.id


def demo_activate(
    flask_app, programs: list[dict] | None = None, policy: dict | None | bool = True, risk: bool = True
) -> None:
    """Activate synthetic programs (default: all five), the synthetic policy and the synthetic risk rules."""
    from preventvital.programs import service

    ext = flask_app.extensions["preventvital"]
    if risk:
        risk_demo_activate(flask_app)
    items = [("program", p) for p in (programs if programs is not None else synthetic_programs())]
    if policy:
        items.append(("policy", synthetic_policy() if policy is True else policy))
    for kind, data in items:
        store(flask_app, kind, data)
        with ext.db.session_factory() as s:
            service.demo_activate(
                s, ext.cfg, kind, data["program_id" if kind == "program" else "policy_id"], data["version"]
            )
            s.commit()


def submit_and_approve(flask_app, new_api, kind: str, data: dict) -> None:  # noqa: F811
    path = "configs" if kind == "program" else "policies"
    key = data["program_id" if kind == "program" else "policy_id"]
    tag = f"{key}-{data['version']}"
    admin = staff(flask_app, new_api, "admin", f"admin-{tag}@example.test")
    resp = admin.post(f"{ADMIN}/{path}", data)
    assert resp.status_code == 201, resp.get_json()
    doc = staff(flask_app, new_api, "clinician", f"doc-{tag}@example.test")
    resp = doc.post(
        f"{ADMIN}/{path}/{key}/versions/{data['version']}/review",
        {"decision": "approved", "approver_name": "Synthetic Reviewer (test fixture)", "attestation": True},
    )
    assert resp.status_code == 200, resp.get_json()


def by_program(body: dict) -> dict:
    return {p["program_id"]: p for p in body["programs"]}


@pytest.fixture()
def patient(api):  # noqa: F811
    consented(api)
    return api
