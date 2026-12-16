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
