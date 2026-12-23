"""
Clinical release gates (Phase 9B).

A gate decision is an append-only human attestation: a signed-in user with the gate's decider role records that one
gate of one capability `passed`, `failed` or was `revoked`, with an evidence reference and rationale. The latest
decision for each gate counts. A gate counts as passed only if that latest decision:

  * is `passed`,
  * was made for the CURRENT capability definition (fingerprint of the capability, its gates and the intended-use
    version: editing governance/*.json makes earlier decisions stale),
  * respects the gate's independence rule (its decider differs from the deciders of the gates it must be
    independent of),
  * is complete and valid: attested, by the role the gate requires, with evidence and a rationale, not dated ahead,
  * is not older than CLINICAL_APPROVAL_MAX_AGE_DAYS (audit package 1): an old decision is `expired` until renewed.

Enforcement (`release_problem`):
  runtime_release_gate   production refuses the capability until every required gate passes
  prohibited             always refused; no decision can enable it
  not_implemented        always refused
  always_on_safety_net   never refused (switching emergency signposting off would increase harm)
  release_checklist      never refused at runtime; gates reported
Unknown capability ids are refused (fail closed). Outside production nothing is refused here: development and the
synthetic demonstration mode are governed by the existing approval and synthetic-isolation rules.

Nothing in the code base records a gate decision automatically; tests passing never pass a gate.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clinical.service import is_production
from ..core.db import utcnow
from . import registry as reg
from .models import ReleaseGateDecision

REFUSED_ALWAYS = {"prohibited": "capability_prohibited_by_intended_use",
                  "not_implemented": "capability_not_implemented"}


DEFAULT_MAX_AGE_DAYS = 365  # [CLINICAL][SPEC] an engineering default; the review interval needs a clinical decision


def _validity(d: ReleaseGateDecision, gate: dict, cfg: dict | None) -> str:
    """passed | invalid | expired for a decision that says `passed`."""
    complete = d.attested and d.decided_by and all(
        (v or "").strip() for v in (d.evidence_ref, d.rationale, d.decider_name)) and d.created_at
    now = utcnow()
    if not complete or d.decider_role != gate.get("decider_role") or d.created_at > now + timedelta(minutes=5):
        return "invalid"
    max_age = int((cfg or {}).get("CLINICAL_APPROVAL_MAX_AGE_DAYS", DEFAULT_MAX_AGE_DAYS))
    return "expired" if now - d.created_at > timedelta(days=max_age) else "passed"


def _latest(s: Session, capability_id: str) -> dict[str, ReleaseGateDecision]:
    rows = s.scalars(select(ReleaseGateDecision).where(ReleaseGateDecision.capability_id == capability_id)
                     .order_by(ReleaseGateDecision.created_at, ReleaseGateDecision.id)).all()
    latest: dict[str, ReleaseGateDecision] = {}
    for r in rows:
        latest[r.gate_id] = r
    return latest


def capability_status(s: Session, capability_id: str, registry: reg.Registry | None = None,
                      cfg: dict | None = None) -> dict:
    registry = registry or reg.get()
    cap = registry.capabilities.get(capability_id)
    if cap is None:
        return {"capability": capability_id, "known": False, "all_passed": False, "gates": []}
    fp = registry.capability_fingerprint(capability_id)
    latest = _latest(s, capability_id)
    gates = []
    for gid in cap["required_gates"]:
        d = latest.get(gid)
        if d is None:
            status = "missing"
        elif d.capability_fingerprint != fp:
            status = "stale"
        elif d.decision != "passed":
            status = d.decision
        else:
            status = _validity(d, registry.gates[gid], cfg)
            for other in registry.gates[gid].get("independent_of", []):
                o = latest.get(other)
                if status == "passed" and o is not None and o.decided_by == d.decided_by:
                    status = "independence_violation"
        gates.append({"gate": gid, "name": registry.gates[gid]["name"], "status": status,
                      "decision": None if d is None else {
                          "decision": d.decision, "decider_name": d.decider_name, "decider_role": d.decider_role,
                          "evidence_ref": d.evidence_ref, "at": d.created_at.isoformat()}})
    all_passed = bool(gates) and all(g["status"] == "passed" for g in gates)
    return {"capability": capability_id, "known": True, "name": cap["name"], "category": cap["category"],
            "enforcement": cap["enforcement"], "all_passed": all_passed,
            "cleared_for_clinical_use": all_passed and cap["enforcement"] in ("runtime_release_gate",
                                                                             "always_on_safety_net",
                                                                             "release_checklist"),
            "gates": gates}


def release_problem(s: Session, cfg: dict, capability_id: str) -> str | None:
    """None if the capability may run; otherwise the refusal code."""
    registry = reg.get()
    cap = registry.capabilities.get(capability_id)
    if cap is None:
        return "unknown_capability"
    if cap["enforcement"] in REFUSED_ALWAYS:
        return REFUSED_ALWAYS[cap["enforcement"]]
    if cap["enforcement"] != "runtime_release_gate" or not is_production(cfg):
        return None
    return None if capability_status(s, capability_id, registry, cfg)["all_passed"] else "release_gate_not_passed"


def record_decision(s: Session, *, capability_id: str, gate_id: str, decision: str, evidence_ref: str,
                    rationale: str, user, decider_name: str, attested: bool) -> ReleaseGateDecision:
    from ..core.errors import ApiError

    registry = reg.get()
    cap = registry.capabilities.get(capability_id)
    if cap is None:
        raise ApiError(404, "unknown_capability", "No such capability.")
    if cap["enforcement"] in REFUSED_ALWAYS:
        raise ApiError(409, "capability_not_gateable", "This capability is outside the intended use or does not exist "
                                                       "in this release; gate decisions cannot enable it.")
    if gate_id not in cap["required_gates"]:
        raise ApiError(400, "gate_not_required", "This gate is not required for this capability.")
    if decision not in ("passed", "failed", "revoked"):
        raise ApiError(400, "invalid_decision", "Decision must be passed, failed or revoked.")
    role = registry.gates[gate_id]["decider_role"]
    if role not in user.role_names:
        raise ApiError(403, "wrong_decider_role", f"This gate must be decided by a user with the {role} role.")
    if attested is not True:
        raise ApiError(400, "attestation_required", "Confirm that you reviewed the evidence and are accountable for "
                                                    "this decision.")
    for field, value, limit in (("evidence_ref", evidence_ref, 500), ("rationale", rationale, 5000),
                                ("decider_name", decider_name, 200)):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ApiError(400, "invalid_field", f"{field} is required (at most {limit} characters).",
                           fields=[field])
    if decision == "passed":
        latest = _latest(s, capability_id)
        for other in registry.gates[gate_id].get("independent_of", []):
            o = latest.get(other)
            if o is not None and o.decided_by == user.id:
                raise ApiError(403, "independence_required",
                               f"This gate must be decided by someone other than the decider of '{other}'.")
    row = ReleaseGateDecision(capability_id=capability_id, gate_id=gate_id, decision=decision,
                              capability_fingerprint=registry.capability_fingerprint(capability_id),
                              evidence_ref=evidence_ref.strip(), rationale=rationale.strip(), decided_by=user.id,
                              decider_name=decider_name.strip(), decider_role=role, attested=True)
    s.add(row)
    s.flush()
    return row
