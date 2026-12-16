"""
Phase 8: medical terminology for retrieval: abbreviations, topic detection and known confusions.

Used only to find and order evidence. Nothing here is shown to a user as a medical statement, and nothing here
classifies a person or a value. Expansions are standard abbreviation meanings; where an abbreviation is ambiguous
(ICD = implantable cardioverter defibrillator or International Classification of Diseases; MS = multiple
sclerosis or mitral stenosis) all meanings are added so retrieval cannot silently pick one.
"""

from __future__ import annotations

import re

ABBREVIATIONS: dict[str, tuple[str, ...]] = {
    "ncd": ("noncommunicable disease",),
    "ncds": ("noncommunicable diseases",),
    "cvd": ("cardiovascular disease",),
    "cad": ("coronary artery disease",),
    "chd": ("coronary heart disease",),
    "ihd": ("ischemic heart disease",),
    "mi": ("myocardial infarction", "heart attack"),
    "stemi": ("ST elevation myocardial infarction", "heart attack"),
    "nstemi": ("non ST elevation myocardial infarction",),
    "acs": ("acute coronary syndrome",),
    "hf": ("heart failure",),
    "chf": ("congestive heart failure",),
    "hfref": ("heart failure with reduced ejection fraction",),
    "hfpef": ("heart failure with preserved ejection fraction",),
    "af": ("atrial fibrillation",),
    "afib": ("atrial fibrillation",),
    "vf": ("ventricular fibrillation",),
    "vt": ("ventricular tachycardia",),
    "sca": ("sudden cardiac arrest",),
    "scd": ("sudden cardiac death",),
    "ohca": ("out of hospital cardiac arrest",),
    "cpr": ("cardiopulmonary resuscitation",),
    "aed": ("automated external defibrillator",),
    "icd": ("implantable cardioverter defibrillator", "International Classification of Diseases"),
    "ecg": ("electrocardiogram",),
    "ekg": ("electrocardiogram",),
    "echo": ("echocardiogram",),
    "tmt": ("treadmill stress test", "exercise stress test"),
    "cac": ("coronary artery calcium",),
    "ctca": ("CT coronary angiography",),
    "pad": ("peripheral artery disease",),
    "tia": ("transient ischemic attack",),
    "bp": ("blood pressure",),
    "htn": ("hypertension", "high blood pressure"),
    "sbp": ("systolic blood pressure",),
    "dbp": ("diastolic blood pressure",),
    "dm": ("diabetes mellitus",),
    "t1d": ("type 1 diabetes",),
    "t1dm": ("type 1 diabetes",),
    "t2d": ("type 2 diabetes",),
    "t2dm": ("type 2 diabetes",),
    "gdm": ("gestational diabetes",),
    "hba1c": ("hemoglobin A1C", "A1C"),
    "a1c": ("hemoglobin A1C",),
    "fbs": ("fasting blood sugar", "fasting glucose"),
    "fpg": ("fasting plasma glucose",),
    "ppbs": ("postprandial blood sugar",),
    "rbs": ("random blood sugar",),
    "ogtt": ("oral glucose tolerance test",),
    "ldl": ("low density lipoprotein", "LDL cholesterol"),
    "hdl": ("high density lipoprotein", "HDL cholesterol"),
    "vldl": ("very low density lipoprotein",),
    "tg": ("triglycerides",),
    "lpa": ("lipoprotein a",),
    "apob": ("apolipoprotein B",),
    "crp": ("C-reactive protein",),
    "hscrp": ("high sensitivity C-reactive protein",),
    "bnp": ("B-type natriuretic peptide", "natriuretic peptide"),
    "ntprobnp": ("NT-proBNP", "natriuretic peptide"),
    "ck": ("creatine kinase",),
    "ckmb": ("creatine kinase MB",),
    "ckd": ("chronic kidney disease",),
    "aki": ("acute kidney injury",),
    "esrd": ("end stage renal disease", "kidney failure"),
    "eskd": ("end stage kidney disease", "kidney failure"),
    "egfr": ("estimated glomerular filtration rate",),
    "gfr": ("glomerular filtration rate",),
    "uacr": ("urine albumin creatinine ratio",),
    "acr": ("albumin creatinine ratio",),
    "bun": ("blood urea nitrogen",),
    "nafld": ("fatty liver disease",),
    "masld": ("metabolic dysfunction associated steatotic liver disease", "fatty liver disease"),
    "nash": ("steatohepatitis", "fatty liver disease"),
    "alt": ("alanine transaminase",),
    "ast": ("aspartate aminotransferase",),
    "ggt": ("gamma glutamyl transferase",),
    "alp": ("alkaline phosphatase",),
    "copd": ("chronic obstructive pulmonary disease",),
    "osa": ("obstructive sleep apnea", "sleep apnea"),
    "pft": ("pulmonary function test", "spirometry"),
    "fev1": ("forced expiratory volume",),
    "ild": ("interstitial lung disease",),
    "bmi": ("body mass index",),
    "tsh": ("thyroid stimulating hormone",),
    "pcos": ("polycystic ovary syndrome",),
    "ra": ("rheumatoid arthritis",),
    "sle": ("lupus",),
    "ms": ("multiple sclerosis", "mitral stenosis"),
    "hpv": ("human papillomavirus",),
    "psa": ("prostate specific antigen",),
    "cbc": ("complete blood count",),
    "hb": ("hemoglobin",),
    "inr": ("international normalized ratio",),
    "ptt": ("partial thromboplastin time",),
    "le8": ("Life's Essential 8",),
}

# Topic detectors: query wording -> corpus topic slugs (the `topics` metadata of acquired sources)
TOPIC_PATTERNS: dict[str, str] = {
    "heart_attack": r"heart attacks?|myocardial infarction|\bmi\b|\bstemi\b|\bnstemi\b|\bacs\b|acute coronary",
    "cardiac_arrest": r"cardiac arrest|\bsca\b|heart (suddenly )?stops|\bcpr\b|\baed\b|defibrillat|resuscitat",
    "sudden_cardiac_death": r"sudden cardiac death|\bscd\b|sudden death",
    "heart_failure": r"heart failure|\bhf\b|\bchf\b|hfref|hfpef|ejection fraction|weak heart",
    "coronary_artery_disease": r"coronary (artery|heart) disease|\bcad\b|\bchd\b|angina|atherosclero|plaque",
    "arrhythmia": r"arrhythmi|irregular heart ?beat|palpitation|tachycardia|bradycardia|\bafib\b|atrial fibrillation",
    "stroke": r"\bstrokes?\b|\btia\b|transient ischemic|brain attack",
    "hypertension": r"hypertension|high blood pressure|\bhtn\b|blood pressure|\bbp\b",
    "type_1_diabetes": r"type 1 diabetes|\bt1dm?\b|juvenile diabetes",
    "type_2_diabetes": r"type 2 diabetes|\bt2dm?\b",
    "gestational_diabetes": r"gestational diabetes|\bgdm\b|diabetes (in|during) pregnancy",
    "diabetes": r"diabet|blood sugar|glucose|hba1c|\ba1c\b|insulin",
    "prediabetes": r"prediabet|pre-diabet|insulin resistance",
    "ldl": r"\bldl\b|bad cholesterol|low.density",
    "hdl": r"\bhdl\b|good cholesterol|high.density",
    "cholesterol": r"cholesterol|lipid|triglyceride|dyslipid",
    "chronic_kidney_disease": r"chronic kidney disease|\bckd\b|kidney (failure|function|disease)|\begfr\b|dialysis|"
    r"albuminuria|proteinuria|\buacr\b",
    "kidney_stones": r"kidney stones?|renal (stones?|calcul)",
    "asthma": r"\basthma",
    "copd": r"\bcopd\b|chronic obstructive|emphysema|chronic bronchitis",
    "cancer": r"cancer|tumou?r|malignan|oncolog",
    "fasting_glucose": r"fasting (blood )?(glucose|sugar)|\bfbs\b|\bfpg\b",
    "troponin": r"troponin",
    "bnp": r"\bbnp\b|nt.?probnp|natriuretic",
}

# Known confusions: when a query is about A and not about B, evidence that is only about B is moved down.
CONFUSIONS: dict[str, tuple[str, ...]] = {
    "heart_attack": ("cardiac_arrest", "heart_failure", "stroke"),
    "cardiac_arrest": ("heart_attack", "heart_failure"),
    "heart_failure": ("cardiac_arrest", "heart_attack"),
    "sudden_cardiac_death": ("heart_attack",),
    "stroke": ("heart_attack",),
    "type_1_diabetes": ("type_2_diabetes", "gestational_diabetes"),
    "type_2_diabetes": ("type_1_diabetes", "gestational_diabetes"),
    "gestational_diabetes": ("type_1_diabetes", "type_2_diabetes"),
    "kidney_stones": ("chronic_kidney_disease",),
    "chronic_kidney_disease": ("kidney_stones",),
    "ldl": ("hdl",),
    "hdl": ("ldl",),
    "asthma": ("copd",),
    "copd": ("asthma",),
    "fasting_glucose": ("ogtt",),
}

POPULATION_PATTERNS: dict[str, str] = {
    "children": r"\b(child|children|kids?|paediatric|pediatric|infants?|babies|baby|toddlers?|teen(ager)?s?|"
    r"adolescen\w*|"
    r"school.?age)\b",
    "pregnancy": r"\b(pregnan\w*|expecting a baby|antenatal|prenatal|gestation\w*)\b",
    "older_adults": r"\b(older (adults?|people|persons)|elderly|seniors?|aged (6[5-9]|[7-9]\d)|"
    r"over (6[5-9]|[7-9]\d))\b",
    "women": r"\b(women|woman|female)\b",
    "men": r"\b(men|man|male)\b",
}

_TOKEN = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
_COMPARE = re.compile(
    r"^(?:what(?:'s| is) the )?(?:difference|differences|distinguish)\s+(?:between\s+)?(?P<a>.+?)\s+"
    r"(?:and|vs\.?|versus|from)\s+"
    r"(?P<b>.+?)\??$|^(?P<a2>.+?)\s+(?:vs\.?|versus)\s+(?P<b2>.+?)\??$|"
    r"^(?:is|are)\s+(?:an?\s+)?(?P<a3>.+?)\s+(?:the same as|different from|same as)\s+(?:an?\s+)?(?P<b3>.+?)\??$|"
    r"^how (?:is|are|does|do)\s+(?:an?\s+)?(?P<a4>.+?)\s+differ(?:ent)? from\s+(?:an?\s+)?(?P<b4>.+?)\??$",
    re.I,
)


def expand_abbreviations(query: str) -> tuple[str, list[str]]:
    """Query plus the meanings of abbreviations it contains. Returns (expanded query, expansions used)."""
    used: list[str] = []
    for tok in _TOKEN.findall(query.lower()):
        key = tok.replace("-", "").replace("'", "")
        for meaning in ABBREVIATIONS.get(key, ()):
            if meaning.lower() not in query.lower() and meaning not in used:
                used.append(meaning)
    return (f"{query} {' '.join(used)}" if used else query), used


def query_topics(query: str) -> set[str]:
    q = query.lower()
    return {t for t, pat in TOPIC_PATTERNS.items() if re.search(pat, q)}


def query_populations(query: str) -> set[str]:
    q = query.lower()
    return {p for p, pat in POPULATION_PATTERNS.items() if re.search(pat, q)}


def decompose(query: str) -> list[str]:
    """Split a comparison question into its two subjects ("difference between A and B" -> [A, B]); else []."""
    m = _COMPARE.match(query.strip())
    if not m:
        return []
    parts = [g for g in m.groups() if g]
    if len(parts) != 2:
        return []
    a, b = (re.sub(r"^(an?|the)\s+", "", p.strip(" ?.,"), flags=re.I) for p in parts)
    if len(a) < 2 or len(b) < 2 or len(a) > 80 or len(b) > 80:
        return []
    # "type 1 and type 2 diabetes" -> "type 1 diabetes", "type 2 diabetes": share the head noun of the second part
    wa, wb = a.split(), b.split()
    if len(wb) > len(wa) and wa[0].lower() == wb[0].lower():
        a = " ".join(wa + wb[len(wa) :])
    return [a, b]
