"""
Phase 18B (I01): versioned source-quality classification.

Every acquired source gets a transparent, rule-based record: what kind of evidence it is (by design, taken from the
source register's `study_type`), who published it and what kind of authority that is, how old it is, what population
and geography it speaks to, its licence, our clinical-review status, and which retrieval uses that combination permits.

What this deliberately does NOT do:
  * no numeric quality score: GRADE certainty and AGREE II quality are judgements made per outcome/guideline by
    trained appraisers. The record carries empty `appraisal` slots and the source's own reported grade (if any).
  * no "prestige" shortcut: the publishing organisation is recorded as `authority`, but it never changes the
    evidence type and never makes a source eligible on its own. Eligibility is decided by evidence type, licence,
    lifecycle state (retraction / withdrawal / quarantine / retirement) and clinical-review status, in that order,
    and each refusal reason is listed.
  * no clinical approval: `clinical_review_status` comes from the review workflow, never from this module.

The design hierarchy follows the usual evidence-based-medicine ordering (CEBM levels; Cochrane/GRADE treat
randomised evidence as the starting point for intervention questions and observational evidence for prognosis /
burden questions), recorded as `design_family`, not as a rank to be summed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date

# 1.1 (Phase 18C): case series, retrospective studies and clinical audits are recognised as observational designs
# (they were left unclassified and excluded, which the Phase 18C snapshot validation found).
CLASSIFICATION_VERSION = "evidence-classification-1.1"

# evidence_type -> (design family, description)
EVIDENCE_TYPES: dict[str, tuple[str, str]] = {
    "clinical_practice_guideline": ("guidance", "Guideline or standard treatment workflow issued by a guideline body"),
    "systematic_review_meta_analysis": ("synthesis", "Systematic review with quantitative meta-analysis"),
    "systematic_review": ("synthesis", "Systematic, scoping or structured evidence review"),
    "randomized_controlled_trial": ("experimental", "Randomised controlled trial"),
    "observational_study": ("observational", "Cohort, case-control, cross-sectional, registry or survey study"),
    "modelling_or_secondary_analysis": ("observational", "Modelling, burden-of-disease or secondary analysis"),
    "risk_model_study": ("observational", "Risk-model development or validation study"),
    "expert_consensus": ("consensus", "Consensus statement, position or scientific statement"),
    "narrative_review": ("consensus", "Narrative (non-systematic) review"),
    "public_health_programme_guidance": ("guidance", "National programme manual or programme guidance"),
    "public_health_fact_sheet": ("education", "Public-health fact sheet / surveillance summary"),
    "patient_education": ("education", "Patient education from a public-health or government publisher"),
    "preliminary_research": ("preliminary", "Preprint, abstract or unreviewed report"),
    "unverified_or_excluded": ("excluded", "Not acquired, metadata only or not verifiable"),
}

_STUDY_TYPE_MAP = {
    "clinical_practice_guideline": "clinical_practice_guideline", "national_guideline": "clinical_practice_guideline",
    "standard_treatment_workflow": "clinical_practice_guideline", "consensus_guideline": "clinical_practice_guideline",
    "systematic_review_meta_analysis": "systematic_review_meta_analysis",
    "systematic_review": "systematic_review", "scoping_review": "systematic_review",
    "evidence_review": "systematic_review",
    "randomized_controlled_trial": "randomized_controlled_trial",
    "randomised_controlled_trial": "randomized_controlled_trial",
    "consensus_statement": "expert_consensus", "position_statement": "expert_consensus",
    "scientific_statement": "expert_consensus",
    "narrative_review": "narrative_review", "implementation_review": "narrative_review",
    "risk_model_development_validation": "risk_model_study", "risk_model_validation": "risk_model_study",
    "validation_study": "risk_model_study",
    "modelling_study": "modelling_or_secondary_analysis", "burden_of_disease_study": "modelling_or_secondary_analysis",
    "cost_effectiveness_model": "modelling_or_secondary_analysis",
    "secondary_analysis": "modelling_or_secondary_analysis",
    "global_analysis": "modelling_or_secondary_analysis", "programme_evaluation": "modelling_or_secondary_analysis",
    "prospective_registry_secondary_analysis": "modelling_or_secondary_analysis",
    "national_programme_training_manual": "public_health_programme_guidance",
    "national_programme_guidance": "public_health_programme_guidance",
    "fact_sheet_summary": "public_health_fact_sheet", "surveillance_survey": "public_health_fact_sheet",
    "patient_education_summary": "patient_education", "patient_education_test_information": "patient_education",
    "patient_education_page": "patient_education", "patient_education_genetics_summary": "patient_education",
    "pdq_patient_summary": "patient_education",
    "preprint": "preliminary_research", "conference_abstract": "preliminary_research",
    "not_acquired": "unverified_or_excluded",
}
_OBSERVATIONAL_HINTS = ("cohort", "case_control", "cross_sectional", "registry", "survey", "observational",
                        "mortality", "genomic", "screening_study", "case_series", "retrospective", "audit")

# authority kind by organisation (recorded, never used to raise eligibility)
_AUTHORITY = (
    ("Indian Council of Medical Research", "national_research_council_india"),
    ("National Health Mission", "national_government_ministry_india"),
    ("Ministry of Health", "national_government_ministry_india"),
    ("World Health Organization", "intergovernmental_agency"),
    ("Centers for Disease Control", "national_public_health_agency_us"),
    ("MedlinePlus", "national_library_patient_education_us"),
    ("NHLBI", "national_research_institute_us"), ("NIDDK", "national_research_institute_us"),
    ("National Cancer Institute", "national_research_institute_us"),
    ("MediBot", "original_project_content"),
)

# permitted retrieval uses [SPEC]: which uses each evidence type supports, before lifecycle and review restrictions
PERMITTED_USE: dict[str, tuple[str, ...]] = {
    "clinical_practice_guideline": ("patient_education_context", "clinician_reference"),
    "systematic_review_meta_analysis": ("patient_education_context", "clinician_reference", "research_context"),
    "systematic_review": ("patient_education_context", "clinician_reference", "research_context"),
    "randomized_controlled_trial": ("clinician_reference", "research_context"),
    "observational_study": ("research_context",),
    "modelling_or_secondary_analysis": ("research_context",),
    "risk_model_study": ("research_context",),
    "expert_consensus": ("patient_education_context", "clinician_reference"),
    "narrative_review": ("research_context", "clinician_reference"),
    "public_health_programme_guidance": ("patient_education_context", "clinician_reference"),
    "public_health_fact_sheet": ("patient_education_context",),
    "patient_education": ("patient_education_context",),
    "preliminary_research": (),
    "unverified_or_excluded": (),
}
GUIDELINE_REVIEW_AGE_YEARS = 5  # [SPEC] guidance older than this is flagged for currency review (not excluded)
EXCLUDING_LICENCES = {"blocked_licence", "blocked_access", "metadata_only"}


@dataclass
class EvidenceRecord:
    source_id: str
    doc_key: str | None
    evidence_type: str
    design_family: str
    design_basis: str
    authority: str
    authority_kind: str
    publication_date: str | None
    age_years: int | None
    currency_flag: str | None
    population: list[str]
    geography: list[str]
    limitations: list[str]
    licensing_status: str
    source_reported_grade: str | None
    appraisal: dict
    clinical_review_status: str
    permitted_use: list[str]
    classification_version: str = CLASSIFICATION_VERSION
    notes: list[str] = field(default_factory=list)


def evidence_type_for(study_type: str | None) -> tuple[str, str]:
    st = (study_type or "").strip().lower()
    if st in _STUDY_TYPE_MAP:
        return _STUDY_TYPE_MAP[st], f"study_type={st}"
    if any(h in st for h in _OBSERVATIONAL_HINTS):
        return "observational_study", f"study_type={st} (observational design keyword)"
    return "unverified_or_excluded", f"study_type={st or 'missing'} (not recognised; needs manual classification)"


def authority_kind(org: str) -> str:
    for needle, kind in _AUTHORITY:
        if needle.lower() in (org or "").lower():
            return kind
    return "peer_reviewed_journal_or_other"


def _age(pub: str | None, today: date) -> int | None:
    if not pub:
        return None
    try:
        return today.year - int(pub[:4])
    except ValueError:
        return None


def classify(record, *, today: date | None = None, review_status: str = "not_clinically_reviewed") -> EvidenceRecord:
    """Classify one source-register record (corpus.SourceRecord or a dict with the same fields)."""
    get = (lambda k: record.get(k)) if isinstance(record, dict) else (lambda k: getattr(record, k, None))
    today = today or date.today()
    etype, basis = evidence_type_for(get("study_type"))
    if get("method") == "blocked" or not get("doc_key"):
        etype, basis = "unverified_or_excluded", f"{basis}; not acquired (method={get('method')})"
    family = EVIDENCE_TYPES[etype][0]
    age = _age(get("publication_date"), today)
    flag = None
    if family == "guidance" and age is not None and age > GUIDELINE_REVIEW_AGE_YEARS:
        flag = f"guidance older than {GUIDELINE_REVIEW_AGE_YEARS} years: currency review required"
    elif get("publication_date") is None:
        flag = "publication date not stated"
    notes = []
    uses = list(PERMITTED_USE[etype])
    if get("licensing_status") in EXCLUDING_LICENCES:
        uses = []
        notes.append(f"licence {get('licensing_status')}: no text retrieval")
    if get("audience") == "clinician" and "patient_education_context" in uses:
        uses.remove("patient_education_context")
        notes.append("clinician-audience source: excluded from patient-facing retrieval")
    return EvidenceRecord(
        source_id=get("source_id"), doc_key=get("doc_key"), evidence_type=etype, design_family=family,
        design_basis=basis, authority=get("organization") or "", authority_kind=authority_kind(get("organization")),
        publication_date=get("publication_date"), age_years=age, currency_flag=flag,
        population=list(get("population") or []), geography=list(get("geography") or []),
        limitations=list(get("limitations") or []), licensing_status=get("licensing_status") or "unknown",
        source_reported_grade=get("evidence_grade"),
        appraisal={"grade_certainty": None, "agree_ii": None, "risk_of_bias": None,
                   "note": "not appraised; requires a qualified reviewer"},
        clinical_review_status=review_status, permitted_use=uses, notes=notes,
    )


def classify_all(records, *, today: date | None = None) -> dict:
    rows = [asdict(classify(r, today=today)) for r in records]
    rows.sort(key=lambda r: r["source_id"])
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["evidence_type"]] = counts.get(r["evidence_type"], 0) + 1
    body = {"classification_version": CLASSIFICATION_VERSION, "evidence_types": {k: list(v) for k, v in
                                                                                 EVIDENCE_TYPES.items()},
            "permitted_use": {k: list(v) for k, v in PERMITTED_USE.items()}, "counts": dict(sorted(counts.items())),
            "records": rows}
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def use_permitted(evidence_type: str | None, use: str) -> bool:
    return use in PERMITTED_USE.get(evidence_type or "unverified_or_excluded", ())
