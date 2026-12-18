"""
Phase 18B (I02): guideline version registry.

knowledge/evidence/guideline_registry.json holds guideline families (one guideline over its editions). Each version
carries organisation, version label, publication / effective dates, previous / replacement links, status, the review
reference that approved it and, if retired, why. Every transition is appended to the family's `history`.

States:
  current_unreviewed  a version that was already in the corpus before Phase 18B; it keeps its existing (unreviewed,
                      development-only) retrieval status and is never presented as approved
  candidate           a newly detected version; NOT retrievable until a clinical review approves it
  under_review        sent to the review queue; still not retrievable
  active              approved by the clinical review workflow (an approved assurance review item is required)
  superseded          replaced by an approved newer version; not retrievable
  withdrawn           withdrawn or invalidated by the publisher or a reviewer; not retrievable, effective at once,
                      even when no replacement has been approved
  retired / rejected  not retrievable

Nothing here activates a version on its own: `transition(..., "active")` requires an approval object that the caller
has verified against the assurance review queue (see review_workflow.approved_review), and activation of a version
whose source is retracted, quarantined or retired is refused.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from .eligibility import GUIDELINE_REGISTRY_PATH, EligibilityError, load_state

STATES = ("current_unreviewed", "candidate", "under_review", "active", "superseded", "withdrawn", "retired",
          "rejected")
TRANSITIONS = {
    "current_unreviewed": {"under_review", "withdrawn", "retired", "superseded"},
    "candidate": {"under_review", "rejected", "withdrawn"},
    "under_review": {"active", "rejected", "withdrawn"},
    "active": {"superseded", "withdrawn", "retired"},
    "superseded": {"retired"},
    "withdrawn": {"retired"},
    "retired": set(),
    "rejected": set(),
}
NEEDS_APPROVAL = {"active"}
NEEDS_REASON = {"withdrawn", "retired", "rejected", "superseded"}


class GuidelineError(EligibilityError):
    pass


def load_registry(path: Path = GUIDELINE_REGISTRY_PATH) -> dict:
    if not path.exists():
        return {"_about": "Phase 18B guideline version registry; see docs/research/GUIDELINE_VERSIONING.md",
                "families": []}
    return json.loads(path.read_text())


def save_registry(reg: dict, path: Path = GUIDELINE_REGISTRY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    reg["families"].sort(key=lambda f: f["family_id"])
    path.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n")


def _family_id(rec) -> str | None:
    if rec.guideline_series:
        return rec.guideline_series
    if rec.study_type in ("clinical_practice_guideline", "national_guideline", "standard_treatment_workflow",
                          "consensus_guideline", "national_programme_guidance", "national_programme_training_manual"):
        stem = re.sub(r"[^a-z0-9]+", "_", rec.title.lower()).strip("_")
        stem = re.sub(r"_(19|20)\d\d\b.*$", "", stem)[:60]
        return f"{rec.organization.split('(')[-1].split(')')[0].lower()[:12]}_{stem}".replace(" ", "_")
    return None


def detect(records, registry: dict | None = None, *, today: str | None = None) -> dict:
    """Find guideline versions in the source register that the registry does not know yet.

    Versions already acquired before Phase 18B are registered as `current_unreviewed`; anything found later is a
    `candidate`. Returns the updated registry and the list of new entries (the registry file is not written here).
    """
    reg = registry if registry is not None else load_registry()
    today = today or date.today().isoformat()
    fams = {f["family_id"]: f for f in reg["families"]}
    known = {v["source_id"] for f in reg["families"] for v in f["versions"]}
    bootstrap = not reg["families"]
    grouped: dict[str, list] = defaultdict(list)
    for r in records:
        if not r.doc_key:
            continue
        fid = _family_id(r)
        if fid:
            grouped[fid].append(r)
    new = []
    for fid, group in sorted(grouped.items()):
        group.sort(key=lambda r: (r.publication_date or "", r.source_id))
        fam = fams.get(fid)
        if fam is None:
            fam = {"family_id": fid, "organization": group[0].organization, "title": group[-1].title,
                   "versions": [], "history": []}
            fams[fid] = fam
            reg["families"].append(fam)
        for r in group:
            if r.source_id in known:
                continue
            prev = fam["versions"][-1]["source_id"] if fam["versions"] else None
            status = "current_unreviewed" if bootstrap else "candidate"
            v = {"source_id": r.source_id, "version": r.guideline_version or (r.publication_date or "undated")[:4],
                 "publication_date": r.publication_date, "effective_date": None, "previous": prev,
                 "replacement": None, "status": status, "review_ref": None, "retirement_reason": None,
                 "detected_on": today}
            fam["versions"].append(v)
            fam["history"].append({"on": today, "source_id": r.source_id, "from": None, "to": status,
                                   "actor": "system:detect", "reason": "detected in the source register",
                                   "review_ref": None})
            new.append({"family_id": fid, **v})
    return {"registry": reg, "new": new}


def _find(reg: dict, source_id: str) -> tuple[dict, dict]:
    for f in reg["families"]:
        for v in f["versions"]:
            if v["source_id"] == source_id:
                return f, v
    raise GuidelineError(f"{source_id} is not a registered guideline version")


def transition(reg: dict, source_id: str, to: str, *, actor: str, reason: str = "", approval: dict | None = None,
               today: str | None = None, eligibility=None) -> dict:
    """Move one version to a new state, appending an audit record. Returns the audit record.

    `approval` must be {"review_ref": ..., "approved": True, "reviewers": [...]} verified by the caller against the
    assurance queue. Activation also re-checks lifecycle eligibility (retraction/quarantine/retirement)."""
    if to not in STATES:
        raise GuidelineError(f"unknown state {to}")
    if not actor:
        raise GuidelineError("an actor is required")
    fam, v = _find(reg, source_id)
    frm = v["status"]
    if to not in TRANSITIONS[frm]:
        raise GuidelineError(f"transition {frm} -> {to} is not allowed")
    if to in NEEDS_REASON and not reason:
        raise GuidelineError(f"moving to {to} requires a reason")
    if to in NEEDS_APPROVAL:
        if not approval or approval.get("approved") is not True or not approval.get("review_ref"):
            raise GuidelineError("activation requires an approved clinical review (no automatic activation)")
        if actor in (approval.get("reviewers") or []):
            raise GuidelineError("separation of duties: the activating person cannot be one of the approving reviewers")
        state = eligibility if eligibility is not None else load_state()
        blocking = [r for r in state.reasons(source_id) if not r.startswith("guideline_version:")]
        if blocking:
            raise GuidelineError(f"cannot activate an ineligible source: {', '.join(blocking)}")
    today = today or date.today().isoformat()
    v["status"] = to
    if to == "active":
        v["review_ref"] = approval["review_ref"]
        v["effective_date"] = v["effective_date"] or today
        # an approved newer version supersedes older active / current versions of the same family
        for other in fam["versions"]:
            if other is v or (other.get("publication_date") or "") > (v.get("publication_date") or ""):
                continue
            if other["status"] in ("active", "current_unreviewed"):
                fam["history"].append({"on": today, "source_id": other["source_id"], "from": other["status"],
                                       "to": "superseded", "actor": actor,
                                       "reason": f"replaced by approved version {source_id}",
                                       "review_ref": approval["review_ref"]})
                other["status"] = "superseded"
                other["replacement"] = source_id
    if to in ("withdrawn", "retired", "rejected"):
        v["retirement_reason"] = reason
    rec = {"on": today, "source_id": source_id, "from": frm, "to": to, "actor": actor, "reason": reason,
           "review_ref": (approval or {}).get("review_ref")}
    fam["history"].append(rec)
    return rec


def summary(reg: dict | None = None) -> dict:
    reg = reg if reg is not None else load_registry()
    by_state: dict[str, int] = defaultdict(int)
    multi = 0
    for f in reg["families"]:
        multi += len(f["versions"]) > 1
        for v in f["versions"]:
            by_state[v["status"]] += 1
    return {"families": len(reg["families"]), "versions": sum(by_state.values()), "by_state": dict(by_state),
            "families_with_multiple_versions": multi}
