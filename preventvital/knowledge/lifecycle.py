"""
Phase 18: evidence lifecycle for the acquired corpus.

The corpus (knowledge/corpus), the manifests and the acquisition log are the evidence of record; the database
registry and the vector index are rebuilt from them. This module adds the lifecycle checks that sit between
acquisition and clinical review. None of them changes clinical content and none of them decides anything clinical:

  integrity      every acquired file matches its logged checksum, manifest identity and licence (verify_corpus),
                 and parses as an ingestible document
  duplicates     exact (same normalised text), near (MinHash over word 5-grams, Jaccard estimate) and identifier
                 duplicates (same DOI, PMID or PMCID on two records)
  superseded     explicit `supersedes` links, several versions in one `guideline_series`, and same-publisher
                 documents with near-identical titles but different dates -> candidates for a reviewer
  retraction     PubMed publication types of every record with a PMID ("Retracted Publication",
                 "Retraction of Publication", "Expression of Concern"); the check is dated and repeatable
  conflicts      numeric statements about the same quantity (diagnostic thresholds, BMI and waist cut-offs) that
                 differ between sources. They are classified only as `geography_differs` (likely an applicability
                 difference, e.g. Asian BMI cut-offs) or `unresolved`; both go to the clinical review queue.
                 No conflict is resolved here, and no language model is used.
  retirement     knowledge/lifecycle/retired.json lists retired sources with a reason; retired sources are kept on
                 disk for provenance but are excluded from import, from coverage and (via tombstone) from the index
  snapshots      a content-addressed record of every corpus file, manifest and the log, so a corpus state can be
                 reproduced, verified and compared; registry rollback is KnowledgeService.rollback
"""

from __future__ import annotations

import hashlib
import json
import re
import zlib
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .corpus import CORPUS_DIR, LOG_PATH, MANIFEST_DIR, SourceRecord, corpus_files, load_manifests, verify_corpus
from .documents import normalize_text

LIFECYCLE_DIR = CORPUS_DIR.parent / "lifecycle"
RETIRED_PATH = LIFECYCLE_DIR / "retired.json"
SNAPSHOT_DIR = CORPUS_DIR.parent / "snapshots"
RETIREMENT_REASONS = (
    "superseded",
    "retracted",
    "withdrawn_by_publisher",
    "licence_withdrawn",
    "duplicate",
    "clinical_review_rejected",
)
NEAR_DUPLICATE_JACCARD = 0.8


class LifecycleError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ loading
def load_docs(paths: list[Path] | None = None) -> list[dict]:
    out = []
    for p in paths if paths is not None else corpus_files():
        d = json.loads(p.read_text())
        d["_path"] = p
        d["_source_id"] = p.name.split("--", 1)[0]
        out.append(d)
    return out


def doc_text(d: dict) -> str:
    return normalize_text("\n".join(s["text"] for s in d["sections"]))


# ------------------------------------------------------------------------------------------------ retirement
@dataclass(frozen=True)
class Retirement:
    source_id: str
    reason: str
    retired_on: str
    note: str
    superseded_by: str | None = None


def load_retired(path: Path = RETIRED_PATH) -> dict[str, Retirement]:
    if not path.exists():
        return {}
    return _parse_retired(json.loads(path.read_text()))


def _parse_retired(data: dict) -> dict[str, Retirement]:
    out: dict[str, Retirement] = {}
    for i, raw in enumerate(data.get("retired", [])):
        try:
            r = Retirement(
                raw["source_id"], raw["reason"], raw["retired_on"], raw["note"], raw.get("superseded_by")
            )
        except (KeyError, TypeError) as exc:
            raise LifecycleError(f"retired.json entry {i + 1} is incomplete") from exc
        if r.reason not in RETIREMENT_REASONS:
            raise LifecycleError(f"retired.json entry {i + 1}: unknown reason {r.reason}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.retired_on) or len(r.note.strip()) < 10:
            raise LifecycleError(f"retired.json entry {i + 1}: needs a retired_on date and a note")
        if r.reason == "superseded" and not r.superseded_by:
            raise LifecycleError(f"retired.json entry {i + 1}: a superseded source names what supersedes it")
        if r.source_id in out:
            raise LifecycleError(f"retired.json lists {r.source_id} twice")
        out[r.source_id] = r
    return out


def retire(source_id: str, reason: str, note: str, *, superseded_by: str | None = None,
           today: str | None = None, path: Path = RETIRED_PATH, records: list[SourceRecord] | None = None) -> dict:
    """Add a retirement entry. The corpus file stays on disk; import, coverage and the index exclude it."""
    records = records if records is not None else load_manifests()
    known = {r.source_id for r in records}
    if source_id not in known:
        raise LifecycleError(f"unknown source {source_id}")
    if superseded_by is not None and superseded_by not in known:
        raise LifecycleError(f"unknown superseding source {superseded_by}")
    if reason not in RETIREMENT_REASONS:
        raise LifecycleError(f"reason must be one of {', '.join(RETIREMENT_REASONS)}")
    current = load_retired(path)
    if source_id in current:
        raise LifecycleError(f"{source_id} is already retired")
    data = json.loads(path.read_text()) if path.exists() else {"retired": []}
    entry = {"source_id": source_id, "reason": reason, "retired_on": today or date.today().isoformat(),
             "note": note.strip(), "superseded_by": superseded_by}
    data["retired"].append(entry)
    _parse_retired(data)  # validate before writing: a rejected entry never reaches the file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return entry


def active_corpus_files(path: Path = RETIRED_PATH) -> list[Path]:
    retired = load_retired(path)
    return [p for p in corpus_files() if p.name.split("--", 1)[0] not in retired]


# ------------------------------------------------------------------------------------------------ duplicates
_PRIME = (1 << 61) - 1
_PERMS = 64


def _shingles(text: str, k: int = 5) -> set[int]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < k:
        return {zlib.crc32(" ".join(words).encode())} if words else set()
    return {zlib.crc32(" ".join(words[i : i + k]).encode()) for i in range(len(words) - k + 1)}


def _minhash(sh: set[int]) -> tuple[int, ...]:
    import random

    rnd = random.Random(18)  # fixed seed: signatures are reproducible
    params = [(rnd.randrange(1, _PRIME), rnd.randrange(0, _PRIME)) for _ in range(_PERMS)]
    if not sh:
        return tuple([0] * _PERMS)
    return tuple(min((a * x + b) % _PRIME for x in sh) for a, b in params)


def find_duplicates(docs: list[dict] | None = None, records: list[SourceRecord] | None = None) -> dict:
    docs = docs if docs is not None else load_docs()
    records = records if records is not None else load_manifests()
    # exact
    by_hash: dict[str, list[str]] = defaultdict(list)
    texts = {}
    for d in docs:
        t = doc_text(d)
        texts[d["_source_id"]] = t
        by_hash[hashlib.sha256(t.encode()).hexdigest()].append(d["_source_id"])
    exact = [sorted(v) for v in by_hash.values() if len(v) > 1]
    # near: MinHash + banding (16 bands x 4 rows), then exact Jaccard on candidate pairs
    shingles = {sid: _shingles(t) for sid, t in texts.items()}
    sigs = {sid: _minhash(sh) for sid, sh in shingles.items()}
    buckets: dict[tuple, list[str]] = defaultdict(list)
    for sid, sig in sigs.items():
        for band in range(16):
            buckets[(band, sig[band * 4 : band * 4 + 4])].append(sid)
    pairs = set()
    for members in buckets.values():
        if 1 < len(members) < 50:
            for i, a in enumerate(members):
                for b in members[i + 1 :]:
                    pairs.add(tuple(sorted((a, b))))
    exact_pairs = {tuple(sorted((g[i], g[j]))) for g in exact for i in range(len(g)) for j in range(i + 1, len(g))}
    near = []
    for a, b in sorted(pairs - exact_pairs):
        sa, sb = shingles[a], shingles[b]
        if not sa or not sb:
            continue
        jac = len(sa & sb) / len(sa | sb)
        if jac >= NEAR_DUPLICATE_JACCARD:
            near.append({"sources": [a, b], "jaccard": round(jac, 3)})
    # identifiers
    ident: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in records:
        for kind in ("doi", "pmid", "pmcid"):
            v = getattr(r, kind)
            if v:
                ident[(kind, v.lower())].append(r.source_id)
    identifiers = [{"identifier": f"{k}:{v}", "sources": sorted(s)}
                   for (k, v), s in sorted(ident.items()) if len(s) > 1]
    return {"exact": exact, "near": near, "identifiers": identifiers, "documents": len(docs)}


# ------------------------------------------------------------------------------------------------ superseded
def _title_key(t: str) -> set[str]:
    stop = {"the", "of", "and", "for", "in", "a", "an", "to", "on", "with", "guidelines", "guideline"}
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in stop and not w.isdigit()}


def superseded_candidates(records: list[SourceRecord] | None = None) -> list[dict]:
    records = records if records is not None else load_manifests()
    by_id = {r.source_id: r for r in records}
    out = []
    for r in records:
        for old in r.supersedes:
            out.append({"kind": "declared", "newer": r.source_id, "older": old, "known": old in by_id})
    series: dict[str, list[SourceRecord]] = defaultdict(list)
    for r in records:
        if r.guideline_series:
            series[r.guideline_series].append(r)
    for name, group in sorted(series.items()):
        if len(group) > 1:
            ordered = sorted(group, key=lambda r: r.publication_date or "")
            out.append({"kind": "series_versions", "series": name, "sources": [r.source_id for r in ordered],
                        "dates": [r.publication_date for r in ordered], "newest": ordered[-1].source_id})
    # same publisher, near-identical title, different dates (possible new edition)
    acquired = [r for r in records if r.doc_key and r.publication_date]
    by_org: dict[str, list[SourceRecord]] = defaultdict(list)
    for r in acquired:
        by_org[r.organization].append(r)
    for org, group in by_org.items():
        keys = [(r, _title_key(r.title)) for r in group]
        for i, (a, ka) in enumerate(keys):
            for b, kb in keys[i + 1 :]:
                if not ka or not kb or a.publication_date[:4] == b.publication_date[:4]:
                    continue
                sim = len(ka & kb) / len(ka | kb)
                if sim >= 0.85:
                    older, newer = sorted((a, b), key=lambda r: r.publication_date)
                    out.append({"kind": "possible_new_edition", "organization": org, "older": older.source_id,
                                "newer": newer.source_id, "title_similarity": round(sim, 2)})
    return out


# ------------------------------------------------------------------------------------------------ retraction
RETRACTION_TYPES = {"retracted publication", "retraction of publication", "expression of concern"}


def retraction_check(records: list[SourceRecord] | None = None, *, fetch_json=None, batch: int = 150,
                     today: str | None = None) -> dict:
    """Query PubMed publication types for every record with a PMID. `fetch_json(url) -> dict` is injectable."""
    records = records if records is not None else load_manifests()
    if fetch_json is None:
        from .acquisition import fetch

        def fetch_json(url):
            return json.loads(fetch(url, expect="json").data)

    pmids = sorted({r.pmid for r in records if r.pmid})
    flagged, checked, errors = [], 0, []
    for i in range(0, len(pmids), batch):
        part = pmids[i : i + batch]
        url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id="
               + ",".join(part))
        try:
            res = fetch_json(url).get("result", {})
        except Exception as exc:  # noqa: BLE001 - recorded, never fatal
            errors.append({"pmids": part, "error": type(exc).__name__})
            continue
        for pmid in part:
            item = res.get(pmid)
            if not isinstance(item, dict):
                errors.append({"pmids": [pmid], "error": "missing_from_response"})
                continue
            checked += 1
            types = {str(t).lower() for t in item.get("pubtype") or []}
            hit = sorted(types & RETRACTION_TYPES)
            if hit:
                flagged.append({"pmid": pmid, "publication_types": hit,
                                "sources": sorted(r.source_id for r in records if r.pmid == pmid)})
    return {"checked_on": today or date.today().isoformat(), "pmids": len(pmids), "checked": checked,
            "flagged": flagged, "errors": errors}


# ------------------------------------------------------------------------------------------------ conflicts
_SENT = re.compile(r"(?<=[.!?;])\s+|\n+")
# concept -> (sentence must match, value pattern). Values are compared as printed; nothing is converted or judged.
CONFLICT_CONCEPTS: dict[str, tuple[str, str]] = {
    "bmi_overweight_cutoff": (r"\boverweight\b.{0,80}\b(bmi|body mass index)\b|\b(bmi|body mass index)\b.{0,80}\boverweight\b",
                              r"\b(2[2-6](?:\.\d)?|2[2-6]\.0)\b"),
    "bmi_obesity_cutoff": (r"\bobes(e|ity)\b.{0,80}\b(bmi|body mass index)\b|\b(bmi|body mass index)\b.{0,80}\bobes",
                           r"\b(2[4-9]|3[0-2])(?:\.\d)?\b"),
    "waist_circumference_cutoff": (r"\bwaist\b.{0,60}\b(cm|centimet|inch)", r"\b(\d{2,3})\s*(?:cm|centimet|inch)"),
    "hypertension_threshold": (r"(high blood pressure|hypertension).{0,80}(diagnos|defined|is|means|≥|>=)",
                               r"\b(1[2-6]0)\s*/\s*([7-9]0|100)\b"),
    "hba1c_diabetes_threshold": (r"\b(a1c|hba1c|glycated)\b.{0,80}\bdiabet", r"\b(6\.[0-9]|[5-7])\s*(?:%|percent)"),
    "fasting_glucose_diabetes_threshold": (r"\bfasting\b.{0,80}\bdiabet|\bdiabet.{0,80}\bfasting\b",
                                           r"\b(1[01][0-9]|12[0-9]|126)\s*mg/?dl"),
}


def _norm_value(v: str) -> str:
    """Formatting only (case, spaces, 'percent', trailing .0); the number itself is never changed."""
    v = re.sub(r"\s+", "", v.lower()).replace("percent", "%").replace("centimetres", "cm").replace("centimeters", "cm")
    return re.sub(r"(?<=\d)\.0(?=\D|$)", "", v)


def conflict_candidates(docs: list[dict] | None = None, retired: dict | None = None) -> list[dict]:
    docs = docs if docs is not None else load_docs()
    retired = retired if retired is not None else load_retired()
    found: dict[str, list[dict]] = defaultdict(list)
    for d in docs:
        if d["_source_id"] in retired:
            continue
        meta = d["metadata"]
        geo = sorted(meta["extra"].get("geography") or [])
        for sec in d["sections"]:
            for sent in _SENT.split(sec["text"]):
                if len(sent) > 400:
                    continue
                for concept, (ctx, val) in CONFLICT_CONCEPTS.items():
                    if re.search(ctx, sent, re.I):
                        vals = sorted({_norm_value(m.group(0)) for m in re.finditer(val, sent, re.I)})
                        if vals:
                            found[concept].append({"source_id": d["_source_id"], "doc_key": meta["doc_key"],
                                                   "geography": geo, "values": vals, "sentence": sent.strip()[:300]})
    out = []
    for concept, rows in sorted(found.items()):
        by_value: dict[str, set[str]] = defaultdict(set)
        geo_by_value: dict[str, set[str]] = defaultdict(set)
        for r in rows:
            key = " | ".join(r["values"])
            by_value[key].add(r["source_id"])
            geo_by_value[key].update(r["geography"])
        if len(by_value) < 2:
            continue
        geos = [frozenset(g) for g in geo_by_value.values()]
        disjoint = all(not (a & b) for i, a in enumerate(geos) for b in geos[i + 1 :])
        out.append({
            "concept": concept,
            "classification": "geography_differs" if disjoint else "unresolved",
            "value_groups": [{"values": k, "sources": sorted(v), "geography": sorted(geo_by_value[k])}
                             for k, v in sorted(by_value.items())],
            "statements": rows[:12],
            "resolution": "clinical_review_required",
        })
    return out


# ------------------------------------------------------------------------------------------------ snapshots
def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_snapshot(label: str, *, today: str | None = None) -> dict:
    retired = load_retired()
    files = {str(p.relative_to(CORPUS_DIR.parent.parent)): _sha(p) for p in corpus_files()}
    manifests = {str(p.relative_to(CORPUS_DIR.parent.parent)): _sha(p) for p in sorted(MANIFEST_DIR.glob("*.json"))}
    body = {"label": label, "created": today or date.today().isoformat(), "corpus_files": files,
            "manifests": manifests, "retired": sorted(retired)}
    body["snapshot_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def write_snapshot(label: str, *, today: str | None = None, directory: Path = SNAPSHOT_DIR) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,60}", label):
        raise LifecycleError("snapshot labels are lowercase slugs")
    snap = build_snapshot(label, today=today)
    path = directory / f"{label}.json"
    if path.exists():
        raise LifecycleError(f"snapshot {label} already exists; snapshots are immutable")
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snap, indent=1, sort_keys=True) + "\n")
    return path


def compare_snapshot(path: Path) -> dict:
    """Compare the current corpus with a snapshot: which files were added, removed or changed."""
    snap = json.loads(path.read_text())
    body = {k: v for k, v in snap.items() if k != "snapshot_sha256"}
    intact = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() == snap.get("snapshot_sha256")
    now = build_snapshot(snap["label"], today=snap["created"])
    old, new = snap["corpus_files"], now["corpus_files"]
    return {
        "snapshot_intact": intact,
        "added": sorted(set(new) - set(old)),
        "removed": sorted(set(old) - set(new)),
        "changed": sorted(k for k in set(old) & set(new) if old[k] != new[k]),
        "manifests_changed": sorted(k for k in set(snap["manifests"]) | set(now["manifests"])
                                    if snap["manifests"].get(k) != now["manifests"].get(k)),
        "matches": intact and old == new and snap["manifests"] == now["manifests"]
        and snap["retired"] == now["retired"],
    }


# ------------------------------------------------------------------------------------------------ report + queue
def integrity(records: list[SourceRecord] | None = None) -> dict:
    from .corpus_import import check_import_document
    from .documents import DocumentError, load_document

    records = records if records is not None else load_manifests()
    rep = verify_corpus(records, base=CORPUS_DIR, log_path=LOG_PATH)
    unparsable = []
    for p in corpus_files():
        raw = p.read_bytes()
        try:
            check_import_document(json.loads(raw))
            load_document(raw, p.name, None)
        except (DocumentError, ValueError) as exc:
            unparsable.append({"file": p.name, "error": str(exc)[:120]})
    rep["unparsable"] = unparsable
    return rep


def review_queue_items(report: dict) -> list[dict]:
    """Governance-only review items for the existing assurance review queue (no patient data, no decisions)."""
    items = []
    for c in report.get("conflicts", []):
        items.append({"item_type": "claim", "ref": f"conflict:{c['concept']}",
                      "title": f"Evidence conflict to review: {c['concept'].replace('_', ' ')} ({c['classification']})",
                      "content": {"kind": "evidence_conflict", **{k: c[k] for k in ("concept", "classification",
                                                                                    "value_groups", "resolution")},
                                  "statements": [{k: s[k] for k in ("source_id", "values", "sentence")}
                                                 for s in c["statements"]]}})
    for s in report.get("superseded", []):
        ref = s.get("series") or f"{s.get('older')}->{s.get('newer')}"
        items.append({"item_type": "document", "ref": f"superseded:{ref}"[:200],
                      "title": f"Possible superseded evidence: {ref}"[:300], "content": {"kind": "superseded", **s}})
    for r in (report.get("retraction") or {}).get("flagged", []):
        items.append({"item_type": "document", "ref": f"retraction:{r['pmid']}",
                      "title": f"PubMed flags PMID {r['pmid']}: {', '.join(r['publication_types'])}",
                      "content": {"kind": "retraction_signal", **r}})
    dup = report.get("duplicates", {})
    for g in dup.get("exact", []) + [n["sources"] for n in dup.get("near", [])]:
        items.append({"item_type": "document", "ref": "duplicate:" + "+".join(g)[:180],
                      "title": "Duplicate evidence: " + ", ".join(g)[:280],
                      "content": {"kind": "duplicate", "sources": g}})
    return items


def enqueue(s, user_id: str, items: list[dict]) -> dict:
    """Create open review items in the assurance queue (item versions increment; nothing is approved here)."""
    from ..assurance.service import create_review_item

    created = 0
    for it in items:
        create_review_item(s, user_id, {**it, "required_reviewers": 2})
        created += 1
    return {"created": created}


def lifecycle_report(*, with_retraction: bool = False, fetch_json=None) -> dict:
    records = load_manifests()
    docs = load_docs()
    retired = load_retired()
    rep = {
        "integrity": integrity(records),
        "duplicates": find_duplicates(docs, records),
        "superseded": superseded_candidates(records),
        "conflicts": conflict_candidates(docs, retired),
        "retired": [r.__dict__ for r in retired.values()],
    }
    if with_retraction:
        rep["retraction"] = retraction_check(records, fetch_json=fetch_json)
    return rep
