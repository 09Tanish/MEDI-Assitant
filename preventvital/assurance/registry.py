"""
Machine-readable clinical-assurance registries (Phase 9B), loaded from `governance/*.json`.

  intended_use.json    proposed intended use of PreventVital (draft until approved through the intended_use_approval gate)
  intended_use_medibot.json   the same for MediBot. One application's approval says nothing about the other (SEP-5)
  gates.json           release-gate catalogue: decider role and independence rules
  capabilities.json    every capability with its category, enforcement mode and required gates
  claims.json          the clinical claims register, including prohibited claims and their forbidden phrases
  hazards.json         the hazard register

`load()` validates cross-references and refuses inconsistent registries (for example a claim marked eligible
without evidence, approval and regulatory status, or a prohibited capability with gates that could enable it).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

GOV_DIR = Path(__file__).resolve().parents[2] / "governance"

CATEGORIES = ("education", "phi_organization", "wellness", "cds", "risk_prediction", "emergency_recognition",
              "diagnostic")
ENFORCEMENT = ("runtime_release_gate", "always_on_safety_net", "release_checklist", "prohibited", "not_implemented")
EVIDENCE_STATUS = ("verified", "partial", "unavailable", "not_applicable")
APPROVAL_STATUS = ("not_reviewed", "approved", "rejected")
REGULATORY_STATUS = ("classification_pending", "not_a_device_confirmed", "authorized", "out_of_scope")
ELIGIBILITY = ("eligible", "not_eligible", "prohibited")
OPEN_REASONS = ("work_left", "evidence_missing", "estimate_missing")
#: SEP-5: two applications in one repository. "both" = the shared safety part, or what neither may do
APPLICATIONS = ("preventvital", "medibot")
BOTH, NOT_ASSIGNED = "both", "not_assigned"
CLINICAL_CATEGORIES = ("wellness", "cds", "risk_prediction", "diagnostic")


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class Registry:
    intended_uses: dict  # application -> its draft
    gates: dict          # id -> gate
    capabilities: dict   # id -> capability
    claims: list
    hazards: list
    version: str         # sha256 over the registry files: decisions are tied to it per capability

    @property
    def intended_use(self) -> dict:
        """PreventVital's; MediBot has its own."""
        return self.intended_uses["preventvital"]

    def application_of(self, cap_id: str | None) -> str | None:
        """preventvital, medibot or both; None for a capability nobody knows."""
        return (self.capabilities.get(cap_id or "") or {}).get("application")

    def capability_fingerprint(self, cap_id: str) -> str:
        """What a gate decision approves: the capability definition with its application, its gates' rules and the intended use
        of that application."""
        cap = self.capabilities[cap_id]
        payload = {"capability": cap, "gates": [self.gates[g] for g in cap["required_gates"]],
                   "intended_use_version": [self.intended_uses[a]["version"] for a in APPLICATIONS if cap["application"] in (a, BOTH)]}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _read(name: str, base: Path) -> dict:
    return json.loads((base / name).read_text(encoding="utf-8"))


def _claim_errors(claims: list, caps: list) -> list[str]:
    errors: list[str] = []
    owner = {c["id"]: c.get("application") for c in caps}
    cap_ids = set(owner)
    for cl in claims:
        if cl.get("capability") not in cap_ids:
            errors.append(f"claim {cl['id']}: unknown capability {cl.get('capability')}")
        elif cl.get("application") != owner[cl["capability"]]:
            errors.append(f"claim {cl['id']}: must name the application of its capability ({owner[cl['capability']]})")
        for field, allowed in (("evidence_status", EVIDENCE_STATUS), ("clinical_approval_status", APPROVAL_STATUS),
                               ("regulatory_status", REGULATORY_STATUS), ("release_eligibility", ELIGIBILITY),
                               ("category", CATEGORIES)):
            if cl.get(field) not in allowed:
                errors.append(f"claim {cl['id']}: invalid {field} {cl.get(field)!r}")
        for field in ("exact_claim", "population", "required_validation"):
            if not cl.get(field):
                errors.append(f"claim {cl['id']}: {field} is required")
        if cl.get("release_eligibility") == "eligible" and not (
                cl.get("evidence_status") == "verified" and cl.get("clinical_approval_status") == "approved"
                and cl.get("regulatory_status") in ("not_a_device_confirmed", "authorized") and cl.get("evidence")):
            errors.append(f"claim {cl['id']}: marked eligible without verified evidence, clinical approval and "
                          "regulatory status")
        if cl.get("release_eligibility") == "prohibited" and not cl.get("forbidden_phrases"):
            errors.append(f"claim {cl['id']}: a prohibited claim needs forbidden_phrases for the claim scan")
    return errors


def _hazard_errors(hazards: list, caps: list) -> list[str]:
    cap_ids = {c["id"] for c in caps}
    covered = {c for h in hazards for c in (h.get("capability"), *h.get("further_capabilities", []))}
    # AUD-00-004: approval of a gated capability can be asked for, so what it can do wrong must be written down first
    errors = [f"capability {c['id']}: behind release gates but without a hazard of its own" for c in caps
              if c.get("enforcement") == "runtime_release_gate" and c["id"] not in covered]
    for h in hazards:
        if h.get("capability") not in cap_ids:
            errors.append(f"hazard {h['id']}: unknown capability {h.get('capability')}")
        if h.get("application") not in (*APPLICATIONS, BOTH, NOT_ASSIGNED):
            errors.append(f"hazard {h['id']}: application must be one of the two, both or not_assigned")
        elif h["application"] != NOT_ASSIGNED and not h.get("application_basis"):
            errors.append(f"hazard {h['id']}: only the safety officer assigns a hazard to an application; the basis is missing")
        if not h.get("existing_controls") or not h.get("verification"):
            errors.append(f"hazard {h['id']}: controls and verification are required")
        if h.get("severity") != "not_estimated" and not h.get("severity_basis"):
            errors.append(f"hazard {h['id']}: a severity estimate needs a recorded basis")
        # AUD-00-003: a note of an engineer must never look like the formal evaluation of the risk committee
        if h.get("residual_risk") != "not_evaluated" and not h.get("residual_risk_basis"):
            errors.append(f"hazard {h['id']}: residual_risk holds the formal evaluation only and needs its recorded basis; "
                          "use engineer_note for notes")
        reason = h.get("open_reason") or {}       # AUD-00-005
        if h.get("status") == "open" and (reason.get("kind") not in OPEN_REASONS or not reason.get("text")):
            errors.append(f"hazard {h['id']}: an open hazard needs a reason")
    return errors


def validate(intended_uses: dict, gates: list, caps: list, claims: list, hazards: list) -> list[str]:
    errors: list[str] = []
    gate_ids = {g["id"] for g in gates}
    for g in gates:
        if g.get("decider_role") not in ("clinician", "admin"):
            errors.append(f"gate {g['id']}: decider_role must be clinician or admin")
        for other in g.get("independent_of", []):
            if other not in gate_ids:
                errors.append(f"gate {g['id']}: independent_of unknown gate {other}")
    cap_ids = set()
    for c in caps:
        cap_ids.add(c["id"])
        if c.get("application") not in (*APPLICATIONS, BOTH):
            errors.append(f"capability {c['id']}: application must be preventvital, medibot or both")
        if c.get("application") == BOTH and c.get("enforcement") == "runtime_release_gate":
            errors.append(f"capability {c['id']}: a gate opens a function of one application, never of both")
        if c.get("category") not in CATEGORIES:
            errors.append(f"capability {c['id']}: unknown category {c.get('category')}")
        if c.get("enforcement") not in ENFORCEMENT:
            errors.append(f"capability {c['id']}: unknown enforcement {c.get('enforcement')}")
        for g in c.get("required_gates", []):
            if g not in gate_ids:
                errors.append(f"capability {c['id']}: unknown gate {g}")
        if c.get("enforcement") == "prohibited" and c.get("required_gates"):
            errors.append(f"capability {c['id']}: prohibited capabilities cannot have gates that would enable them")
        if c.get("category") == "diagnostic" and c.get("enforcement") != "prohibited":
            errors.append(f"capability {c['id']}: diagnostic output is outside the intended use and must be prohibited")
        if c.get("category") in CLINICAL_CATEGORIES and c.get("enforcement") in ("release_checklist",
                                                                                 "always_on_safety_net"):
            errors.append(f"capability {c['id']}: personalised clinical output needs runtime release gates")
    errors += _claim_errors(claims, caps) + _hazard_errors(hazards, caps)
    for name in APPLICATIONS:
        use = intended_uses.get(name) or {}
        if use.get("application") != name or not use.get("version"):
            errors.append(f"intended_use: {name} needs its own")
        if use.get("status") not in ("draft", "approved"):
            errors.append("intended_use: status must be draft or approved")
    return errors


def load(base: Path | None = None) -> Registry:
    base = base or GOV_DIR
    names = ("intended_use.json", "intended_use_medibot.json", "gates.json", "capabilities.json", "claims.json", "hazards.json")
    raw = {n: _read(n, base) for n in names}
    iu = {"preventvital": raw["intended_use.json"], "medibot": raw["intended_use_medibot.json"]}
    gates = raw["gates.json"]["gates"]
    caps, claims, hazards = (raw["capabilities.json"]["capabilities"], raw["claims.json"]["claims"],
                             raw["hazards.json"]["hazards"])
    errors = validate(iu, gates, caps, claims, hazards)
    if errors:
        raise RegistryError("; ".join(errors))
    digest = hashlib.sha256(b"".join((base / n).read_bytes() for n in names)).hexdigest()
    return Registry(iu, {g["id"]: g for g in gates}, {c["id"]: c for c in caps}, claims, hazards, digest)


@lru_cache(maxsize=1)
def get() -> Registry:
    return load()
