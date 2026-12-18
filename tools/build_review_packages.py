"""
PR 8B: clinical review packages, one per specialty, generated from the corpus and evidence register.

A package lists what a clinician needs to approve or reject document versions through the existing review endpoint:
each source (identity, URL, date, licence, population, geography, limitations), short verbatim passages (the
source's own text, never a PreventVital summary), the topics and coverage gaps it relates to, emergency relevance,
open questions for the reviewer, and the review status (always `pending_review` here: approvals happen only through
POST /api/v1/admin/knowledge/documents/<id>/review by a signed-in clinician, which records the reviewer).

No reviewer names, sign-offs or approval dates are generated or implied.

Phase 18 adds two non-document packages built the same way: medical_illustrations (every registered illustration,
with its licence, attribution, alt text and the questions an anatomical or procedural image needs) and terminology
(every term of knowledge/terminology/terminology_v1.json with its unreviewed Hindi and Telugu wording). Both are
pending_review; illustrations are recorded through the assurance review queue (item type illustration) and
terminology through item type terminology_mapping.

Outputs: knowledge/review/packages/<specialty>.json and knowledge/review/packages/INDEX.json
Usage:   PYTHONPATH=. python tools/build_review_packages.py [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.knowledge.corpus import corpus_files, load_manifests  # noqa: E402
from preventvital.knowledge.profiles import CONDITIONS, condition_profiles  # noqa: E402

OUT = ROOT / "knowledge" / "review" / "packages"
PASSAGE_CHARS = 420
MAX_PASSAGES = 3

SPECIALTIES: dict[str, dict] = {
    "cardiology": {"categories": {"cardiovascular", "hypertension", "dyslipidemia"}},
    "emergency_medicine": {"categories": {"cardiac_arrest"}},
    "general_medicine": {"categories": {"liver_health", "musculoskeletal", "autoimmune", "mental_health"}},
    "preventive_medicine": {"categories": {"lifestyle", "ncd", "population_health", "indian_guidelines", "risk_models"}},
    "endocrinology": {"categories": {"diabetes", "endocrine"}},
    "nephrology": {"categories": {"kidney_health"}},
    "pulmonology": {"categories": {"respiratory"}},
    "oncology": {"categories": {"cancer"}},
    "neurology": {"categories": {"neurological"}},
    "clinical_biochemistry": {"categories": {"biomarkers"}},
    "nutrition": {"categories": {"nutrition"}},
}
# Questions a reviewer must answer before approval. Generic ones apply to every package.
GENERIC_QUESTIONS = [
    "Phase 18: sources marked audience 'clinician' (ICMR Standard Treatment Workflows) are withheld from "
    "patient-facing retrieval. Confirm they should stay clinician-only, or name sections safe for patients.",
    "Is each passage accurate and current for general (non-personalised) health education in India?",
    "Does any source give advice (emergency numbers, screening ages, programmes) that differs from Indian practice "
    "and needs a visible note?",
    "Should any document be rejected, or approved only with a population restriction (adults, pregnancy, children)?",
]
SPECIFIC_QUESTIONS = {
    "emergency_medicine": [
        "Adult cardiac arrest pathway (preventvital/knowledge/cardiac_arrest.py, version adult-arrest-2026-12-16): "
        "the step 'follow the dispatcher's instructions' is supported in the corpus only by research on "
        "dispatcher-assisted CPR (PMC CC BY systematic reviews), not by an Indian protocol, and the wording 'Put "
        "the phone on speaker, stay on the line' appears in no acquired source. Approve the step as worded, reword "
        "it, or remove it?",
        "PR 8B escalation cards (preventvital/knowledge/safety.py): severe low blood sugar with confusion, shaking, "
        "fainting or seizure shows 'call 112' with no first-aid steps; sudden one-sided weakness shows MediBot's "
        "stroke (FAST) card; 'not responding' / 'won't wake up' opens the arrest pathway. Are these routes and the "
        "absence of hypoglycaemia first aid acceptable?",
        "Is 112 the correct number to show for all Indian states and union territories, and should 108 also be shown?",
        "NHLBI pages describe US 9-1-1 practice; confirm they are only used for education, never for the action steps.",
        "Paediatric arrest is out of scope: confirm the 'adult pathway only' notice is sufficient.",
    ],
    "cardiology": [
        "Inherited arrhythmia summaries (MedlinePlus Genetics) quote population frequencies from non-Indian studies: "
        "acceptable with the population note?",
        "Familial hypercholesterolaemia: no Indian source was acquired; is the US genetics summary acceptable?",
    ],
    "clinical_biochemistry": [
        "Test pages quote example ranges; PreventVital never uses them as thresholds. Confirm no page should be "
        "withheld because its example ranges conflict with Indian laboratory practice.",
        "Acute-care markers (troponin, CK-MB, BNP/NT-proBNP, D-dimer) are education-only: confirm wording.",
    ],
    "preventive_medicine": [
        "Indian epidemiology articles (CC BY) report prevalence for specific places and years: confirm the "
        "'population figures are not individual risk' note is adequate.",
        "WHO risk chart studies are documented only; no model is activated. Confirm none should be.",
    ],
    "endocrinology": ["NIDDK diabetes pages use US diagnostic programmes and language: note needed for India?"],
    "nephrology": ["NIDDK CKD pages mention US dialysis financing; should those sections be excluded?"],
    "pulmonology": ["Asthma action plan content (NHLBI) is generic: acceptable without an Indian equivalent?"],
    "oncology": ["Screening schedules in US sources differ from Indian national programmes: add notes or exclude?"],
    "neurology": ["Stroke recognition text (FAST/BE-FAST): confirm the emergency wording is consistent with 112 advice."],
    "nutrition": ["Haemoglobinopathy and anaemia pages are US-focused; is Indian context required before approval?"],
    "general_medicine": ["Hepatitis and pancreatitis pages are outside the NCD core: approve or keep isolated?"],
}
EMERGENCY_TOPICS = {
    "cardiac_arrest",
    "sudden_cardiac_arrest",
    "cpr",
    "dispatcher_cpr",
    "bystander_cpr",
    "heart_attack",
    "stroke",
    "aed",
    "defibrillator",
    "hypoglycemia",
    "pulmonary_embolism",
    "asthma",
}


def _docs() -> list[dict]:
    out = []
    for p in corpus_files():
        d = json.loads(p.read_text())
        d["_source_id"] = p.name.split("--", 1)[0]
        out.append(d)
    return out


def build() -> dict[str, dict]:
    records = {r.source_id: r for r in load_manifests()}
    docs = _docs()
    profiles = condition_profiles(docs)
    packages = {}
    for spec, cfg in SPECIALTIES.items():
        mine = [d for d in docs if d["metadata"].get("category") in cfg["categories"]]
        sources = []
        for d in sorted(mine, key=lambda x: x["metadata"]["doc_key"]):
            meta, extra = d["metadata"], d["metadata"]["extra"]
            rec = records.get(d["_source_id"])
            passages = [
                {"section": s.get("heading"), "text": s["text"][:PASSAGE_CHARS] + ("…" if len(s["text"]) > PASSAGE_CHARS else "")}
                for s in d["sections"][:MAX_PASSAGES]
            ]
            topics = extra.get("topics") or []
            sources.append(
                {
                    "doc_key": meta["doc_key"],
                    "source_id": d["_source_id"],
                    "title": meta["title"],
                    "organization": meta["organization"],
                    "url": meta.get("source_url"),
                    "publication_date": meta.get("publication_date"),
                    "retrieval_date": extra.get("retrieval_date"),
                    "licence": meta.get("license"),
                    "content_kind": extra.get("content_kind"),
                    "population": extra.get("population"),
                    "geography": extra.get("geography"),
                    "topics": topics,
                    "limitations": rec.limitations if rec else [],
                    "clinical_applicability": rec.clinical_applicability if rec else None,
                    "emergency_relevant": bool(set(topics) & EMERGENCY_TOPICS),
                    "flagged_sections": extra.get("flagged_sections") or [],
                    "passages": passages,
                    "review_status": "pending_review",
                }
            )
        conds = [c for c, (_n, cat, _t) in CONDITIONS.items() if cat in cfg["categories"]]
        gaps = {
            c: sorted(k for k, v in profiles[c]["dimensions"].items() if v["status"] != "complete") for c in conds
        }
        geos = {g for s in sources for g in (s["geography"] or [])}
        packages[spec] = {
            "specialty": spec,
            "categories": sorted(cfg["categories"]),
            "review_status": "pending_review",
            "reviewer": None,
            "sources": sources,
            "source_count": len(sources),
            "emergency_relevant_sources": sum(1 for s in sources if s["emergency_relevant"]),
            "geographies": sorted(geos),
            "india_specific_sources": sum(1 for s in sources if "india" in (s["geography"] or [])),
            "conditions": conds,
            "coverage_gaps": gaps,
            "known_conflicts_and_limits": [
                "US federal sources (MedlinePlus, NHLBI, NIDDK, CDC, NCI) describe US practice and statistics.",
                "Population statistics in research articles are not individual risk.",
                "Automatic conflict notes are shown at answer time when cited sources give different figures for a "
                "similar statement (answer.evidence_notes); they are not resolved automatically.",
            ],
            "questions_for_reviewer": GENERIC_QUESTIONS + SPECIFIC_QUESTIONS.get(spec, []),
            "how_to_record_a_decision": "POST /api/v1/admin/knowledge/documents/<document_id>/review with "
            "{decision: approve|reject, notes} as a signed-in clinician; the reviewer and time are recorded by the "
            "server and audited. Nothing in this package is an approval.",
        }
    packages["medical_illustrations"] = _illustration_package()
    packages["terminology"] = _terminology_package()
    packages["evidence_governance"] = _evidence_governance_package()
    return packages


ILLUSTRATION_QUESTIONS = [
    "Is the image anatomically accurate and suitable for patient education in India?",
    "Is the alt text (drafted from the source description) accurate and sufficient for a screen-reader user?",
    "Procedural images: could a patient mistake the image for instructions? Approve only for education, or reject.",
    "Are the topic mappings (which pages may show the image) appropriate?",
    "Confirm the colours are unchanged (anatomical and procedural images must not be recoloured).",
]


def _illustration_package() -> dict:
    src = json.loads((ROOT / "assets" / "illustrations" / "sources.json").read_text())
    items = [{"id": a["id"], "title": a["title"], "kind": a["kind"], "source_page": a["source_page"],
              "creator": a["creator"], "licence": a["license"], "attribution": a["attribution"], "alt": a["alt"],
              "alt_text_status": a.get("alt_text_status", "written_by_project"), "topics": a["topics"],
              "served_path": f"/static/illustrations/{a['id']}." + ("svg" if a["original_file"].endswith(".svg")
                                                                    else "webp"),
              "emergency_relevant": a["kind"] == "procedural" or bool(set(a["topics"]) & EMERGENCY_TOPICS),
              "review_status": "pending_review"} for a in src["assets"]]
    return {"specialty": "medical_illustrations", "categories": [], "review_status": "pending_review",
            "reviewer": None, "sources": items, "source_count": len(items),
            "emergency_relevant_sources": sum(1 for i in items if i["emergency_relevant"]),
            "geographies": [], "india_specific_sources": 0, "conditions": [], "coverage_gaps": {},
            "known_conflicts_and_limits": ["Production serves no illustration while ILLUSTRATION_POLICY is off.",
                                           "Alt text marked draft_from_source_description has not been checked."],
            "questions_for_reviewer": ILLUSTRATION_QUESTIONS,
            "how_to_record_a_decision": "Assurance review item (type illustration, two reviewers) through "
            "/api/v1/assurance/review-items; then set clinical_review_status with a clinical_review_record in "
            "assets/illustrations/sources.json. Nothing in this package is an approval."}


def _terminology_package() -> dict:
    from preventvital.knowledge.terminology_map import load, review_items

    items = [{"ref": i["ref"], "title": i["title"], **i["content"], "review_status": "pending_review"}
             for i in review_items(load())]
    return {"specialty": "terminology", "categories": [], "review_status": "pending_review", "reviewer": None,
            "sources": items, "source_count": len(items),
            "emergency_relevant_sources": sum(1 for i in items if i["emergency_term"]),
            "geographies": ["india"], "india_specific_sources": len(items), "conditions": [], "coverage_gaps": {},
            "known_conflicts_and_limits": ["Hindi and Telugu wording was drafted for the project and is unreviewed; "
                                           "no translation is active and emergency detection does not use them."],
            "questions_for_reviewer": ["Is each translation accurate, natural and unambiguous for patients?",
                                       "Is each transliteration the common spoken form?",
                                       "Emergency terms: would any wording delay or misdirect a call for help?"],
            "how_to_record_a_decision": "Assurance review item (type terminology_mapping, two reviewers); an "
            "emergency term also needs a controlled safety review before activation. Nothing here is an approval."}


# Phase 18B tasks reuse the existing assurance item types; no parallel approval mechanism is introduced.
ASSURANCE_ITEM_TYPE = {"evidence_conflict": "claim", "source_document": "document", "guideline_version": "document",
                       "terminology_term": "terminology_mapping", "regional_form": "terminology_mapping",
                       "illustration_mapping": "illustration"}
DOC_TASKS = 100
TERM_TASKS = 50
_DOC_TYPE_PRIORITY = {"clinical_practice_guideline": 4, "consensus_statement": 4,
                      "systematic_review_meta_analysis": 3,
                      "systematic_review": 3, "programme_manual": 3, "risk_prediction_model": 3}


def _evidence_governance_package() -> dict:
    """Phase 18B review tasks drawn from the generated evidence-intelligence files (I12).

    Tasks are proposals for a qualified reviewer; they are queued through the assurance review queue and nothing here
    is an approval. Priority is a deterministic ordering for reviewer time, not a measure of evidence quality."""
    ev = ROOT / "knowledge" / "evidence"
    cls = json.loads((ev / "evidence_classification.json").read_text())["records"]
    conflicts = json.loads((ev / "conflict_registry.json").read_text())["conflicts"]
    families = json.loads((ev / "guideline_registry.json").read_text())["families"]
    mapping = json.loads((ev / "illustration_mapping.json").read_text())["rows"]
    terms = json.loads((ROOT / "knowledge" / "terminology" / "terminology_v2.json").read_text())["terms"]

    def task(kind, ref, title, priority, reason, scope, **extra):
        return {"task_id": f"{kind}:{ref}", "task_type": kind, "assurance_item_type": ASSURANCE_ITEM_TYPE[kind],
                "ref": ref, "title": title, "priority": priority,
                "reason": reason, "required_reviewer_scope": scope, **extra, "review_status": "pending_review"}

    tasks = []
    # Conflicts: unresolved conflicts restrict personalised answers, so they come first.
    for c in sorted(conflicts, key=lambda c: c["conflict_id"]):
        tasks.append(task("evidence_conflict", c["conflict_id"], c["concept"], 1,
                          f"{c['pair_count']} source pairs give different values; state {c['state']}",
                          "clinician", explanation_candidates=c["explanation_counts"]))
    docs = [r for r in cls if r["permitted_use"]]

    def doc_score(r):
        return (_DOC_TYPE_PRIORITY.get(r["evidence_type"], 1) + (2 if "india" in (r["geography"] or []) else 0))

    for r in sorted(docs, key=lambda r: (-doc_score(r), r["source_id"]))[:DOC_TASKS]:
        tasks.append(task("source_document", r["source_id"], r["authority"], 2 if doc_score(r) >= 4 else 3,
                          f"{r['evidence_type']}; {r['currency_flag'] or 'current'}; appraisal not done", "clinician",
                          evidence_type=r["evidence_type"], geography=r["geography"]))
    for f in sorted(families, key=lambda f: f["family_id"]):
        tasks.append(task("guideline_version", f["family_id"], f["title"], 3,
                          f"version state {f['versions'][-1]['status']}; activation needs approval", "clinician"))
    ordered_terms = sorted(terms, key=lambda t: (not t["emergency_term"], t["id"]))[:TERM_TASKS]
    for t in ordered_terms:
        tasks.append(task("terminology_term", t["id"], t["preferred_term"], 2 if t["emergency_term"] else 3,
                          "unreviewed synonyms/abbreviations; expansion inactive until approved", "clinician",
                          emergency_term=t["emergency_term"]))
    for t in sorted(terms, key=lambda t: t["id"]):
        for f in t["regional"]:
            tasks.append(task("regional_form", f"{t['id']}:{f['language']}:{f['script']}:{f['text']}",
                              f"{t['preferred_term']} ({f['language']})", 2 if t["emergency_term"] else 3,
                              "drafted translation; inactive until a fluent clinical reviewer approves",
                              "clinician_fluent_in_language", emergency_term=t["emergency_term"]))
    for row in sorted(mapping, key=lambda r: r["id"]):
        tasks.append(task("illustration_mapping", row["id"], row["kind"], 3,
                          f"{len(row['concept_ids_exact'])} exact / {len(row['concept_ids_broader'])} broader "
                          "mappings; production blocked until clinically reviewed", "clinician"))
    tasks.sort(key=lambda t: (t["priority"], t["task_type"], t["ref"]))
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t["task_type"]] = counts.get(t["task_type"], 0) + 1
    return {"specialty": "evidence_governance", "categories": [], "review_status": "pending_review", "reviewer": None,
            "sources": tasks, "source_count": len(tasks), "task_counts": dict(sorted(counts.items())),
            "emergency_relevant_sources": sum(1 for t in tasks if t.get("emergency_term")),
            "geographies": [], "conditions": [], "coverage_gaps": {},
            "india_specific_sources": sum(1 for t in tasks if "india" in (t.get("geography") or [])),
            "known_conflicts_and_limits": [
                "Priority orders reviewer time; it is not an evidence-quality score.",
                "Document tasks cover the highest-priority 100 eligible sources, not the whole corpus.",
                "Conflict explanations are deterministic candidates; the clinical disagreement is not resolved."],
            "questions_for_reviewer": [
                "Conflicts: which value applies to which population and purpose? Record a rationale.",
                "Documents: confirm evidence type, currency and permitted use; complete the appraisal fields.",
                "Guidelines: is the detected version the current one? Approve activation or record supersession.",
                "Terms and regional forms: is each synonym equivalent, and is each translation safe for patients?"],
            "how_to_record_a_decision": "Create an assurance review item per task (POST "
            "/api/v1/assurance/review-items),"
            " assign a credential-verified reviewer (POST /api/v1/admin/assurance/review-items/<id>/assignments) and "
            "record the decision; the submitter and assigner cannot approve. Nothing in this package is an approval."}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    packages = build()
    blobs = {k: json.dumps(v, indent=1, ensure_ascii=False) + "\n" for k, v in packages.items()}
    index = {
        k: {
            "sources": v["source_count"],
            "emergency_relevant": v["emergency_relevant_sources"],
            "india_specific": v["india_specific_sources"],
            "conditions": len(v["conditions"]),
            "review_status": v["review_status"],
        }
        for k, v in packages.items()
    }
    index_blob = json.dumps(index, indent=1) + "\n"
    if args.check:
        ok = all((OUT / f"{k}.json").exists() and (OUT / f"{k}.json").read_text() == b for k, b in blobs.items())
        ok = ok and (OUT / "INDEX.json").read_text() == index_blob
        # A committed package can never carry a reviewer or an approval, even if edited by hand.
        for path in OUT.glob("*.json"):
            if path.name == "INDEX.json":
                continue
            pkg = json.loads(path.read_text())
            if pkg.get("reviewer") is not None or pkg.get("review_status") != "pending_review" or any(
                src.get("review_status") != "pending_review" for src in pkg.get("sources", [])
            ):
                print(f"{path.name}: carries a reviewer or a status other than pending_review")
                ok = False
        print("review packages up to date" if ok else "review packages are stale or invalid")
        return 0 if ok else 1
    OUT.mkdir(parents=True, exist_ok=True)
    for k, b in blobs.items():
        (OUT / f"{k}.json").write_text(b)
    (OUT / "INDEX.json").write_text(index_blob)
    print(index_blob)
    return 0


if __name__ == "__main__":
    sys.exit(main())
