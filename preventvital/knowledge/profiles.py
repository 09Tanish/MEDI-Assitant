"""
Phase 8: condition and biomarker profiles, and the coverage matrix.

A profile is an index over the acquired corpus, never new content. Each dimension of a condition (definition,
causes, symptoms, prevention, ...) or of a biomarker (what it measures, specimen, why ordered, ...) points to the
source sections whose headings answer it. If no source section answers a dimension it is reported as `missing`;
nothing is written to fill the gap. Dimension status:

  complete  at least one matching source section with >= COMPLETE_CHARS characters of text
  partial   matching section(s) exist but are short
  missing   no acquired source section matches

"complete" describes source coverage for retrieval, not clinical completeness, and every dimension carries the
review state of the documents behind it (pending_review until a clinician approves that document version).
Some biomarker fields (analytic method, units, biological variability) are never in patient-education pages and
are reported as `missing` with the reason `laboratory_specification_required`: PreventVital does not invent them.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .corpus import corpus_files

COMPLETE_CHARS = 300

# --------------------------------------------------------------------------------------------- condition dimensions
# (dimension, heading pattern). Headings are matched case-insensitively against each source section heading.
CONDITION_DIMENSIONS: list[tuple[str, str]] = [
    ("definition", r"^what (is|are)\b|overview|^what it is|^about\b|^definition"),
    ("summary_key_points", r"key (points|facts)"),
    ("types_classification", r"\btypes?\b|classification|^type [12]\b"),
    ("causes", r"\bcauses?\b|why does"),
    ("how_it_develops", r"how (does|do|is)? ?.{0,40}develop|what happens (in|when|during)(?! (the|a|this|these) test)"),
    (
        "risk_factors",
        r"risk factors?|who is (more likely|at risk|at higher risk)|conditions that can increase risk|"
        r"behaviors that can increase risk|can raise my risk",
    ),
    ("genetics_family_history", r"genetic|family history|inherit"),
    ("symptoms", r"symptoms?|\bsigns\b"),
    (
        "emergency_warning_signs",
        r"emergency|warning signs?|when to (call|get help|seek)|call 911|signs of (a )?"
        r"(heart attack|stroke|cardiac arrest)",
    ),
    ("diagnosis", r"diagnos|how (is|are) .{0,40}(found|detected)|how do i know"),
    ("tests_investigations", r"\btests?\b|testing|\bexams?\b|imaging|\becg\b|echocardiogra|spirometry"),
    ("screening", r"screen"),
    ("treatment_overview", r"treat|therap|management of|how (is|are) .{0,30}managed"),
    ("self_management", r"living with|self-?care|manag(e|ing) (your|stress|diabetes)|coping|cope"),
    ("prevention", r"prevent|reduc(e|ing) (your )?risk|lower (your )?risk|protect"),
    ("diet_nutrition", r"\bdiet|\beat|food|nutrition"),
    ("physical_activity", r"physical(ly)? activ|exercise|\bactive\b"),
    ("tobacco_alcohol", r"tobacco|smok|alcohol"),
    ("weight", r"weight|obesity"),
    ("sleep_stress", r"sleep|stress"),
    ("complications", r"complications?|other health problems|can lead to|what (other )?problems"),
    ("prognosis_outlook", r"outlook|prognosis|surviv|life expectancy"),
    ("recovery_rehabilitation", r"recover|rehabilitation|rehab\b"),
    ("epidemiology", r"how common|facts|statistic|prevalence|burden|key facts|incidence|many .{0,30}(have|adults)"),
    ("children_adolescents", r"child|pediatric|paediatric|teen|adolescen|young people"),
    ("pregnancy", r"pregnan|gestational"),
    ("older_adults", r"older adults?|aging|ageing|elderly"),
    ("sex_specific", r"\bwomen\b|\bmen\b|female|male"),
    ("health_equity", r"disparit|race|ethnic|inequal|groups more than|affects some groups"),
    ("related_conditions", r"(and|with) (heart|kidney|diabetes|stroke|cancer)|related|connection|link between"),
    ("medicines_information", r"medicines?|medications?|drugs?"),
    ("procedures_devices", r"surger|procedure|device|transplant|pacemaker|defibrillator|stent|dialysis"),
    ("monitoring_follow_up", r"monitor|follow-?up|check-?ups?|regular (checks|visits)"),
    ("when_to_see_provider", r"when (should|to) (i )?(see|call|contact|talk)|talk (to|with) your"),
    ("risk_assessment_tools", r"risk (calculator|score|chart|assessment|prediction)"),
    ("research_clinical_trials", r"clinical trials?|research|being studied"),
    ("cost_access", r"\bcost|insurance|expensive|afford|access to care"),
    ("public_health_programmes", r"programme|program|policy|who response|public health"),
]
# Dimensions decided by source metadata rather than headings
METADATA_DIMENSIONS = ("india_specific_evidence", "global_guidance")
ALL_CONDITION_DIMENSIONS = [d for d, _ in CONDITION_DIMENSIONS] + list(METADATA_DIMENSIONS)

# condition id -> (display name, category, corpus topics that belong to it)
CONDITIONS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    # cardiovascular
    "coronary_artery_disease": (
        "Coronary artery disease",
        "cardiovascular",
        ("coronary_artery_disease", "atherosclerosis", "angina", "heart_disease"),
    ),
    "heart_attack": (
        "Heart attack (myocardial infarction)",
        "cardiovascular",
        ("heart_attack", "acute_coronary_syndrome"),
    ),
    "heart_failure": ("Heart failure", "cardiovascular", ("heart_failure", "ejection_fraction")),
    "arrhythmia": ("Arrhythmias", "cardiovascular", ("arrhythmia",)),
    "atrial_fibrillation": ("Atrial fibrillation", "cardiovascular", ("atrial_fibrillation",)),
    "cardiac_arrest": ("Sudden cardiac arrest", "cardiac_arrest", ("cardiac_arrest", "cpr")),
    "cardiomyopathy": ("Cardiomyopathy", "cardiovascular", ("cardiomyopathy",)),
    "valvular_heart_disease": ("Heart valve disease", "cardiovascular", ("valvular_heart_disease", "endocarditis")),
    "congenital_heart_disease": ("Congenital heart disease", "cardiovascular", ("congenital_heart_disease",)),
    "pericarditis": ("Pericarditis", "cardiovascular", ("pericarditis",)),
    "peripheral_arterial_disease": ("Peripheral artery disease", "cardiovascular", ("peripheral_arterial_disease",)),
    "aortic_disease": ("Aortic aneurysm and aortic disease", "cardiovascular", ("aortic_disease",)),
    "pulmonary_hypertension": ("Pulmonary hypertension", "cardiovascular", ("pulmonary_hypertension",)),
    "stroke": ("Stroke", "neurological", ("stroke",)),
    "hypertension": ("High blood pressure", "hypertension", ("hypertension", "blood_pressure")),
    "hypotension": ("Low blood pressure", "hypertension", ("hypotension",)),
    "dyslipidemia": (
        "High cholesterol and dyslipidaemia",
        "dyslipidemia",
        ("dyslipidemia", "cholesterol", "ldl", "hdl", "triglycerides", "lipid_profile"),
    ),
    # metabolic
    "type_2_diabetes": ("Type 2 diabetes", "diabetes", ("type_2_diabetes", "diabetes")),
    "type_1_diabetes": ("Type 1 diabetes", "diabetes", ("type_1_diabetes",)),
    "prediabetes": ("Prediabetes", "diabetes", ("prediabetes", "insulin_resistance")),
    "gestational_diabetes": ("Gestational diabetes", "diabetes", ("gestational_diabetes",)),
    "hypoglycemia": ("Hypoglycaemia", "diabetes", ("hypoglycemia",)),
    "diabetes_complications": (
        "Diabetes complications",
        "diabetes",
        (
            "diabetes_complications",
            "diabetic_kidney_disease",
            "diabetic_neuropathy",
            "diabetic_retinopathy",
            "diabetes_cardiovascular",
        ),
    ),
    "obesity": ("Overweight and obesity", "nutrition", ("obesity", "weight_management", "bmi")),
    "metabolic_syndrome": ("Metabolic syndrome", "endocrine", ("metabolic_syndrome",)),
    # kidney / liver
    "chronic_kidney_disease": (
        "Chronic kidney disease",
        "kidney_health",
        ("chronic_kidney_disease", "kidney_disease", "kidney_failure", "kidney_function"),
    ),
    "kidney_stones": ("Kidney stones", "kidney_health", ("kidney_stones",)),
    "fatty_liver_disease": ("Steatotic (fatty) liver disease", "liver_health", ("masld",)),
    "cirrhosis": ("Cirrhosis", "liver_health", ("cirrhosis",)),
    "liver_disease": ("Liver disease (general)", "liver_health", ("liver_disease",)),
    # respiratory
    "copd": ("COPD", "respiratory", ("copd", "emphysema", "chronic_bronchitis")),
    "asthma": ("Asthma", "respiratory", ("asthma",)),
    "interstitial_lung_disease": (
        "Interstitial lung disease",
        "respiratory",
        ("interstitial_lung_disease", "pulmonary_fibrosis"),
    ),
    "sleep_apnea": ("Sleep apnoea", "respiratory", ("sleep_apnea",)),
    # cancer
    "breast_cancer": ("Breast cancer", "cancer", ("breast_cancer",)),
    "cervical_cancer": ("Cervical cancer", "cancer", ("cervical_cancer", "hpv")),
    "oral_cancer": ("Oral and head and neck cancer", "cancer", ("oral_cancer", "head_neck_cancer")),
    "lung_cancer": ("Lung cancer", "cancer", ("lung_cancer",)),
    "colorectal_cancer": ("Colorectal cancer", "cancer", ("colorectal_cancer",)),
    "prostate_cancer": ("Prostate cancer", "cancer", ("prostate_cancer",)),
    "stomach_cancer": ("Stomach cancer", "cancer", ("stomach_cancer",)),
    "liver_cancer": ("Liver cancer", "cancer", ("liver_cancer",)),
    "esophageal_cancer": ("Oesophageal cancer", "cancer", ("esophageal_cancer",)),
    "skin_cancer": ("Skin cancer", "cancer", ("skin_cancer",)),
    "ovarian_cancer": ("Ovarian cancer", "cancer", ("ovarian_cancer",)),
    "pancreatic_cancer": ("Pancreatic cancer", "cancer", ("pancreatic_cancer",)),
    "thyroid_cancer": ("Thyroid cancer", "cancer", ("thyroid_cancer",)),
    "blood_cancers": ("Leukaemia and lymphoma", "cancer", ("leukemia", "lymphoma")),
    # endocrine / other
    "hypothyroidism": ("Hypothyroidism", "endocrine", ("hypothyroidism", "autoimmune_thyroid")),
    "hyperthyroidism": ("Hyperthyroidism", "endocrine", ("hyperthyroidism",)),
    "pcos": ("Polycystic ovary syndrome", "endocrine", ("pcos",)),
    "adrenal_disorders": ("Adrenal disorders", "endocrine", ("adrenal_disorders",)),
    "pituitary_disorders": ("Pituitary disorders", "endocrine", ("pituitary_disorders",)),
    "osteoporosis": ("Osteoporosis", "musculoskeletal", ("osteoporosis", "bone_health")),
    "osteoarthritis": ("Osteoarthritis", "musculoskeletal", ("osteoarthritis",)),
    "back_pain": ("Back pain", "musculoskeletal", ("back_pain",)),
    "rheumatoid_arthritis": ("Rheumatoid arthritis", "autoimmune", ("rheumatoid_arthritis",)),
    "lupus": ("Lupus", "autoimmune", ("lupus",)),
    "psoriasis": ("Psoriasis", "autoimmune", ("psoriasis",)),
    "celiac_disease": ("Coeliac disease", "autoimmune", ("celiac_disease",)),
    "multiple_sclerosis": ("Multiple sclerosis", "neurological", ("multiple_sclerosis",)),
    "dementia": (
        "Dementia and Alzheimer's disease",
        "neurological",
        ("dementia", "alzheimers_disease", "cognitive_decline"),
    ),
    "parkinsons_disease": ("Parkinson's disease", "neurological", ("parkinsons_disease",)),
    "epilepsy": ("Epilepsy", "neurological", ("epilepsy",)),
    "migraine": ("Migraine", "neurological", ("migraine",)),
    "peripheral_neuropathy": ("Peripheral neuropathy", "neurological", ("peripheral_neuropathy",)),
    "depression": ("Depression", "mental_health", ("depression",)),
    "anxiety": ("Anxiety disorders", "mental_health", ("anxiety",)),
    "insomnia": ("Insomnia and sleep disorders", "mental_health", ("insomnia", "sleep_disorders")),
    "anemia": ("Anaemia", "nutrition", ("anemia", "iron_deficiency")),
    "malnutrition": ("Malnutrition", "nutrition", ("malnutrition",)),
    # PR 8B: conditions added from the gap backlog once permitted sources were acquired. The original 71 conditions
    # are listed first and unchanged, so before/after coverage can be compared on the same rows.
    "conduction_disorders": (
        "Heart block and conduction disorders",
        "cardiovascular",
        ("conduction_disorders", "heart_block", "sick_sinus_syndrome"),
    ),
    "inherited_arrhythmias": (
        "Inherited arrhythmia syndromes (long QT, Brugada, CPVT, short QT)",
        "cardiovascular",
        ("inherited_arrhythmia", "long_qt_syndrome", "brugada_syndrome", "cpvt", "short_qt_syndrome"),
    ),
    "myocarditis": ("Myocarditis", "cardiovascular", ("myocarditis",)),
    "venous_thromboembolism": (
        "Venous thromboembolism (DVT and pulmonary embolism)",
        "cardiovascular",
        ("venous_thromboembolism", "pulmonary_embolism"),
    ),
    "familial_hypercholesterolaemia": (
        "Familial hypercholesterolaemia",
        "dyslipidemia",
        ("familial_hypercholesterolaemia",),
    ),
    "rheumatic_heart_disease": ("Rheumatic heart disease", "cardiovascular", ("rheumatic_heart_disease",)),
    "hepatitis_b_c": ("Viral hepatitis B and C", "liver_health", ("hepatitis_b_c",)),
    "pancreatitis": ("Pancreatitis", "liver_health", ("chronic_pancreatitis",)),
    "gout": ("Gout", "musculoskeletal", ("gout",)),
    "bronchiectasis": ("Bronchiectasis", "respiratory", ("bronchiectasis",)),
    "haemoglobinopathies": (
        "Sickle cell disease and thalassaemia",
        "nutrition",
        ("sickle_cell_disease", "thalassemia", "sickle_cell_thalassaemia"),
    ),
    "tuberculosis": ("Tuberculosis (NCD overlap)", "population_health", ("tuberculosis_ncd_overlap",)),
    "serious_mental_illness": ("Bipolar disorder and schizophrenia", "mental_health", ("bipolar_disorder", "schizophrenia")),
    "bladder_cancer": ("Bladder cancer", "cancer", ("bladder_cancer",)),
    "kidney_cancer": ("Kidney cancer", "cancer", ("kidney_cancer",)),
    "uterine_cancer": ("Uterine cancer", "cancer", ("uterine_cancer",)),
    "multiple_myeloma": ("Multiple myeloma", "cancer", ("multiple_myeloma",)),
}
ORIGINAL_CONDITION_COUNT = 71  # PR 8 rows; PR 8B rows follow them

# Conditions the PR asked about for which no permitted source was acquired (reported, never filled).
REQUESTED_NOT_ACQUIRED = {
    "rheumatic_heart_disease_education": "Rheumatic heart disease: no patient-education page was acquired (NHLBI has "
    "no RHD topic; MedlinePlus covers it only within heart valve disease). PR 8B acquired one Indian CC BY quality-of-"
    "life study; definition, prevention (rheumatic fever) and treatment dimensions remain missing.",
    "lipoprotein_a_south_asian": "Lp(a) in South Asians: no CC BY source was found by the PR 8B PubMed Central search.",
    "apolipoprotein_b_test": "ApoB: no MedlinePlus or other public-domain test page exists; not acquired.",
    "cystatin_c_test": "Cystatin C: no MedlinePlus test page exists; not acquired.",
    "indian_national_guidelines": "ICMR, MoHFW and RSSDI guideline texts: hosts unreachable from this environment or "
    "licence not verified (see SOURCE_ACCESS_AND_LICENSING.md); not acquired.",
}

# --------------------------------------------------------------------------------------------- biomarker fields
BIOMARKER_FIELDS: list[tuple[str, str | None]] = [
    ("definition", r"^what (is|are) (a |an |the )?.{0,60}\btests?\b|^what (is|are)\b"),
    ("what_it_measures", r"^what (is|are) (a |an |the )?.{0,60}\btests?\b|measure"),
    ("specimen_collection", r"what happens during"),
    ("analytic_method", None),
    ("units", None),
    ("biological_variability", None),
    ("preparation_confounders", r"prepare|anything else i need to know|can affect"),
    ("why_ordered", r"used for|why (do|would) i need"),
    ("associated_conditions", r"results mean|used for"),
    ("limitations", r"anything else i need to know|results mean"),
    ("interpretation_dependencies", r"results mean"),
    ("test_risks", r"risks?"),
]
LAB_SPEC_FIELDS = {"analytic_method", "units", "biological_variability"}
# Results that are used in acute care and must never be treated as wellness or self-interpretation inputs.
ACUTE_CARE_MARKERS = {"troponin", "ck_mb", "creatine_kinase", "bnp", "nt_probnp", "d_dimer"}


@dataclass
class DimensionCoverage:
    status: str  # complete | partial | missing
    sources: list[dict] = field(default_factory=list)  # {doc_key, source_id, section, chars, review_status}
    reason: str | None = None

    def as_dict(self) -> dict:
        out = {"status": self.status, "sources": self.sources}
        if self.reason:
            out["reason"] = self.reason
        return out


def _load_corpus(paths: list[Path] | None = None) -> list[dict]:
    from .lifecycle import load_retired

    docs = []
    retired = load_retired() if paths is None else {}  # Phase 18: retired evidence does not count as coverage
    for p in paths if paths is not None else corpus_files():
        if p.name.split("--", 1)[0] in retired:
            continue
        d = json.loads(p.read_text())
        d["_source_id"] = p.name.split("--", 1)[0]
        docs.append(d)
    return docs


def _status(matches: list[dict]) -> str:
    if not matches:
        return "missing"
    return "complete" if max(m["chars"] for m in matches) >= COMPLETE_CHARS else "partial"


def condition_terms(cid: str) -> list[re.Pattern]:
    """Words that name a condition (from its id, display name and topics), for section-scoped documents."""
    name, _cat, topics = CONDITIONS[cid]
    words = {cid.replace("_", " "), *(t.replace("_", " ") for t in topics)}
    words |= {w.strip() for w in re.split(r"[(),/]| and ", name.lower()) if len(w.strip()) > 3}
    words |= {a for a in CONDITION_ALIASES.get(cid, ())}
    return [re.compile(r"\b" + re.escape(w), re.I) for w in sorted(words) if len(w) >= 3]


# Phase 18: abbreviations used in section headings of multi-condition national manuals.
CONDITION_ALIASES: dict[str, tuple[str, ...]] = {
    "type_2_diabetes": ("diabetes", "T2DM"),
    "hypertension": ("hypertension", "blood pressure"),
    "heart_attack": ("STEMI", "myocardial infarction"),
    "copd": ("COPD", "chronic obstructive"),
    "chronic_kidney_disease": ("CKD", "chronic kidney"),
    "fatty_liver_disease": ("NAFLD", "MASLD", "fatty liver"),
    "oral_cancer": ("oral cancer",),
    "cervical_cancer": ("cervical cancer", "cancer cervix"),
    "breast_cancer": ("breast cancer",),
}


def _section_names(sec: dict, terms: list[re.Pattern] | None) -> bool:
    if terms is None:
        return True
    probe = f"{sec.get('heading') or ''}\n{sec['text'][:300]}"
    return any(t.search(probe) for t in terms)


def _match(docs: list[dict], pattern: str, review: dict[str, str], cid: str | None = None) -> list[dict]:
    rx = re.compile(pattern, re.I)
    out = []
    terms = condition_terms(cid) if cid else None
    for d in docs:
        meta = d["metadata"]
        scoped = (meta.get("extra") or {}).get("condition_scope") == "section"
        for sec in d["sections"]:
            heading = sec.get("heading") or ""
            if heading and rx.search(heading) and (not scoped or _section_names(sec, terms)):
                out.append(
                    {
                        "doc_key": meta["doc_key"],
                        "source_id": d["_source_id"],
                        "section": heading[:160],
                        "chars": len(sec["text"]),
                        "review_status": review.get(meta["doc_key"], "not_imported"),
                    }
                )
    return out


def condition_profiles(docs: list[dict] | None = None, review: dict[str, str] | None = None) -> dict:
    """Profiles for CONDITIONS. `review` maps doc_key -> review_status of the active registry version."""
    docs = docs if docs is not None else _load_corpus()
    review = review or {}
    profiles = {}
    for cid, (name, category, topics) in CONDITIONS.items():
        own = [d for d in docs if set(d["metadata"]["extra"].get("topics") or []) & set(topics)]
        terms = condition_terms(cid)
        # a section-scoped (multi-condition) document belongs to this condition only if a section names it
        own = [
            d
            for d in own
            if d["metadata"]["extra"].get("condition_scope") != "section"
            or any(_section_names(sec, terms) for sec in d["sections"])
        ]
        dims: dict[str, DimensionCoverage] = {}
        for dim, pattern in CONDITION_DIMENSIONS:
            m = _match(own, pattern, review, cid)
            dims[dim] = DimensionCoverage(_status(m), m[:6])
        india = [d for d in own if "india" in (d["metadata"]["extra"].get("geography") or [])]
        glob_ = [d for d in own if "global" in (d["metadata"]["extra"].get("geography") or [])]
        for dim, chosen in (("india_specific_evidence", india), ("global_guidance", glob_)):
            srcs = [
                {
                    "doc_key": d["metadata"]["doc_key"],
                    "source_id": d["_source_id"],
                    "section": None,
                    "chars": sum(len(s["text"]) for s in d["sections"]),
                    "review_status": review.get(d["metadata"]["doc_key"], "not_imported"),
                }
                for d in chosen
            ]
            dims[dim] = DimensionCoverage(_status(srcs), srcs[:6])
        counts = {s: sum(1 for c in dims.values() if c.status == s) for s in ("complete", "partial", "missing")}
        approved = sum(1 for c in dims.values() if any(x["review_status"] == "approved" for x in c.sources))
        profiles[cid] = {
            "condition_id": cid,
            "name": name,
            "category": category,
            "topics": list(topics),
            "documents": sorted({d["metadata"]["doc_key"] for d in own}),
            "organizations": sorted({d["metadata"]["organization"] for d in own}),
            "dimensions": {k: v.as_dict() for k, v in dims.items()},
            "counts": counts,
            "dimensions_with_approved_source": approved,
            "applicability_note": "Population and geography come from each source's metadata; adult guidance is not "
            "applied to children or pregnancy unless a source says so.",
        }
    return profiles


def biomarker_profiles(docs: list[dict] | None = None, review: dict[str, str] | None = None) -> dict:
    """One profile per laboratory or vital-sign measurement page in the biomarkers category."""
    docs = docs if docs is not None else _load_corpus()
    review = review or {}
    out = {}
    for d in docs:
        meta = d["metadata"]
        if meta.get("category") != "biomarkers":
            continue
        topics = set(meta["extra"].get("topics") or [])
        fields: dict[str, DimensionCoverage] = {}
        for name, pattern in BIOMARKER_FIELDS:
            if pattern is None:
                fields[name] = DimensionCoverage("missing", reason="laboratory_specification_required")
                continue
            m = _match([d], pattern, review)
            fields[name] = DimensionCoverage(_status(m), m[:4])
        fields["references"] = DimensionCoverage(
            "complete",
            [
                {
                    "doc_key": meta["doc_key"],
                    "source_id": d["_source_id"],
                    "section": None,
                    "chars": 0,
                    "review_status": review.get(meta["doc_key"], "not_imported"),
                    "url": meta.get("source_url"),
                    "retrieval_date": meta["extra"].get("retrieval_date"),
                }
            ],
        )
        acute = bool(topics & ACUTE_CARE_MARKERS)
        out[d["_source_id"]] = {
            "biomarker_id": d["_source_id"],
            "name": meta["title"],
            "doc_key": meta["doc_key"],
            "topics": sorted(topics),
            "source_url": meta.get("source_url"),
            "fields": {k: v.as_dict() for k, v in fields.items()},
            "counts": {s: sum(1 for c in fields.values() if c.status == s) for s in ("complete", "partial", "missing")},
            "clinical_context_required": acute,
            "wellness_input": False if acute else None,  # None = not decided here; acute-care markers never are
            "notes": (
                [
                    "Used in acute care with clinical context (symptoms, ECG, serial testing); never a wellness "
                    "score input and never interpreted alone by PreventVital."
                ]
                if acute
                else []
            )
            + ["No thresholds, LOINC codes or unit conversions are taken from this page into production rules."],
        }
    return out


def coverage_matrix(profiles: dict) -> dict:
    """Condition x dimension status table plus totals, for the CLI, API and docs."""
    dims = ALL_CONDITION_DIMENSIONS
    rows = {cid: {d: p["dimensions"][d]["status"] for d in dims} for cid, p in profiles.items()}
    totals = {
        s: sum(1 for r in rows.values() for v in r.values() if v == s) for s in ("complete", "partial", "missing")
    }
    per_dim = {
        d: {s: sum(1 for r in rows.values() if r[d] == s) for s in ("complete", "partial", "missing")} for d in dims
    }
    return {
        "dimensions": dims,
        "rows": rows,
        "totals": totals,
        "per_dimension": per_dim,
        "conditions": len(rows),
        "cells": len(rows) * len(dims),
        "requested_not_acquired": REQUESTED_NOT_ACQUIRED,
    }


def matrix_markdown(profiles: dict, matrix: dict) -> str:
    """A compact markdown rendering: per condition counts and the missing dimensions."""
    lines = [
        "| Condition | Category | Docs | Complete | Partial | Missing | Missing dimensions |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for cid, p in sorted(profiles.items(), key=lambda kv: (kv[1]["category"], kv[0])):
        miss = [d for d, v in matrix["rows"][cid].items() if v == "missing"]
        lines.append(
            f"| {p['name']} | {p['category']} | {len(p['documents'])} | {p['counts']['complete']} | "
            f"{p['counts']['partial']} | {p['counts']['missing']} | {', '.join(miss)} |"
        )
    lines += [
        "",
        "Per dimension (C = complete, P = partial, - = missing across all conditions):",
        "",
        "| Dimension | C | P | - |",
        "|---|---:|---:|---:|",
    ]
    for d, c in matrix["per_dimension"].items():
        lines.append(f"| {d} | {c['complete']} | {c['partial']} | {c['missing']} |")
    return "\n".join(lines) + "\n"
