"""
Phase 18B (I03): structured guideline / evidence conflict workflow.

Input: the numeric conflict candidates found by lifecycle.conflict_candidates (sentences that state a threshold for
the same quantity with different values). For every pair of differing statements this module records, side by side:
condition/quantity, population, geography, the statement, the threshold values and units, measurement basis, the
purpose of the statement (diagnostic definition, screening, research case definition, programme target), the source's
evidence type, limitations and dates. It then gives a deterministic *explanation candidate*:

  formatting_only          same number after formatting normalisation (not a conflict)
  subset_of_values         one statement's values are a subset of the other's (e.g. only the men's cut-off)
  unit_or_measurement      different units or measurement bases (e.g. % vs mmol/mol; cm vs inch)
  population_difference    statements address disjoint populations (sex, age, pregnancy)
  geography_difference     statements come from sources for disjoint geographies (e.g. Asian BMI cut-offs)
  purpose_difference       one statement is a research case definition or a programme/screening threshold
  candidate_disagreement   none of the above explains the difference: a possible genuine disagreement

These are candidates for a reviewer, never resolutions. Resolution is recorded only by a clinician through
`record_resolution`, which needs an approved review reference; every step is appended to the conflict's history.
Until a conflict is resolved, its concept is *restricted*: personalised guidance that would rely on that threshold
must abstain (see `restricted_concepts` / `restriction_for_query`). No language model and no semantic similarity
takes part in classification or resolution.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from .eligibility import EVIDENCE_DIR, EligibilityError

REGISTRY_PATH = EVIDENCE_DIR / "conflict_registry.json"
STATES = ("detected", "triaged", "under_clinical_review", "resolved")
RESOLUTIONS = ("applicability_difference_documented", "genuine_disagreement_documented", "not_a_conflict",
               "source_error_reported")
CONCEPT_TERMS = {
    "bmi_overweight_cutoff": ("bmi", "body mass index", "overweight"),
    "bmi_obesity_cutoff": ("bmi", "body mass index", "obese", "obesity"),
    "waist_circumference_cutoff": ("waist",),
    "hypertension_threshold": ("blood pressure", "hypertension", "bp"),
    "hba1c_diabetes_threshold": ("a1c", "hba1c", "glycated"),
    "fasting_glucose_diabetes_threshold": ("fasting glucose", "fasting blood sugar", "fasting plasma glucose"),
}
_PURPOSE = (
    ("research_case_definition", r"\b(was|were) defined as\b|\bin (this|our|the) (study|cohort|survey)\b"
     r"|\bparticipants\b"
                                 r"|\bodds ratio\b|\bp ?<|\bcut-?off score\b"),
    ("screening_or_programme", r"\bscreen(ing)?\b|\breferr?al\b|\bprogramme\b|\bprogram\b|\btarget\b"),
    ("treatment_target", r"\bgoal\b|\btarget (of|below|under)\b|\bkeep (it|your)\b"),
    ("diagnostic_definition", r"\bdiagnos|\bis defined as\b|\bdefines?\b|\bconsidered\b|\bmeans\b|\bis a bmi\b"),
)
_THRESHOLD_INTENT = re.compile(r"\b(cut-?offs?|thresholds?|normal|range|levels?|targets?|diagnos\w*|defin\w*|"
                               r"how high|how low|what (number|value|reading)|classif\w*|counts? as|considered)\b|\d")
_POP = (("women", r"\b(women|female|females)\b"), ("men", r"\b(men|male|males)\b"),
        ("pregnancy", r"\bpregnan|\bgestation"), ("children", r"\bchild|\bpaediatric|\bpediatric|\badolescen"),
        ("older_adults", r"\bolder adults?\b|\belderly\b|\baged (6|7|8)\d"))
_UNIT = (("percent", r"%|percent"), ("mmol/mol", r"mmol/mol"), ("mg/dl", r"mg/?dl"), ("mmol/l", r"mmol/l"),
         ("cm", r"\bcm\b|centimet"), ("inch", r"\binch"), ("kg/m2", r"kg/m"), ("mmhg", r"mm ?hg"))


class ConflictError(EligibilityError):
    pass


def _tags(text: str, table) -> list[str]:
    return sorted({name for name, pat in table if re.search(pat, text, re.I)})


def _units_near(sentence: str, values: list[str]) -> list[str]:
    """Units written right after one of the statement's values (a % elsewhere in the sentence is not its unit)."""
    found = set()
    for v in values:
        num = re.match(r"[\d.]+", v)
        if not num:
            continue
        for m in re.finditer(re.escape(num.group(0)) + r"\s*([^\s,;)]{1,10}(?:\s?[a-z/0-9²]{0,6})?)", sentence, re.I):
            found.update(name for name, pat in _UNIT if re.match(pat, m.group(1), re.I))
    return sorted(found)


def _purpose(sentence: str, evidence_type: str | None) -> str:
    for name, pat in _PURPOSE:
        if re.search(pat, sentence, re.I):
            return name
    if evidence_type in ("observational_study", "modelling_or_secondary_analysis"):
        return "research_case_definition"
    return "unstated"


def describe(statement: dict, meta: dict) -> dict:
    s = statement["sentence"]
    return {"source_id": statement["source_id"], "doc_key": statement["doc_key"], "statement": s,
            "values": statement["values"], "units": _units_near(s, statement["values"]),
            "population_in_statement": _tags(s, _POP), "source_population": meta.get("population", []),
            "geography": statement.get("geography") or meta.get("geography", []),
            "purpose": _purpose(s, meta.get("evidence_type")), "evidence_type": meta.get("evidence_type"),
            "organization": meta.get("organization"), "publication_date": meta.get("publication_date"),
            "limitations": meta.get("limitations", [])[:3]}


def _pops(x: dict) -> set[str]:
    src = set(x.get("source_population") or []) - {"general", "adults"}
    return set(x["population_in_statement"]) | src


def explain(a: dict, b: dict) -> str:
    """Deterministic explanation candidate for two differing statements about one quantity."""
    va, vb = set(a["values"]), set(b["values"])
    if va == vb:
        return "formatting_only"
    if va < vb or vb < va:
        return "subset_of_values"  # e.g. one source gives the women's and men's cut-offs, the other only one
    if a["units"] and b["units"] and set(a["units"]) != set(b["units"]):
        return "unit_or_measurement"
    pa, pb = _pops(a), _pops(b)
    if pa != pb and (pa or pb) and not (pa & pb):
        return "population_difference"
    ga, gb = set(a["geography"]), set(b["geography"])
    if ga and gb and not (ga & gb):
        return "geography_difference"
    if "research_case_definition" in (a["purpose"], b["purpose"]) or a["purpose"] != b["purpose"] and \
            "unstated" not in (a["purpose"], b["purpose"]):
        return "purpose_difference"
    return "candidate_disagreement"


def build(candidates: list[dict], meta_by_source: dict[str, dict]) -> list[dict]:
    out = []
    for c in candidates:
        rows = [describe(s, meta_by_source.get(s["source_id"], {})) for s in c["statements"]]
        pairs = []
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                if a["source_id"] == b["source_id"] or set(a["values"]) == set(b["values"]):
                    continue
                pairs.append({"a": a["source_id"], "b": b["source_id"], "a_values": a["values"],
                              "b_values": b["values"], "explanation_candidate": explain(a, b)})
        counts: dict[str, int] = {}
        for p in pairs:
            counts[p["explanation_candidate"]] = counts.get(p["explanation_candidate"], 0) + 1
        cid = "CONF-" + hashlib.sha256(c["concept"].encode()).hexdigest()[:8]
        out.append({"conflict_id": cid, "concept": c["concept"], "phase18_classification": c["classification"],
                    "statements": rows, "pairs": pairs[:60], "pair_count": len(pairs),
                    "explanation_counts": dict(sorted(counts.items())),
                    "has_candidate_disagreement": counts.get("candidate_disagreement", 0) > 0})
    return out


def load_registry(path: Path = REGISTRY_PATH) -> dict:
    if not path.exists():
        return {"_about": "Phase 18B conflict registry; see docs/research/GUIDELINE_CONFLICTS.md", "conflicts": []}
    return json.loads(path.read_text())


def merge(registry: dict, built: list[dict], *, today: str | None = None) -> dict:
    """Refresh the analysis of known conflicts and add new ones as `detected`. Workflow state and history are kept;
    a conflict whose statements changed after resolution is re-opened (state back to `detected`)."""
    today = today or date.today().isoformat()
    known = {c["conflict_id"]: c for c in registry["conflicts"]}
    for b in built:
        fp = hashlib.sha256(json.dumps([s["statement"] for s in b["statements"]], sort_keys=True).encode()
                            ).hexdigest()[:16]
        cur = known.get(b["conflict_id"])
        if cur is None:
            registry["conflicts"].append({**b, "fingerprint": fp, "state": "detected", "resolution": None,
                                          "history": [{"on": today, "to": "detected", "actor": "system:detect",
                                                       "note": "numeric conflict candidate"}]})
            continue
        reopened = cur["state"] == "resolved" and cur.get("fingerprint") != fp
        cur.update({k: v for k, v in b.items()})
        if reopened:
            cur["history"].append({"on": today, "from": "resolved", "to": "detected", "actor": "system:detect",
                                   "note": "statements changed after resolution; re-opened"})
            cur["state"], cur["resolution"] = "detected", None
        cur["fingerprint"] = fp
    registry["conflicts"].sort(key=lambda c: c["conflict_id"])
    return registry


def advance(registry: dict, conflict_id: str, to: str, *, actor: str, note: str, today: str | None = None) -> dict:
    order = {"detected": {"triaged"}, "triaged": {"under_clinical_review"}, "under_clinical_review": set(),
             "resolved": set()}
    c = next((x for x in registry["conflicts"] if x["conflict_id"] == conflict_id), None)
    if c is None:
        raise ConflictError(f"unknown conflict {conflict_id}")
    if to not in order[c["state"]]:
        raise ConflictError(f"{c['state']} -> {to} is not allowed (resolution needs record_resolution)")
    rec = {"on": today or date.today().isoformat(), "from": c["state"], "to": to, "actor": actor, "note": note}
    c["state"] = to
    c["history"].append(rec)
    return rec


def record_resolution(registry: dict, conflict_id: str, resolution: str, *, actor: str, rationale: str,
                      approval: dict, today: str | None = None) -> dict:
    """Record a clinician's resolution. Requires an approved review (review_workflow.approved_review)."""
    c = next((x for x in registry["conflicts"] if x["conflict_id"] == conflict_id), None)
    if c is None:
        raise ConflictError(f"unknown conflict {conflict_id}")
    if c["state"] != "under_clinical_review":
        raise ConflictError("only conflicts under clinical review can be resolved")
    if resolution not in RESOLUTIONS:
        raise ConflictError(f"unknown resolution {resolution}")
    if not approval or approval.get("approved") is not True or not approval.get("review_ref"):
        raise ConflictError("a resolution requires an approved clinical review; nothing is resolved automatically")
    if actor in (approval.get("reviewers") or []):
        raise ConflictError("separation of duties: the recording person cannot be an approving reviewer")
    if not rationale or len(rationale) < 20:
        raise ConflictError("a resolution needs a written rationale")
    rec = {"on": today or date.today().isoformat(), "from": c["state"], "to": "resolved", "actor": actor,
           "note": rationale[:1000], "resolution": resolution, "review_ref": approval["review_ref"]}
    c["state"], c["resolution"] = "resolved", {"kind": resolution, "review_ref": approval["review_ref"]}
    c["history"].append(rec)
    return rec


def restricted_concepts(registry: dict | None = None) -> dict[str, str]:
    reg = registry if registry is not None else load_registry()
    return {c["concept"]: c["conflict_id"] for c in reg["conflicts"] if c["state"] != "resolved"}


def restriction_for_query(query: str, registry: dict | None = None) -> list[dict]:
    """Unresolved conflicts whose concept the query touches; personalised threshold guidance must abstain."""
    q = query.lower()
    if not _THRESHOLD_INTENT.search(q):
        return []  # only questions that ask for a threshold / cut-off / classification are restricted
    out = []
    for concept, cid in restricted_concepts(registry).items():
        if any(re.search(rf"\b{re.escape(t)}\b", q) for t in CONCEPT_TERMS.get(concept, ())):
            out.append({"concept": concept, "conflict_id": cid})
    return out


def save_registry(reg: dict, path: Path = REGISTRY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reg, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
