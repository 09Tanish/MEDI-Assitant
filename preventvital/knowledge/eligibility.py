"""
Phase 18B: one retrieval-eligibility decision for every acquired source.

A source is excluded from retrieval (both the approved and the development collection) when any of these holds:

  retired      knowledge/lifecycle/retired.json (Phase 18 retirement, with reason)
  quarantined  knowledge/lifecycle/quarantine.json: confirmed retraction, publisher withdrawal, integrity failure
               (altered file), or an expression of concern awaiting clinical review; a quarantine entry is only
               lifted by a release that names an approved review, and a retraction can never be released
  guideline    knowledge/evidence/guideline_registry.json marks the version withdrawn, retired, superseded (by an
               approved replacement), rejected, or a newly detected candidate that has not been approved; withdrawn
               guidance is excluded at once even when no replacement has been approved
  classification  the evidence classification permits no retrieval use (not acquired, metadata only, blocked licence)

The decision is recomputed from these files (cheap stat-based signature) on every retrieval, and the signature is
part of KnowledgeService's retriever cache key, so a change to any of them invalidates cached retrievers at once.
Authority never overrides any of these exclusions.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .corpus import CORPUS_DIR

KNOWLEDGE_DIR = CORPUS_DIR.parent
LIFECYCLE_DIR = KNOWLEDGE_DIR / "lifecycle"
EVIDENCE_DIR = KNOWLEDGE_DIR / "evidence"
RETIRED_PATH = LIFECYCLE_DIR / "retired.json"
QUARANTINE_PATH = LIFECYCLE_DIR / "quarantine.json"
GUIDELINE_REGISTRY_PATH = EVIDENCE_DIR / "guideline_registry.json"
CLASSIFICATION_PATH = EVIDENCE_DIR / "evidence_classification.json"

QUARANTINE_REASONS = ("retracted", "withdrawn_by_publisher", "integrity_failure", "expression_of_concern",
                      "correction_pending_review", "superseded_publication", "licence_withdrawn")
NEVER_RELEASABLE = {"retracted"}
EXCLUDED_GUIDELINE_STATES = {"candidate", "under_review", "withdrawn", "retired", "superseded", "rejected"}


class EligibilityError(ValueError):
    pass


@dataclass
class EligibilityState:
    excluded: dict[str, list[str]] = field(default_factory=dict)  # source_id -> reasons
    evidence_types: dict[str, str] = field(default_factory=dict)  # source_id -> evidence_type
    signature: str = ""

    def reasons(self, source_id: str | None) -> list[str]:
        return self.excluded.get(source_id or "", [])

    def eligible(self, source_id: str | None) -> bool:
        return not self.reasons(source_id)


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        # a damaged control file must fail closed, never silently re-admit sources
        raise EligibilityError(f"{path.name} cannot be read: {type(exc).__name__}") from exc


def _stat_sig(paths: list[Path]) -> str:
    parts = []
    for p in paths:
        try:
            st = p.stat()
            parts.append(f"{p.name}:{st.st_mtime_ns}:{st.st_size}")
        except FileNotFoundError:
            parts.append(f"{p.name}:absent")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


_cache: dict[str, EligibilityState] = {}


def control_paths() -> list[Path]:
    return [RETIRED_PATH, QUARANTINE_PATH, GUIDELINE_REGISTRY_PATH, CLASSIFICATION_PATH]


def load_state(paths: list[Path] | None = None) -> EligibilityState:
    paths = paths or control_paths()
    sig = _stat_sig(paths)
    if sig in _cache:
        return _cache[sig]
    retired_p, quarantine_p, registry_p, class_p = paths
    st = EligibilityState(signature=sig)

    def add(sid, reason):
        st.excluded.setdefault(sid, [])
        if reason not in st.excluded[sid]:
            st.excluded[sid].append(reason)

    for r in _read(retired_p).get("retired", []):
        add(r["source_id"], f"retired:{r['reason']}")
    for q in active_quarantine(_read(quarantine_p)):
        add(q["source_id"], f"quarantined:{q['reason']}")
    for fam in _read(registry_p).get("families", []):
        for v in fam.get("versions", []):
            if v.get("status") in EXCLUDED_GUIDELINE_STATES and v.get("source_id"):
                add(v["source_id"], f"guideline_version:{v['status']}")
    for rec in _read(class_p).get("records", []):
        st.evidence_types[rec["source_id"]] = rec["evidence_type"]
        if not rec.get("permitted_use"):
            add(rec["source_id"], f"classification:{rec['evidence_type']}:no_permitted_use")
    _cache.clear()
    _cache[sig] = st
    return st


# ------------------------------------------------------------------------------------------------ quarantine
def active_quarantine(data: dict) -> list[dict]:
    released = {r["entry_id"] for r in data.get("releases", [])}
    return [q for q in data.get("entries", []) if q["entry_id"] not in released]


def quarantine(source_id: str, reason: str, detail: str, *, evidence: dict | None = None, today: str | None = None,
               path: Path = QUARANTINE_PATH) -> dict:
    """Append a quarantine entry (append-only; nothing is deleted from disk)."""
    if reason not in QUARANTINE_REASONS:
        raise EligibilityError(f"unknown quarantine reason {reason}")
    if not detail or len(detail) < 10:
        raise EligibilityError("quarantine needs a description of the finding")
    data = _read(path) or {"_about": "Phase 18B quarantine register (append-only); see docs/security/"
                                     "MEDICAL_SOURCE_INTEGRITY.md and docs/research/RETRACTION_MONITORING.md",
                           "entries": [], "releases": []}
    for q in active_quarantine(data):
        if q["source_id"] == source_id and q["reason"] == reason:
            return q  # idempotent
    entry = {"entry_id": f"Q-{len(data['entries']) + 1:04d}", "source_id": source_id, "reason": reason,
             "detail": detail[:500], "evidence": evidence or {}, "quarantined_on": today or date.today().isoformat()}
    data["entries"].append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return entry


def release(entry_id: str, *, review_ref: str, approved: bool, actor: str, note: str, today: str | None = None,
            path: Path = QUARANTINE_PATH) -> dict:
    """Lift a quarantine. Requires an approved clinical review reference; retractions can never be released."""
    data = _read(path)
    entry = next((q for q in active_quarantine(data) if q["entry_id"] == entry_id), None)
    if entry is None:
        raise EligibilityError(f"no active quarantine entry {entry_id}")
    if entry["reason"] in NEVER_RELEASABLE:
        raise EligibilityError("a retracted publication can never be re-admitted")
    if not approved or not review_ref:
        raise EligibilityError("release requires an approved clinical review reference")
    if not actor or not note:
        raise EligibilityError("release requires the releasing person and a note")
    rel = {"entry_id": entry_id, "review_ref": review_ref, "actor": actor, "note": note[:500],
           "released_on": today or date.today().isoformat()}
    data.setdefault("releases", []).append(rel)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return rel
