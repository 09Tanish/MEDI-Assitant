"""Shared helpers for Phase 9B tests. Every value is SYNTHETIC."""

from __future__ import annotations

from preventvital.assurance import registry
from preventvital.assurance.models import ReleaseGateDecision


def pass_all_gates(flask_app, capability_id: str) -> None:
    """Record a synthetic 'passed' decision for every required gate, each by a different synthetic decider id, as if
    accountable people had attested. Test-only: production code has no path that does this automatically."""
    reg = registry.get()
    ext = flask_app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        for i, gate in enumerate(reg.capabilities[capability_id]["required_gates"]):
            s.add(ReleaseGateDecision(
                capability_id=capability_id, gate_id=gate, decision="passed",
                capability_fingerprint=reg.capability_fingerprint(capability_id),
                evidence_ref=f"synthetic-test-evidence/{gate}", rationale="SYNTHETIC TEST RECORD",
                decided_by=f"synthetic-decider-{i:02d}", decider_name=f"Synthetic Decider {i}",
                decider_role=reg.gates[gate]["decider_role"], attested=True))
        s.commit()


# ---------------------------------------------------------------- SYNTHETIC dual reviews, through the real service
SCOPES = ("clinical_rule", "score", "risk_model", "program", "document", "claim")


def synthetic_reviewers(flask_app) -> dict:
    """{"submitter", "admin", "reviewers": [three ids]}: invented accounts with invented, verified qualifications.
    Test-only: production code has no path that makes a qualification without an administrator."""
    from sqlalchemy import select

    from preventvital.assurance import workflow
    from preventvital.models import Role, User

    ext = flask_app.extensions["preventvital"]
    known = flask_app.extensions.setdefault("synthetic_reviewers", {})
    if known:
        return known
    with ext.db.session_factory() as s:
        def account(name, role):
            u = User(email=f"{name}@dual.example.test", password_hash="synthetic")
            u.roles.append(s.scalar(select(Role).where(Role.name == role)))
            s.add(u)
            s.flush()
            return u.id
        admin, submitter = account("dual-admin", "admin"), account("dual-submitter", "admin")
        reviewers = [account(f"dual-doctor-{i}", "clinician") for i in (1, 2, 3)]
        for i, uid in enumerate(reviewers, 1):
            workflow.verify_credential(s, admin, credential_body(uid, i))
        s.commit()
    known.update(admin=admin, submitter=submitter, reviewers=reviewers)
    return known


def credential_body(user_id: str, n: int, **changes) -> dict:
    from datetime import timedelta

    from preventvital.core.db import utcnow
    return {"user_id": user_id, "full_name": f"Synthetic Doctor {n}", "qualification": "SYNTHETIC qualification",
            "registration_body": "Synthetic Council (test)", "registration_number": f"SYN-{n:04d}",
            "verification_ref": "synthetic check", "scope": list(SCOPES),
            "expires_on": (utcnow().date() + timedelta(days=300)).isoformat(), **changes}


def verified_reviewer(flask_app, email: str, *scope: str) -> None:
    """A SYNTHETIC verified qualification for an account that exists, made through the service by a synthetic administrator."""
    from sqlalchemy import select

    from preventvital.assurance import workflow
    from preventvital.models import User
    who = synthetic_reviewers(flask_app)
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        uid = s.scalar(select(User.id).where(User.email == email))
        workflow.verify_credential(s, who["admin"], credential_body(uid, number_for(email), scope=list(scope)))
        s.commit()


def number_for(email: str) -> int:
    import zlib
    return 10_000 + zlib.crc32(email.encode())


def decide(s, item, user_id: str, decision: str = "approve", **changes):
    from preventvital.assurance import service
    return service.decide(s, item.id, user_id, {"decision": decision, "comments": "SYNTHETIC TEST REVIEW", "coi_declared": False,
                                                "content_checksum": item.content_checksum, **changes})


def dual_approve(flask_app, kind: str, *keys, version: int | None = None) -> list[str]:
    """Both synthetic reviewers approve what is stored now. Returns the ids of the reviews."""
    from preventvital.assurance import dual_review
    who = synthetic_reviewers(flask_app)
    out = []
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        for key in keys:
            item = dual_review.open_review(s, who["submitter"], kind, key, version)
            for uid in who["reviewers"][:2]:
                decide(s, item, uid)
            out.append(item.id)
        s.commit()
    return out
