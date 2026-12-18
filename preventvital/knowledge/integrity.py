"""
Phase 18B (I06, I13): duplicate analysis and corpus / index integrity.

Integrity manifest (knowledge/lifecycle/integrity_manifest.json) records, for every acquired corpus file:
  source_sha256      checksum of the original downloaded bytes (logged at acquisition)
  processed_sha256   checksum of the processed corpus file as committed
  chunk_text_sha256  the ordered chunk text hashes the ingestion pipeline produces from it (chunk provenance: a chunk
                     id is sha256(doc_key|version|seq|text_sha)[:32], so the text hashes pin every future chunk id)
  manifest_sha256    a self-hash over the whole manifest; a manifest that does not verify is rejected

`verify(...)` recomputes everything and reports modified, added and removed files, chunk drift and manifest
tampering; `quarantine_altered(...)` puts every altered source in quarantine (excluded from retrieval) until a reviewer
re-verifies it. `index_integrity(s)` re-hashes every chunk stored in the registry. Downloaded content is treated as
untrusted throughout: parsing goes through the existing document loader (size, type and entity limits) and
instruction-like text is flagged at ingestion and never retrieved (KnowledgeService.FLAG_INSTRUCTION).

Duplicates extend lifecycle.find_duplicates (exact normalised-text, MinHash near-duplicate, DOI/PMID/PMCID) with
processed-file SHA-256 duplicates, optional semantic-similarity *candidates* (embedding cosine; review only) and
version relationships (near-identical text in one guideline family or with different publication dates is a version,
not a duplicate). Nothing is deleted automatically; retirement goes through lifecycle.retire with a reason.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from .corpus import CORPUS_DIR, corpus_files, load_manifests
from .documents import DocumentError, chunk_sections, load_document
from .eligibility import LIFECYCLE_DIR, quarantine

MANIFEST_PATH = LIFECYCLE_DIR / "integrity_manifest.json"
SEMANTIC_CANDIDATE_COSINE = 0.95  # [SPEC] review threshold only; never a deletion rule
ROOT = CORPUS_DIR.parent.parent


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def file_entry(path: Path, *, target: int = 700, maximum: int = 1100) -> dict:
    raw = path.read_bytes()
    meta = json.loads(raw)["metadata"]
    entry = {"doc_key": meta["doc_key"], "source_id": meta["extra"].get("source_id"),
             "source_sha256": meta["extra"].get("source_sha256"), "processed_sha256": _sha(raw), "bytes": len(raw)}
    try:
        loaded = load_document(raw, path.name, None)
        entry["chunk_text_sha256"] = [_sha(d.text.encode()) for d in chunk_sections(loaded.sections, target, maximum)]
    except (DocumentError, ValueError) as exc:
        entry["parse_error"] = str(exc)[:120]
        entry["chunk_text_sha256"] = []
    return entry


def build_manifest(files: list[Path] | None = None, *, today: str | None = None) -> dict:
    files = files if files is not None else corpus_files()
    body = {"_about": "Phase 18B integrity manifest; see docs/security/MEDICAL_SOURCE_INTEGRITY.md",
            "created": today or date.today().isoformat(), "chunking": {"target": 700, "maximum": 1100},
            "files": {str(p.relative_to(ROOT)): file_entry(p) for p in files}}
    body["manifest_sha256"] = _manifest_hash(body)
    return body


def _manifest_hash(body: dict) -> str:
    return _sha(json.dumps({k: v for k, v in body.items() if k != "manifest_sha256"}, sort_keys=True).encode())


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or "files" not in data or data.get("manifest_sha256") != _manifest_hash(data):
        raise ValueError("integrity manifest is invalid or has been modified")
    return data


def verify(manifest: dict | None = None, files: list[Path] | None = None) -> dict:
    try:
        manifest = manifest if manifest is not None else load_manifest()
    except (OSError, ValueError) as exc:
        return {"ok": False, "manifest_valid": False, "error": str(exc), "modified": [], "added": [], "removed": []}
    if manifest.get("manifest_sha256") != _manifest_hash(manifest):
        return {"ok": False, "manifest_valid": False, "error": "manifest self-hash mismatch", "modified": [],
                "added": [], "removed": []}
    files = files if files is not None else corpus_files()
    now = {str(p.relative_to(ROOT)): p for p in files}
    old = manifest["files"]
    modified, chunk_drift = [], []
    for rel in sorted(set(now) & set(old)):
        raw = now[rel].read_bytes()
        if _sha(raw) != old[rel]["processed_sha256"]:
            cur = file_entry(now[rel])
            modified.append({"file": rel, "source_id": old[rel]["source_id"],
                             "source_sha256_changed": cur["source_sha256"] != old[rel]["source_sha256"]})
            if cur["chunk_text_sha256"] != old[rel]["chunk_text_sha256"]:
                chunk_drift.append(rel)
    added, removed = sorted(set(now) - set(old)), sorted(set(old) - set(now))
    return {"ok": not (modified or added or removed), "manifest_valid": True, "checked": len(now),
            "modified": modified, "chunk_drift": chunk_drift, "added": added, "removed": removed,
            "manifest_created": manifest.get("created")}


def quarantine_altered(report: dict, *, today: str | None = None, path: Path | None = None) -> list[dict]:
    out = []
    for m in report.get("modified", []):
        if m.get("source_id"):
            kw = {"path": path} if path else {}
            out.append(quarantine(m["source_id"], "integrity_failure",
                                  f"processed file {m['file']} no longer matches the integrity manifest",
                                  evidence=m, today=today, **kw))
    return out


def index_integrity(s) -> dict:
    """Re-hash every chunk held by the registry and compare with its stored text hash."""
    from sqlalchemy import select

    from .models import KnowledgeChunk

    bad, n = [], 0
    for c in s.scalars(select(KnowledgeChunk)):
        n += 1
        if _sha(c.text.encode()) != c.text_sha:
            bad.append(c.id)
    return {"chunks": n, "mismatched": bad[:50], "mismatched_count": len(bad), "ok": not bad}


# ------------------------------------------------------------------------------------------------ duplicates
def duplicate_report(docs: list[dict] | None = None, records=None, *, embed_fn=None) -> dict:
    from .lifecycle import _title_key, find_duplicates, load_docs

    docs = docs if docs is not None else load_docs()
    records = records if records is not None else load_manifests()
    base = find_duplicates(docs, records)
    by_sid = {r.source_id: r for r in records}
    # processed-file duplicates
    by_file: dict[str, list[str]] = defaultdict(list)
    for d in docs:
        by_file[_sha(json.dumps(d["sections"], sort_keys=True).encode())].append(d["_source_id"])
    file_dups = [sorted(v) for v in by_file.values() if len(v) > 1]

    def version_pair(a: str, b: str) -> str | None:
        ra, rb = by_sid.get(a), by_sid.get(b)
        if not ra or not rb:
            return None
        if ra.guideline_series and ra.guideline_series == rb.guideline_series:
            return "same_guideline_family"
        if ra.publication_date and rb.publication_date and ra.publication_date[:4] != rb.publication_date[:4] \
                and _title_key(ra.title) & _title_key(rb.title):
            return "different_publication_years"
        return None

    versions, near = [], []
    for n in base["near"]:
        rel = version_pair(*n["sources"])
        (versions if rel else near).append({**n, "relationship": rel} if rel else n)
    semantic = []
    if embed_fn is not None:
        import numpy as np

        ids = [d["_source_id"] for d in docs]
        texts = [" ".join(s["text"] for s in d["sections"])[:4000] for d in docs]
        vecs = np.asarray(embed_fn(texts), dtype=float)
        vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
        known = {tuple(sorted(n["sources"])) for n in base["near"]} | {
            tuple(sorted((g[i], g[j]))) for g in base["exact"] for i in range(len(g)) for j in range(i + 1, len(g))}
        sims = vecs @ vecs.T
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                if sims[i, j] >= SEMANTIC_CANDIDATE_COSINE and tuple(sorted((ids[i], ids[j]))) not in known:
                    semantic.append({"sources": sorted((ids[i], ids[j])), "cosine": round(float(sims[i, j]), 3),
                                     "action": "review_only"})
    in_groups = {s for g in base["exact"] + file_dups for s in g[1:]}
    return {"documents": len(docs), "exact_normalised_text": base["exact"], "processed_file_sha256": file_dups,
            "identifier": base["identifiers"], "near_duplicates": near, "version_relationships": versions,
            "semantic_candidates": semantic[:200], "semantic_checked": embed_fn is not None,
            "unique_documents_estimate": len(docs) - len(in_groups),
            "policy": "Nothing is deleted automatically. Exact duplicates are retired with reason 'duplicate' after "
                      "review; near and semantic candidates go to the review queue; version relationships are kept."}
