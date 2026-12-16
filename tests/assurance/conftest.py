"""Fixtures for Phase 9B clinical-assurance tests. Every value here is SYNTHETIC."""

from __future__ import annotations

from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_admin, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import staff  # noqa: F401

A = "/api/v1/assurance"
ADMIN = "/api/v1/admin/assurance"


def gate_body(capability="vital_score", gate="evidence_review", decision="passed", **kw):
    body = {"capability_id": capability, "gate_id": gate, "decision": decision,
            "evidence_ref": "synthetic-evidence/ref-1", "rationale": "SYNTHETIC test rationale",
            "decider_name": "Synthetic Reviewer (test)", "attestation": True}
    body.update(kw)
    return body
