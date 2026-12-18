"""
Phase 18B (I07, I08): build knowledge/terminology/terminology_v2.json from the Phase 18 v1 file plus the curation below.

v2 separates what v1 mixed together:
  synonyms               equivalent wording only (eligible for controlled query expansion once reviewed)
  patient_terms          lay wording (equivalent or near-equivalent, kept for display/search review)
  abbreviations          [{text, ambiguous, meanings}] - ambiguous abbreviations are never expanded to one meaning
  spelling_variants      British / American spellings
  narrower / broader     hierarchy (never expanded as if equivalent)
  related_not_equivalent concepts that must NOT be substituted (tests vs conditions, TIA vs stroke, ...)
  previous_names         older names (NAFLD -> MASLD)
  codes.mesh             MeSH descriptor UI verified through NCBI E-utilities (db=mesh) on the stated date; other code
                         systems are recorded as not mapped (UMLS and SNOMED CT need licences; LOINC/ICD not verified
                         from this environment) - nothing is guessed
  regional               Hindi / Telugu script and romanized forms with provenance and review status; all unreviewed
                         and inactive (emergency terms additionally need a safety review)
Global lists: non_equivalences (pairs that may never be expanded into each other - cardiac arrest vs myocardial
infarction first) and ambiguous_abbreviations.

  --verify-mesh   query E-utilities for every term's MeSH heading and refresh the cache (network)
  --check         exit 1 if the committed file differs from a rebuild (offline, uses the cache)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

V1 = ROOT / "knowledge" / "terminology" / "terminology_v1.json"
OUT = ROOT / "knowledge" / "terminology" / "terminology_v2.json"
MESH_CACHE = ROOT / "knowledge" / "terminology" / "mesh_verification.json"
VERSION = "2.0.0"
CREATED = "2026-12-18"

# ---------------------------------------------------------------- corrections to v1 entries (audit findings)
# term id -> changes. "move" moves a v1 abbreviation / patient term into a relation list with the reason.
CORRECTIONS: dict[str, dict] = {
    "obesity": {"move": {"overweight": "related_not_equivalent", "BMI": "related_not_equivalent"},
                "reason": "overweight is a separate BMI category; BMI is a measurement, not an abbreviation of "
                          "obesity"},
    "stroke": {"move": {"TIA": "related_not_equivalent"}, "reason": "a transient ischaemic attack is not a stroke"},
    "chronic_kidney_disease": {"move": {"eGFR": "related_not_equivalent"}, "reason": "eGFR is a test, not the disease"},
    "creatinine": {"move": {"eGFR": "related_not_equivalent", "kidney test": "broader"},
                   "reason": "eGFR is calculated from creatinine but is a different measure; 'kidney test' is broader"},
    "hypothyroidism": {"move": {"TSH": "related_not_equivalent", "thyroid problem": "broader"},
                       "reason": "TSH is a test; 'thyroid problem' covers other conditions"},
    "hypertension": {"move": {"BP": "related_not_equivalent"}, "reason": "BP means blood pressure, not hypertension"},
    "type_2_diabetes": {"move": {"DM": "broader", "diabetes": "broader"},
                        "reason": "diabetes mellitus includes type 1, gestational and other types"},
    "prediabetes": {"move": {"IFG": "narrower", "IGT": "narrower"}, "reason": "IFG and IGT are forms of prediabetes"},
    "heart_attack": {"move": {"STEMI": "narrower", "NSTEMI": "narrower"}, "reason": "types of myocardial infarction"},
    "dyslipidaemia": {"move": {"high cholesterol": "narrower"}, "reason": "dyslipidaemia also covers TG and HDL"},
    "coronary_artery_disease": {"move": {"ischemic": "drop", "ischaemic": "drop"},
                                "reason": "single words, not spellings of the term"},
    "hba1c": {"move": {"hemoglobin": "drop", "haemoglobin": "drop"}, "reason": "haemoglobin is a different test"},
    "haemoglobin": {"move": {"blood level": "drop"}, "reason": "too vague to be a synonym"},
    "cpr": {"move": {"BLS": "broader"}, "reason": "basic life support includes CPR and more"},
    "blood_pressure_reading": {"move": {"mmHg": "drop", "SBP": "narrower", "DBP": "narrower"},
                               "reason": "mmHg is a unit; SBP/DBP are the two components"},
    "cardiac_rehabilitation": {"move": {"CR": "drop"}, "reason": "CR is ambiguous (creatinine, complete response)"},
    "copd": {"move": {"chronic bronchitis": "narrower"}, "reason": "chronic bronchitis is one form of COPD"},
    "troponin": {"move": {"heart attack blood test": "drop"},
                 "reason": "a troponin test does not by itself mean a heart attack; wording could imply a diagnosis"},
    "fatty_liver": {"move": {"NAFLD": "previous_names"}, "reason": "NAFLD is the previous name of MASLD"},
    "stroke_cva": {},
}
EXTRA_RELATIONS: dict[str, dict[str, list[str]]] = {
    "cardiac_arrest": {"synonyms": ["cardiac arrest"], "related_not_equivalent": ["myocardial infarction", "heart attack", "fainting"]},
    "heart_attack": {"synonyms": ["myocardial infarct"], "related_not_equivalent": ["cardiac arrest", "angina"]},
    "stroke": {"synonyms": ["brain stroke", "cerebrovascular accident"]},
    "hypertension": {"related_not_equivalent": ["blood pressure reading"]},
    "fainting": {"related_not_equivalent": ["cardiac arrest", "seizure"]},
    "obesity": {"broader": []},
}
# ---------------------------------------------------------------- new v2 terms (English; regional forms below)
NEW_TERMS = [
    ("angina", "symptom", "Angina pectoris", ["angina", "chest pain on exertion"], [], [], ["stable angina", "unstable angina"], [], ["heart attack"], True),
    ("acute_coronary_syndrome", "condition", "Acute coronary syndrome", [], ["ACS"], [], ["myocardial infarction", "unstable angina"], [], ["cardiac arrest"], True),
    ("heart_valve_disease", "condition", "Heart valve disease", ["valve problem"], [], [], ["aortic stenosis", "mitral regurgitation"], [], [], False),
    ("cardiomyopathy", "condition", "Cardiomyopathy", ["heart muscle disease"], [], [], [], [], ["heart failure"], False),
    ("congenital_heart_disease", "condition", "Congenital heart disease", ["heart defect from birth"], ["CHD (ambiguous)"], [], [], [], ["coronary heart disease"], False),
    ("peripheral_arterial_disease", "condition", "Peripheral arterial disease", ["poor leg circulation"], ["PAD"], ["peripheral artery disease"], [], [], [], False),
    ("venous_thromboembolism", "condition", "Venous thromboembolism", ["blood clot in vein"], ["VTE"], [], ["deep vein thrombosis", "pulmonary embolism"], [], [], True),
    ("deep_vein_thrombosis", "condition", "Deep vein thrombosis", ["clot in the leg"], ["DVT"], [], [], ["venous thromboembolism"], [], True),
    ("pulmonary_embolism", "condition", "Pulmonary embolism", ["clot in the lung"], ["PE (ambiguous)"], [], [], ["venous thromboembolism"], [], True),
    ("ventricular_fibrillation", "condition", "Ventricular fibrillation", [], ["VF"], [], [], [], ["atrial fibrillation"], True),
    ("ventricular_tachycardia", "condition", "Ventricular tachycardia", [], ["VT"], [], [], [], [], True),
    ("bradycardia", "condition", "Bradycardia", ["slow heartbeat"], [], [], [], [], [], False),
    ("tachycardia", "condition", "Tachycardia", ["fast heartbeat"], [], [], [], [], ["palpitations"], False),
    ("heart_block", "condition", "Heart block (atrioventricular block)", [], ["AV block"], [], [], [], ["coronary artery disease"], False),
    ("pericarditis", "condition", "Pericarditis", [], [], [], [], [], [], False),
    ("myocarditis", "condition", "Myocarditis", [], [], [], [], [], [], False),
    ("rheumatic_heart_disease", "condition", "Rheumatic heart disease", [], ["RHD"], [], [], [], [], False),
    ("familial_hypercholesterolaemia", "condition", "Familial hypercholesterolaemia", ["inherited high cholesterol"], ["FH"], ["familial hypercholesterolemia"], [], ["dyslipidaemia"], [], False),
    ("metabolic_syndrome", "condition", "Metabolic syndrome", [], [], [], [], [], [], False),
    ("gestational_diabetes", "condition", "Gestational diabetes", ["diabetes in pregnancy"], ["GDM"], [], [], ["diabetes mellitus"], [], False),
    ("type_1_diabetes", "condition", "Type 1 diabetes mellitus", [], ["T1DM", "T1D"], [], [], ["diabetes mellitus"], ["type 2 diabetes"], False),
    ("diabetic_ketoacidosis", "condition", "Diabetic ketoacidosis", [], ["DKA"], [], [], [], [], True),
    ("hypotension", "condition", "Hypotension", ["low blood pressure", "low BP"], [], [], [], [], ["fainting"], False),
    ("pulmonary_hypertension", "condition", "Pulmonary hypertension", [], ["PH (ambiguous)"], [], [], [], ["hypertension"], False),
    ("aortic_aneurysm", "condition", "Aortic aneurysm", [], ["AAA"], [], [], [], [], True),
    ("diabetic_retinopathy", "condition", "Diabetic retinopathy", ["diabetes eye damage"], [], [], [], [], [], False),
    ("diabetic_neuropathy", "condition", "Diabetic neuropathy", ["diabetes nerve damage"], [], [], [], [], [], False),
    ("seizure", "symptom", "Seizure", ["fit", "convulsion"], [], [], [], [], ["fainting", "cardiac arrest"], True),
    ("sudden_weakness", "symptom", "Sudden weakness or numbness of face, arm or leg", ["face drooping", "arm weakness"], [], [], [], [], [], True),
    ("slurred_speech", "symptom", "Slurred speech", ["speech difficulty"], [], [], [], [], [], True),
    ("ldl_cholesterol_target", "measurement", "LDL cholesterol goal", [], [], [], [], [], ["ldl cholesterol"], False),
    ("total_cholesterol", "biomarker", "Total cholesterol", [], ["TC"], [], [], [], ["ldl cholesterol"], False),
    ("non_hdl_cholesterol", "biomarker", "Non-HDL cholesterol", [], ["non-HDL-C"], [], [], [], ["hdl cholesterol"], False),
    ("egfr", "biomarker", "Estimated glomerular filtration rate", ["kidney function number"], ["eGFR"], [], [], [], ["creatinine", "chronic kidney disease"], False),
    ("bnp", "biomarker", "B-type natriuretic peptide", [], ["BNP", "NT-proBNP"], [], [], [], ["heart failure"], False),
    ("hs_crp", "biomarker", "High-sensitivity C-reactive protein", [], ["hs-CRP"], [], [], ["c-reactive protein"], [], False),
    ("uric_acid", "biomarker", "Serum uric acid", [], ["SUA"], [], [], [], ["gout"], False),
    ("potassium", "biomarker", "Serum potassium", [], ["K+"], [], [], [], [], False),
    ("sodium", "biomarker", "Serum sodium", [], ["Na+"], [], [], [], [], False),
    ("alt", "biomarker", "Alanine aminotransferase", ["liver enzyme"], ["ALT", "SGPT"], [], [], [], ["fatty liver"], False),
    ("ast", "biomarker", "Aspartate aminotransferase", ["liver enzyme"], ["AST", "SGOT"], [], [], [], [], False),
    ("postprandial_glucose", "biomarker", "Post-prandial plasma glucose", ["sugar after meals"], ["PPBS", "PPG"], ["postprandial"], [], [], ["fasting glucose"], False),
    ("random_glucose", "biomarker", "Random plasma glucose", ["random sugar"], ["RBS"], [], [], [], ["fasting glucose"], False),
    ("ogtt", "test", "Oral glucose tolerance test", [], ["OGTT", "GTT"], [], [], [], [], False),
    ("lipid_profile", "test", "Lipid profile", ["cholesterol test"], [], ["lipid panel"], ["ldl cholesterol", "hdl cholesterol", "triglycerides"], [], [], False),
    ("coronary_angiography", "procedure", "Coronary angiography", ["angiogram"], [], [], [], [], ["angioplasty"], False),
    ("angioplasty", "procedure", "Percutaneous coronary intervention", ["angioplasty", "stent"], ["PCI", "PTCA"], [], [], [], ["coronary angiography", "bypass surgery"], False),
    ("bypass_surgery", "procedure", "Coronary artery bypass grafting", ["bypass surgery"], ["CABG"], [], [], [], ["angioplasty"], False),
    ("stress_test", "test", "Exercise stress test", ["treadmill test"], ["TMT"], [], [], [], [], False),
    ("physical_activity", "risk_factor", "Physical activity", ["exercise"], [], [], [], [], [], False),
    ("salt_intake", "risk_factor", "Dietary salt intake", ["salt", "sodium in food"], [], [], [], [], ["sodium"], False),
    ("alcohol_use", "risk_factor", "Alcohol use", ["drinking"], [], [], [], [], [], False),
    ("air_pollution", "risk_factor", "Air pollution exposure", ["smoke", "dirty air"], [], [], [], [], [], False),
]
AMBIGUOUS = {
    "CA": ["cancer (carcinoma)", "calcium", "cardiac arrest"], "CR": ["creatinine", "complete response",
                                                                   "cardiac rehabilitation"],
    "MS": ["multiple sclerosis", "mitral stenosis"], "ICD": ["implantable cardioverter defibrillator",
                                                             "International Classification of Diseases"],
    "PE": ["pulmonary embolism", "physical examination"], "CHD": ["coronary heart disease",
                                                                  "congenital heart disease"],
    "PH": ["pulmonary hypertension", "pH (acidity)"], "HR": ["heart rate", "hazard ratio"],
    "RA": ["rheumatoid arthritis", "right atrium"], "BS": ["blood sugar", "breath sounds"],
    "MR": ["mitral regurgitation", "magnetic resonance"], "AS": ["aortic stenosis", "ankylosing spondylitis"],
    "PAD": ["peripheral arterial disease", "public access defibrillation"], "LOC": ["loss of consciousness",
                                                                                   "level of consciousness"],
    "MI": ["myocardial infarction", "mitral insufficiency"],
}
NON_EQUIVALENCES = [
    ("cardiac arrest", "myocardial infarction", "Cardiac arrest is the heart stopping (an electrical problem); a heart "
                                                "attack is blocked blood flow to heart muscle. One can cause the "
                                                "other, but they are different emergencies with different first aid."),
    ("cardiac arrest", "heart attack", "same as above (lay wording)"),
    ("stroke", "transient ischaemic attack", "symptoms of a TIA resolve; it is a warning, not a stroke"),
    ("stroke", "cardiovascular stroke", "MeSH lists 'cardiovascular stroke' as an old entry term for myocardial "
                                        "infarction; it is not a brain stroke"),
    ("obesity", "overweight", "different BMI categories"),
    ("hypertension", "blood pressure", "a measurement is not the condition"),
    ("chronic kidney disease", "egfr", "a test result is not the disease"),
    ("type 2 diabetes", "type 1 diabetes", "different diseases"),
    ("atrial fibrillation", "ventricular fibrillation", "VF is cardiac arrest; AF usually is not"),
    ("fainting", "cardiac arrest", "a person who fainted breathes and wakes; a person in cardiac arrest does not"),
    ("hypotension", "hypertension", "opposites"),
    ("hypoglycaemia", "hyperglycaemia", "opposites"),
    ("pulmonary hypertension", "hypertension", "lung circulation pressure vs systemic blood pressure"),
    ("coronary heart disease", "congenital heart disease", "both abbreviated CHD"),
    ("troponin", "heart attack", "a test is not a diagnosis"),
    ("angioplasty", "coronary angiography", "treatment vs imaging test"),
]
# ---------------------------------------------------------------- regional forms (drafted; all unreviewed)
# (term id, language, form, script) - script: "native" or "latin" (romanized). Sources: everyday usage drafted for
# this project; NOT reviewed by a medical translator. Telugu/Hindi native script for v1 terms stays in v1 records.
REGIONAL = [
    ("heart_attack", "hi", "dil ka daura", "latin"), ("heart_attack", "hi", "heart attack aaya", "latin"),
    ("heart_attack", "te", "gunde potu", "latin"), ("heart_attack", "te", "గుండెపోటు", "native"),
    ("heart_attack", "hi", "दिल का दौरा", "native"),
    ("cardiac_arrest", "hi", "dil ruk gaya", "latin"), ("cardiac_arrest", "te", "gunde aagipoyindi", "latin"),
    ("chest_pain", "hi", "seene mein dard", "latin"), ("chest_pain", "hi", "chhati mein dard", "latin"),
    ("chest_pain", "te", "chaati noppi", "latin"), ("chest_pain", "te", "ఛాతీ నొప్పి", "native"),
    ("chest_pain", "hi", "सीने में दर्द", "native"),
    ("breathlessness", "hi", "saans phoolna", "latin"), ("breathlessness", "te", "aayasam", "latin"),
    ("unconsciousness", "hi", "behosh", "latin"), ("unconsciousness", "te", "spruha ledu", "latin"),
    ("stroke", "hi", "lakwa", "latin"), ("stroke", "hi", "paralysis ka attack", "latin"),
    ("stroke", "te", "pakshavatham", "latin"),
    ("hypertension", "hi", "BP high hai", "latin"), ("hypertension", "hi", "uchch raktchaap", "latin"),
    ("hypertension", "hi", "उच्च रक्तचाप", "native"), ("hypertension", "te", "adhika raktapotu", "latin"),
    ("hypertension", "te", "BP ekkuva", "latin"),
    ("type_2_diabetes", "hi", "sugar ki bimari", "latin"), ("type_2_diabetes", "hi", "madhumeh", "latin"),
    ("type_2_diabetes", "hi", "मधुमेह", "native"), ("type_2_diabetes", "te", "madhumeham", "latin"),
    ("type_2_diabetes", "te", "షుగర్ వ్యాధి", "native"), ("type_2_diabetes", "te", "sugar vyadhi", "latin"),
    ("hypoglycaemia", "hi", "sugar kam ho gayi", "latin"), ("hypoglycaemia", "te", "sugar taggipoyindi", "latin"),
    ("dyslipidaemia", "hi", "cholesterol badha hua", "latin"), ("obesity", "hi", "motapa", "latin"),
    ("obesity", "te", "athi baruvu", "latin"), ("chronic_kidney_disease", "hi", "kidney kharab", "latin"),
    ("chronic_kidney_disease", "te", "kidney samasya", "latin"), ("anaemia", "hi", "khoon ki kami", "latin"),
    ("anaemia", "te", "raktaheenatha", "latin"), ("smoking", "hi", "bidi peena", "latin"),
    ("smokeless_tobacco", "hi", "gutka khana", "latin"), ("palpitations", "hi", "dil ki dhadkan tez", "latin"),
    ("palpitations", "te", "gunde dadaga", "latin"), ("fainting", "hi", "chakkar aakar girna", "latin"),
    ("hba1c", "hi", "teen mahine wala sugar test", "latin"), ("fasting_glucose", "hi", "khali pet sugar", "latin"),
    ("fasting_glucose", "te", "parigadupuna sugar", "latin"), ("ldl_cholesterol", "hi", "kharab cholesterol", "latin"),
    ("tuberculosis", "hi", "tibi", "latin"), ("asthma", "hi", "dama", "latin"), ("asthma", "te", "ubbasam", "latin"),
]


def _norm(t: str) -> str:
    return " ".join(t.lower().replace("-", " ").split())


def build(mesh: dict) -> dict:
    v1 = json.loads(V1.read_text(encoding="utf-8"))
    terms = []
    for t in v1["terms"]:
        corr = CORRECTIONS.get(t["id"], {})
        moves = corr.get("move", {})
        rel = {"synonyms": [], "narrower": [], "broader": [], "related_not_equivalent": [], "previous_names": []}
        patient = []
        for p in t["patient_terms_en"]:
            dest = moves.get(p)
            if dest == "drop":
                continue
            (rel[dest].append(p) if dest else patient.append(p))
        abbrevs = []
        for a in t["abbreviations"]:
            dest = moves.get(a)
            if dest == "drop":
                continue
            if dest:
                rel[dest].append(a)
                continue
            abbrevs.append({"text": a, "ambiguous": a.upper() in AMBIGUOUS,
                            "meanings": AMBIGUOUS.get(a.upper(), [t["medical_name"]])})
        spelling = [s for s in t["spelling_variants"] if moves.get(s) != "drop"]
        for k, v in EXTRA_RELATIONS.get(t["id"], {}).items():
            rel[k] += [x for x in v if x not in rel[k]]
        terms.append(_term(t["id"], t["kind"], t["medical_name"], patient, abbrevs, spelling, rel, t["emergency_term"],
                           translations=t.get("translations") or {}, source="v1", audit=corr.get("reason"),
                           mesh=mesh))
    for (tid, kind, name, patient, abbr, spell, narrower, broader, related, emergency) in NEW_TERMS:
        abbrevs = []
        for a in abbr:
            txt = a.replace(" (ambiguous)", "")
            abbrevs.append({"text": txt, "ambiguous": txt.upper() in AMBIGUOUS,
                            "meanings": AMBIGUOUS.get(txt.upper(), [name])})
        rel = {"synonyms": [], "narrower": list(narrower), "broader": list(broader),
               "related_not_equivalent": list(related), "previous_names": []}
        terms.append(_term(tid, kind, name, list(patient), abbrevs, list(spell), rel, emergency, translations={},
                           source="v2", audit=None, mesh=mesh))
    by_id = {t["id"]: t for t in terms}
    for tid, lang, form, script in REGIONAL:
        by_id[tid]["regional"].append({"language": lang, "script": script, "text": form,
                                       "provenance": "drafted for this project from common usage (2026-12-18)",
                                       "review_status": "unreviewed", "active": False})
    terms.sort(key=lambda t: t["id"])
    data = {
        "version": VERSION, "created": CREATED, "previous_version": v1["version"],
        "_about": "Phase 18B terminology v2. Research material for review: nothing here is clinically reviewed and no "
                  "entry is active. Runtime query expansion uses only entries whose review_status is 'reviewed' "
                  "(none yet); Phase 8 abbreviation expansion is unchanged. Emergency detection keeps its own "
                  "reviewed cue list. See docs/research/MEDICAL_TERMINOLOGY.md and MULTILINGUAL_TERMINOLOGY.md.",
        "code_systems": {
            "mesh": "Verified through NCBI E-utilities db=mesh (NLM). Descriptor UI and preferred heading only; MeSH "
                    "entry terms are NOT copied as synonyms (they include obsolete and misleading entries).",
            "umls": "not used: requires a UMLS Metathesaurus licence agreement",
            "snomed_ct": "not used: requires an affiliate licence (India is a member country via NRCeS) [LEGAL]",
            "loinc": "not mapped: LOINC licence acceptance and code verification not done in this phase",
            "icd": "not mapped: icd.who.int not reachable from this environment; no codes guessed",
            "medlineplus_connect": "not used: connect.medlineplus.gov not reachable from this environment"},
        "ambiguous_abbreviations": [{"text": k, "meanings": v} for k, v in sorted(AMBIGUOUS.items())],
        "non_equivalences": [{"a": a, "b": b, "why": w} for a, b, w in NON_EQUIVALENCES],
        "terms": terms,
    }
    problems = validate(data)
    if problems:
        raise SystemExit("terminology v2 invalid:\n  " + "\n  ".join(problems))
    return data


def _term(tid, kind, name, patient, abbrevs, spelling, rel, emergency, *, translations, source, audit, mesh):
    m = mesh.get(tid)
    return {"id": tid, "kind": kind, "preferred_term": name, "patient_terms": patient, "abbreviations": abbrevs,
            "spelling_variants": spelling, **rel, "emergency_term": emergency,
            "codes": {"mesh": m if m else {"status": "not_verified"}},
            "translations_v1": translations, "regional": [], "source": source,
            "audit_note": audit, "review_status": "unreviewed", "active": False}


def validate(data: dict) -> list[str]:
    out = []
    seen = set()
    noneq = {(_norm(x["a"]), _norm(x["b"])) for x in data["non_equivalences"]}
    noneq |= {(b, a) for a, b in noneq}
    for t in data["terms"]:
        if t["id"] in seen:
            out.append(f"duplicate id {t['id']}")
        seen.add(t["id"])
        eq = [_norm(t["preferred_term"])] + [_norm(x) for x in t["synonyms"] + t["patient_terms"]]
        for a in eq:
            for b in eq:
                if (a, b) in noneq:
                    out.append(f"{t['id']}: non-equivalent terms '{a}' and '{b}' are listed as equivalent")
        if t["active"] or t["review_status"] != "unreviewed":
            if len(set(t.get("reviewed_by") or [])) < 2:
                out.append(f"{t['id']}: active/reviewed entries need two recorded reviewers")
        for r in t["regional"]:
            if r["active"] and (r["review_status"] != "reviewed" or (t["emergency_term"] and not r.get("safety_ref"))):
                out.append(f"{t['id']}: regional form '{r['text']}' cannot be active")
    # the defining safety rule
    ids = {t["id"]: t for t in data["terms"]}
    ca, mi = ids.get("cardiac_arrest"), ids.get("heart_attack")
    if ca and mi:
        ca_eq = {_norm(x) for x in [ca["preferred_term"]] + ca["synonyms"] + ca["patient_terms"]}
        mi_eq = {_norm(x) for x in [mi["preferred_term"]] + mi["synonyms"] + mi["patient_terms"]}
        if ca_eq & mi_eq:
            out.append("cardiac arrest and myocardial infarction share equivalent wording")
    return out


# curated MeSH headings where the preferred term is not itself the heading (US spelling, plural or MeSH wording);
# the lookup still has to find exactly one descriptor, and the record says the heading was chosen by curation
MESH_HEADINGS = {
    "anaemia": "Anemia", "breathlessness": "Dyspnea", "dyslipidaemia": "Dyslipidemias", "hypoglycaemia": "Hypoglycemia",
    "haemoglobin": "Hemoglobins", "hba1c": "Glycated Hemoglobin", "echocardiogram": "Echocardiography",
    "creatinine": "Creatinine", "egfr": "Glomerular Filtration Rate", "tsh": "Thyrotropin", "troponin": "Troponin",
    "familial_hypercholesterolaemia": "Hyperlipoproteinemia Type II", "vitamin_d": "Vitamin D",
    "uric_acid": "Uric Acid", "potassium": "Potassium", "sodium": "Sodium", "apolipoprotein_b": "Apolipoproteins B",
    "hdl_cholesterol": "Cholesterol, HDL", "total_cholesterol": "Cholesterol", "waist_circumference":
    "Waist Circumference", "ferritin": "Ferritins", "heart_block": "Atrioventricular Block", "angina":
    "Angina Pectoris", "fainting": "Syncope", "cardiac_rehabilitation": "Cardiac Rehabilitation",
    "smokeless_tobacco": "Tobacco, Smokeless", "alcohol_use": "Alcohol Drinking", "air_pollution": "Air Pollution",
    "stress_test": "Exercise Test", "salt_intake": "Sodium Chloride, Dietary", "blood_pressure_reading":
    "Blood Pressure Determination", "palpitations": "Palpitation", "fasting_glucose": "Blood Glucose",
    "postprandial_glucose": "Postprandial Period", "slurred_speech": "Dysarthria",
}


MESH_BROADER = {"fasting_glucose", "postprandial_glucose", "creatinine", "potassium", "sodium", "total_cholesterol"}


def verify_mesh(data_terms: list[tuple[str, str]]) -> dict:
    from preventvital.knowledge.acquisition import fetch

    out = {}
    for tid, name in data_terms:
        heading = MESH_HEADINGS.get(tid, name.split(" (")[0])
        q = urllib.parse.quote(f'"{heading}"[MeSH Terms]')
        try:
            res = json.loads(fetch(f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=mesh&retmode=json"
                                   f"&term={q}", expect="json").data)["esearchresult"]
            ids = res.get("idlist") or []
            if len(ids) != 1:
                out[tid] = {"status": "no_unique_match", "query": heading, "matches": len(ids),
                            "checked_on": CREATED}
                continue
            summ = json.loads(fetch("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=mesh&retmode=json"
                                    f"&id={ids[0]}", expect="json").data)["result"][ids[0]]
            terms = summ.get("ds_meshterms") or []
            out[tid] = {"status": "verified", "ui": summ.get("ds_meshui"), "heading": terms[0] if terms else None,
                        "query": heading, "checked_on": CREATED, "via": "NCBI E-utilities db=mesh",
                        "match": "curated_heading" if tid in MESH_HEADINGS else "preferred_term",
                        "relation": "broader_heading" if tid in MESH_BROADER else "equivalent_heading"}
        except Exception as exc:  # noqa: BLE001 - recorded
            out[tid] = {"status": "lookup_failed", "error": type(exc).__name__, "checked_on": CREATED}
        time.sleep(0.8)  # E-utilities etiquette (3 requests/second without an API key)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--verify-mesh", action="store_true")
    a = ap.parse_args(argv)
    mesh = json.loads(MESH_CACHE.read_text()) if MESH_CACHE.exists() else {}
    if a.verify_mesh:
        draft = build({})
        mesh = verify_mesh([(t["id"], t["preferred_term"]) for t in draft["terms"]])
        MESH_CACHE.write_text(json.dumps(mesh, indent=1, sort_keys=True) + "\n")
    text = json.dumps(build(mesh), indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if a.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("terminology_v2.json is stale; run tools/build_terminology_v2.py")
            return 1
        print("terminology v2 up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
