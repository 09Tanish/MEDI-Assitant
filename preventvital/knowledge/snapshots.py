"""
Phase 18B (I14): knowledge snapshots, controlled activation and rollback.

A snapshot (knowledge/snapshots/<label>.json, immutable) extends the Phase 18 content-addressed snapshot with
everything needed to reproduce and judge a knowledge state:

  corpus files + hashes, manifests, retirements (Phase 18 build_snapshot)
  source register versions        source_id -> (doc_key, publication_date, guideline_version)
  chunk ids                       integrity-manifest chunk text hashes per file (chunk ids derive from them)
  chunking / embedding / index    chunk target & maximum, embedding backend + model, index collections
  terminology version             knowledge/terminology/*.json hashes
  eligibility metadata            hashes of retired / quarantine / guideline registry / classification files and
                                  the list of sources excluded at creation time
  approval references             the approved review references recorded in the guideline registry
  evaluation results              hash and section list of the newest committed results file at creation
  created date

knowledge/snapshots/activation_log.json is the append-only audit history of validation, activation, rollback and
failures. `activate()` re-validates the snapshot (self-hash, files present with the recorded hashes, integrity
manifest) and re-checks *current* eligibility: a snapshot that contains a source that is now retracted, withdrawn,
quarantined, retired or otherwise ineligible is refused, so rollback can never re-admit prohibited evidence.
Activation needs an approved review reference and a different person from the reviewers. A failed activation leaves
the previously active snapshot in force and records the failure. After a successful activation the caller must
invalidate retriever caches (KnowledgeService._invalidate); the eligibility signature already changes when control
files change.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import eligibility as E
from .corpus import CORPUS_DIR, MANIFEST_DIR, corpus_files, load_manifests
from .lifecycle import build_snapshot

SNAPSHOT_DIR = CORPUS_DIR.parent / "snapshots"
ACTIVATION_LOG = SNAPSHOT_DIR / "activation_log.json"
ROOT = CORPUS_DIR.parent.parent
TERMINOLOGY_DIR = CORPUS_DIR.parent / "terminology"
# The newest committed evaluation results file (Phase 18B; earlier phases fall back to Phase 18).
RESULTS = next((p for p in (ROOT / "docs" / "evaluation" / "phase18c_results.json",
                            ROOT / "docs" / "evaluation" / "phase18b_results.json",
                            ROOT / "docs" / "evaluation" / "phase18_results.json") if p.exists()),
               ROOT / "docs" / "evaluation" / "phase18_results.json")


# exclusions that make a snapshot unusable (an unapproved candidate is merely excluded, not prohibited)
PROHIBITED_PREFIXES = ("quarantined:", "retired:", "guideline_version:withdrawn", "guideline_version:retired",
                       "guideline_version:rejected", "classification:")


class SnapshotError(ValueError):
    pass


def _sha_file(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _self_hash(body: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in body.items() if k != "snapshot_sha256"},
                                     sort_keys=True).encode()).hexdigest()


def create(label: str, *, cfg: dict | None = None, today: str | None = None, directory: Path = SNAPSHOT_DIR) -> dict:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,60}", label):
        raise SnapshotError("snapshot labels are lowercase slugs")
    path = directory / f"{label}.json"
    if path.exists():
        raise SnapshotError(f"snapshot {label} already exists; snapshots are immutable")
    cfg = cfg or {}
    base = build_snapshot(label, today=today)
    base.pop("snapshot_sha256", None)
    from .integrity import MANIFEST_PATH

    integ = json.loads(MANIFEST_PATH.read_text()) if MANIFEST_PATH.exists() else {"files": {}}
    state = E.load_state()
    reg = json.loads(E.GUIDELINE_REGISTRY_PATH.read_text()) if E.GUIDELINE_REGISTRY_PATH.exists() else {}
    results = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    body = {
        **base,
        "snapshot_format": "phase18b-1",
        "sources": {r.source_id: {"doc_key": r.doc_key, "publication_date": r.publication_date,
                                  "guideline_version": r.guideline_version} for r in load_manifests() if r.doc_key},
        "chunks": {rel: e.get("chunk_text_sha256", []) for rel, e in integ["files"].items()},
        "integrity_manifest_sha256": integ.get("manifest_sha256"),
        "chunking": {"target": cfg.get("KNOWLEDGE_CHUNK_TARGET_CHARS", 700),
                     "maximum": cfg.get("KNOWLEDGE_CHUNK_MAX_CHARS", 1100)},
        "embedding": {"backend": cfg.get("EMBEDDING_BACKEND", "configured at runtime"),
                      "model": cfg.get("EMBEDDING_MODEL", "configured at runtime")},
        "index": {"collections": ["approved", "unreviewed_dev"]},
        "terminology": {p.name: _sha_file(p) for p in sorted(TERMINOLOGY_DIR.glob("*.json"))},
        "eligibility": {"control_files": {p.name: _sha_file(p) for p in E.control_paths()},
                        "excluded_at_creation": dict(sorted(state.excluded.items()))},
        "approval_refs": sorted({v["review_ref"] for f in reg.get("families", []) for v in f["versions"]
                                 if v.get("review_ref")}),
        "evaluation": {"file": str(RESULTS.relative_to(ROOT)), "sha256": _sha_file(RESULTS),
                       "sections": sorted(results)} if results else None,
    }
    body["snapshot_sha256"] = _self_hash(body)
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n")
    _log({"event": "created", "label": label, "snapshot_sha256": body["snapshot_sha256"]}, directory)
    return body


def _log(entry: dict, directory: Path = SNAPSHOT_DIR) -> dict:
    path = directory / ACTIVATION_LOG.name
    data = json.loads(path.read_text()) if path.exists() else {
        "_about": "Phase 18B snapshot audit history (append-only)", "active": None, "events": []}
    entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
    data["events"].append(entry)
    if entry["event"] in ("activated", "rolled_back"):
        data["active"] = entry["label"]
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return entry


def activation_log(directory: Path = SNAPSHOT_DIR) -> dict:
    path = directory / ACTIVATION_LOG.name
    return json.loads(path.read_text()) if path.exists() else {"active": None, "events": []}


def validate(label: str, *, directory: Path = SNAPSHOT_DIR, eligibility: E.EligibilityState | None = None) -> dict:
    """Candidate validation: snapshot intact, every file present with its recorded hash, nothing now ineligible."""
    path = directory / f"{label}.json"
    if not path.exists():
        raise SnapshotError(f"no snapshot {label}")
    snap = json.loads(path.read_text())
    problems = []
    if snap.get("snapshot_sha256") != _self_hash(snap):
        problems.append("snapshot self-hash mismatch (file altered)")
    current = {str(p.relative_to(ROOT)): p for p in corpus_files()}
    for rel, sha in snap["corpus_files"].items():
        p = current.get(rel)
        if p is None:
            problems.append(f"missing file {rel}")
        elif _sha_file(p) != sha:
            problems.append(f"file differs from snapshot: {rel}")
    for rel, sha in snap.get("manifests", {}).items():
        if _sha_file(ROOT / rel) != sha:
            problems.append(f"manifest differs: {rel}")
    state = eligibility or E.load_state()
    prohibited = {}
    for sid in snap.get("sources", {}):
        reasons = [r for r in state.reasons(sid) if r.startswith(PROHIBITED_PREFIXES)]
        if reasons and sid not in snap.get("retired", []):
            prohibited[sid] = reasons
    return {"label": label, "valid": not problems and not prohibited, "problems": problems[:50],
            "problem_count": len(problems), "now_ineligible": prohibited,
            "note": "Sources that are now ineligible stay excluded by the retrieval filter; a snapshot containing "
                    "them cannot be activated until they are retired in a new snapshot."}


def activate(label: str, *, actor: str, approval: dict, directory: Path = SNAPSHOT_DIR, rollback: bool = False,
             eligibility: E.EligibilityState | None = None) -> dict:
    event = "rolled_back" if rollback else "activated"
    if not approval or approval.get("approved") is not True or not approval.get("review_ref"):
        _log({"event": "activation_refused", "label": label, "actor": actor, "reason": "no approved review"},
             directory)
        raise SnapshotError("activation and rollback require an approved review reference")
    if actor in (approval.get("reviewers") or []):
        raise SnapshotError("separation of duties: the activating person cannot be an approving reviewer")
    try:
        result = validate(label, directory=directory, eligibility=eligibility)
    except SnapshotError as exc:
        _log({"event": "activation_failed", "label": label, "actor": actor, "reason": str(exc)}, directory)
        raise
    if not result["valid"]:
        _log({"event": "activation_failed", "label": label, "actor": actor,
              "reason": f"{result['problem_count']} integrity problems, {len(result['now_ineligible'])} now "
                        "ineligible sources", "previous_active": activation_log(directory)["active"]}, directory)
        raise SnapshotError("snapshot failed validation; the previously active snapshot stays in force")
    prev = activation_log(directory)["active"]
    return _log({"event": event, "label": label, "actor": actor, "review_ref": approval["review_ref"],
                 "previous_active": prev, "cache_invalidation": "required"}, directory)


__all__ = ["create", "validate", "activate", "activation_log", "SnapshotError", "MANIFEST_DIR"]
