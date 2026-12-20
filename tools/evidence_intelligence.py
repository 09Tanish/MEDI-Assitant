"""
Phase 18B: evidence-intelligence command line (governance only; nothing here approves, activates or resolves).

  build               regenerate the derived governance files from the corpus and register:
                        knowledge/evidence/evidence_classification.json   (I01)
                        knowledge/evidence/guideline_registry.json        (I02; new versions added as candidates,
                                                                           states and history preserved)
                        knowledge/evidence/conflict_registry.json         (I03; analysis refreshed, workflow kept)
                        knowledge/evidence/applicability_summary.json     (I04)
                        knowledge/evidence/duplicate_report.json          (I06)
                        knowledge/evidence/evidence_intelligence_report.json (dashboard summary)
  build --check       exit 1 if any derived file is stale (CI)
  integrity           verify the corpus against knowledge/lifecycle/integrity_manifest.json (exit 1 on failure);
                      --quarantine puts altered sources in quarantine; --rebuild writes a new manifest (only after
                      a reviewed corpus change)
  retraction-monitor  one live check of PubMed, Crossref (incl. Retraction Watch) and Europe PMC (I05)
  retraction-schedule scheduler tick (Phase 18C): runs the check only when due; alerts; verifies quarantines
  snapshot create|validate <label>

Usage: PYTHONPATH=. python tools/evidence_intelligence.py build [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.knowledge import applicability as A  # noqa: E402
from preventvital.knowledge import conflicts as C  # noqa: E402
from preventvital.knowledge import eligibility as E  # noqa: E402
from preventvital.knowledge import evidence_quality as Q  # noqa: E402
from preventvital.knowledge import guidelines as G  # noqa: E402
from preventvital.knowledge import integrity as I  # noqa: E402
from preventvital.knowledge.corpus import load_manifests  # noqa: E402
from preventvital.knowledge.lifecycle import conflict_candidates, load_docs, load_retired  # noqa: E402

EV = E.EVIDENCE_DIR
# The classification date is pinned so that `--check` is reproducible; bump it deliberately with the corpus.
CLASSIFIED_ON = date(2026, 12, 18)
BUILT_ON = "2026-12-18"


def dumps(data) -> str:
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False, default=str) + "\n"


def derived() -> dict[Path, str]:
    records = load_manifests()
    docs = load_docs()
    retired = load_retired()
    classification = Q.classify_all(records, today=CLASSIFIED_ON)
    reg = G.detect(records, G.load_registry(), today=BUILT_ON)["registry"]
    meta = {r["source_id"]: r for r in classification["records"]}
    built = C.build(conflict_candidates(docs, retired), meta)
    conf = C.merge(C.load_registry(), built, today=BUILT_ON)
    study_type = {r.source_id: r.study_type for r in records}
    profiles = [A.profile_from_metadata(d["_source_id"], d["metadata"]["extra"],
                                        content_kind=study_type.get(d["_source_id"]))
                for d in docs if d["_source_id"] not in retired]
    appl = {"generated": BUILT_ON, **A.coverage_summary(profiles),
            "note": "Counts of sources whose register metadata states something about each dimension. Everything "
                    "else is unknown applicability and is reported as unknown, never assumed."}
    dup = I.duplicate_report(docs, records)
    state_counts: dict[str, int] = {}
    for f in reg["families"]:
        for v in f["versions"]:
            state_counts[v["status"]] = state_counts.get(v["status"], 0) + 1
    files = {
        EV / "evidence_classification.json": dumps(classification),
        E.GUIDELINE_REGISTRY_PATH: dumps(reg),
        C.REGISTRY_PATH: dumps(conf),
        EV / "applicability_summary.json": dumps(appl),
        EV / "duplicate_report.json": dumps(dup),
    }
    ill = illustration_mapping([d for d in docs if d["_source_id"] not in retired])
    files[EV / "illustration_mapping.json"] = dumps(ill)
    rep = report(classification, reg, conf, appl, dup)
    rep["illustrations"] = {k: v for k, v in ill.items() if k not in ("rows", "rule")}
    files[EV / "evidence_intelligence_report.json"] = dumps(rep)
    return files


ALLOWED_ILLUSTRATION_LICENCES = {"CC BY 3.0", "CC BY 4.0", "CC BY-SA 3.0", "CC BY-SA 4.0", "Public domain", "CC0"}


def illustration_mapping(docs: list[dict]) -> dict:
    """I11: map every illustration to concepts, biomarkers and evidence; exact vs broader; production eligibility."""
    from preventvital.knowledge.profiles import condition_profiles

    reg = json.loads((ROOT / "assets" / "illustrations" / "sources.json").read_text())["assets"]
    profiles = condition_profiles()
    v2 = json.loads((ROOT / "knowledge" / "terminology" / "terminology_v2.json").read_text(encoding="utf-8"))
    term_ids = {t["id"] for t in v2["terms"]}
    by_topic: dict[str, list[str]] = {}
    for d in docs:
        for t in d["metadata"]["extra"].get("topics") or []:
            by_topic.setdefault(t, []).append(d["metadata"]["doc_key"])
    rows, broader_all = [], set()
    for a in sorted(reg, key=lambda x: x["id"]):
        exact, broader = [], []
        for cid, prof in profiles.items():
            if cid in a["topics"]:
                exact.append(cid)
            elif set(a["topics"]) & set(prof["topics"]):
                broader.append(cid)
        broader_all.update(broader)
        evidence = sorted({k for t in a["topics"] + a["biomarkers"] for k in by_topic.get(t, [])})
        licence_ok = a["license"] in ALLOWED_ILLUSTRATION_LICENCES
        decorative = a["kind"] in ("decorative", "icon")
        reviewed = a["clinical_review_status"] == "approved"
        rows.append({
            "id": a["id"], "kind": a["kind"], "concept_ids_exact": sorted(exact),
            "concept_ids_broader": sorted(broader)[:12], "broader_count": len(broader),
            "terminology_ids": sorted(set(a["topics"]) & term_ids), "biomarker_ids": a["biomarkers"],
            "evidence_doc_keys_sample": evidence[:5], "evidence_doc_count": len(evidence),
            "population": "not population-specific (anatomical illustration)" if not decorative else None,
            "licence": a["license"], "licence_allowed": licence_ok,
            "share_alike": a["license"].startswith("CC BY-SA"), "modification_permitted": a["modification_permitted"],
            "source_host": a["source_page"].split("/")[2], "servier": "servier" in a["source_page"].lower(),
            "alt_text_present": bool(a.get("alt")) or decorative, "clinical_review_status": a["clinical_review_status"],
            "production_status": ("decorative_allowed" if decorative else "eligible" if reviewed and licence_ok
                                  else "blocked_not_clinically_reviewed" if licence_ok else "blocked_licence"),
            "allowed_contexts": ["condition_education_topic", "biomarker_education"],
            "forbidden_contexts": ["personal_result_flag", "risk_or_score", "diagnosis_suggestion"],
        })
    mapped_conditions = sorted({c for r in rows for c in r["concept_ids_exact"]})
    return {"generated": BUILT_ON, "illustrations": len(rows), "conditions": len(profiles),
            "conditions_with_exact_illustration": len(mapped_conditions),
            "conditions_with_only_broader_association": len(broader_all - set(mapped_conditions)),
            "illustrations_with_exact_concept": sum(1 for r in rows if r["concept_ids_exact"]),
            "illustrations_with_biomarker": sum(1 for r in rows if r["biomarker_ids"]),
            "illustrations_unmapped": sum(1 for r in rows if not (r["concept_ids_exact"] or r["biomarker_ids"]
                                                                   or r["terminology_ids"])),
            "production_status": _count(r["production_status"] for r in rows),
            "licences": _count(r["licence"] for r in rows), "servier_assets": sum(r["servier"] for r in rows),
            "rule": "Exact = an illustration topic tag equals the condition id. Broader = the illustration shares a "
                    "topic with the condition profile (e.g. 'heart') and is NOT used for automatic display. Mappings "
                    "are not forced: conditions without an exact illustration stay unmapped. Unreviewed anatomical "
                    "illustrations stay blocked from production (research_labelled builds only).",
            "rows": rows}


def report(classification, reg, conf, appl, dup) -> dict:
    from preventvital.knowledge.corpus import corpus_files

    quarantine = json.loads(E.QUARANTINE_PATH.read_text()) if E.QUARANTINE_PATH.exists() else {}
    monitor_path = E.LIFECYCLE_DIR / "retraction_monitor_state.json"
    monitor = json.loads(monitor_path.read_text()) if monitor_path.exists() else None
    recs = classification["records"]
    acquired = [r for r in recs if r["doc_key"]]
    return {
        "generated": BUILT_ON,
        "classification_version": classification["classification_version"],
        "sources": {"register_records": len(recs), "acquired": len(acquired), "corpus_files": len(corpus_files()),
                    "indian": sum(1 for r in acquired if set(r["geography"]) & {"india", "south_asia"})},
        "evidence_types": classification["counts"],
        "guidelines": G.summary(reg),
        "conflicts": {"total": len(conf["conflicts"]),
                      "by_state": _count(c["state"] for c in conf["conflicts"]),
                      "with_candidate_disagreement": sum(c["has_candidate_disagreement"] for c in conf["conflicts"]),
                      "explanations": _sum_dicts(c["explanation_counts"] for c in conf["conflicts"])},
        "applicability": {"sources": appl["sources"], "stated": appl["stated"]},
        "duplicates": {"exact": len(dup["exact_normalised_text"]), "near": len(dup["near_duplicates"]),
                       "identifier": len(dup["identifier"]), "version_relationships": len(dup["version_relationships"]),
                       "unique_documents_estimate": dup["unique_documents_estimate"], "documents": dup["documents"]},
        "quarantine": {"active": len(E.active_quarantine(quarantine)) if quarantine else 0,
                       "entries": len(quarantine.get("entries", [])) if quarantine else 0},
        "retraction_monitor": None if monitor is None else {
            "last_run": monitor["last_run"], "targets": monitor["targets"], "findings": len(monitor["findings"]),
            "by_kind": _count(k for f in monitor["findings"] for k in f["kinds"]),
            "services": {s: {"attempted": a["attempted"], "succeeded": a["succeeded"], "failures": len(a["failures"])}
                         for s, a in monitor["availability"].items()},
            "scheduler": monitor["scheduler"]},
    }


def _count(it) -> dict:
    out: dict = {}
    for k in it:
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def _sum_dicts(ds) -> dict:
    out: dict = {}
    for d in ds:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return dict(sorted(out.items()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--check", action="store_true")
    ig = sub.add_parser("integrity")
    ig.add_argument("--quarantine", action="store_true")
    ig.add_argument("--rebuild", action="store_true")
    sub.add_parser("retraction-monitor")
    rs = sub.add_parser("retraction-schedule", help="scheduler tick: run the check only when due (Phase 18C)")
    rs.add_argument("--interval-days", type=int, default=7)
    rs.add_argument("--force", action="store_true")
    rs.add_argument("--status", action="store_true", help="print due/overdue/alert status and exit")
    sn = sub.add_parser("snapshot")
    sn.add_argument("action", choices=("create", "validate"))
    sn.add_argument("label")
    a = ap.parse_args(argv)

    if a.cmd == "build":
        stale = []
        for path, text in derived().items():
            if a.check:
                if not path.exists() or path.read_text() != text:
                    stale.append(str(path.relative_to(ROOT)))
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
        if a.check and stale:
            print("stale evidence-intelligence files (run tools/evidence_intelligence.py build):", *stale, sep="\n  ")
            return 1
        print("evidence-intelligence files", "up to date" if a.check else "written")
        return 0
    if a.cmd == "integrity":
        if a.rebuild:
            I.MANIFEST_PATH.write_text(dumps(I.build_manifest(today=BUILT_ON)))
            print("integrity manifest written")
            return 0
        rep = I.verify()
        if a.quarantine and rep.get("modified"):
            rep["quarantined"] = I.quarantine_altered(rep)
        print(json.dumps({k: v for k, v in rep.items() if k != "modified"} | {"modified": len(rep.get("modified", []))},
                         indent=1))
        return 0 if rep["ok"] else 1
    if a.cmd == "retraction-monitor":
        from preventvital.knowledge import retraction_monitor as R

        acquired = {}
        for d in load_docs():
            acquired[d["_source_id"]] = d["metadata"]["extra"].get("retrieval_date") or ""
        st = R.run(load_manifests(), acquired_on=acquired)
        print(json.dumps({k: st[k] for k in ("last_run", "targets", "availability", "quarantined_entries")}
                         | {"findings": len(st["findings"])}, indent=1, default=str))
        return 0
    if a.cmd == "retraction-schedule":
        from preventvital.knowledge import retraction_schedule as RS

        if a.status:
            st = RS.status(interval_days=a.interval_days)
            print(json.dumps(st, indent=1, default=str))
            return 1 if st["overdue"] else 0
        acquired = {d["_source_id"]: d["metadata"]["extra"].get("retrieval_date") or "" for d in load_docs()}
        res = RS.scheduled_run(load_manifests(), interval_days=a.interval_days, force=a.force, acquired_on=acquired)
        print(json.dumps({k: v for k, v in res.items() if k != "alerts"}
                         | {"alerts": [f"{x['severity']}:{x['kind']}" for x in res["alerts"]]}, indent=1, default=str))
        return 1 if any(x["severity"] == "error" for x in res["alerts"]) else 0
    if a.cmd == "snapshot":
        from preventvital.knowledge import snapshots as S

        if a.action == "create":
            snap = S.create(a.label)
            print(f"snapshot {a.label} {snap['snapshot_sha256'][:16]}")
        else:
            print(json.dumps(S.validate(a.label), indent=1))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["derived", "asdict"]
