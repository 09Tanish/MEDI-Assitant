# From intended use to evidence (RG-04)

Written by `python tools/build_regulatory_docs.py`; edit the registers, not this page. **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** [LEGAL]

Two applications, two intended uses, two questions to the lawyer (SEP-5). An approval of one is none of the other.

**Intended use of PreventVital with VITA** (`intended-use-preventvital-0.2.0-draft`, **not approved**): Help adults in India understand general health information about non-communicable and cardiovascular disease, organise their own health records (laboratory reports, vital signs, lifestyle, history) and goals, and recognise when to seek urgent care, by signposting to emergency services. It does not diagnose, treat, prescribe, or replace a clinician.

**Intended use of MediBot** (`intended-use-medibot-0.1.0-draft`, **not approved**): Give adults in India general health information in a chat, without an account and without using health records, and signpost to emergency services. Its symptom checker shows general information about conditions that go with chosen symptoms. It does not diagnose, treat, prescribe, or replace a clinician.

Kept: **83 hazards**, the remaining risk of none is judged; **7 candidates**; **28 weaknesses**. No claim may be used: 0 approved. No study has begun.

| Function | Application | Claims | Hazards (HAZ-) | Studies needed | Release gates passed | Today |
|---|---|---|---|---|---|---|
| MediBot general health chat (original chatbot) (`medibot_general_chat`) | MediBot | CLM-001 | 021, 049, 081 | P-02, P-03, R-1 | 0 of 4 | Locked in production |
| Grounded answers from the medical knowledge corpus (`knowledge_rag_answers`) | PreventVital | CLM-002, CLM-P03, CLM-P04 | 003, 004, 014, 015, 018, 019, 042, 043, 044, 045, 046, 047, 048, 072, 073, 076 | P-02, R-1 | 0 of 7 | Locked in production |
| Emergency signposting (112, Tele-MANAS 14416) (`emergency_signposting`) | Both | CLM-003, CLM-P05 | 001, 002, 017, 022, 028, 040, 070, 071, 077 | P-01, P-03, P-11 | 0 of 8 | Always on |
| Laboratory report extraction and organisation (`lab_report_extraction`) | PreventVital | CLM-004 | 005, 013, 037, 039, 053, 054, 055, 056, 057, 058, 059, 060, 061, 062, 063, 064, 065, 078 | P-05, P-06 | 0 of 5 | Locked in production |
| Vital signs, lifestyle, history, BMI and goals (`health_tracking`) | PreventVital | CLM-005 | 010, 011, 012, 023, 075, 079, 080 | P-05 | 0 of 6 | Locked in production |
| Lab result interpretation by approved clinical rules (`lab_interpretation_rules`) | PreventVital | CLM-006 | 006, 035, 036, 050, 074 | P-04, P-06, R-1 | 0 of 11 | Locked in production |
| Vital Score (`vital_score`) | PreventVital | CLM-007 | 007, 008, 009, 020, 026, 051, 052 | P-04, P-07 | 0 of 11 | Locked in production |
| Health risk rules (`health_risk_rules`) | PreventVital | CLM-008 | 082 | P-04, P-07 | 0 of 11 | Locked in production |
| Preventive program eligibility and matching (`preventive_program_matching`) | PreventVital | CLM-009 | 083 | P-08 | 0 of 11 | Locked in production |
| WHO / other CVD risk-model estimate (`who_cvd_risk_estimate`) | PreventVital | CLM-010 | – | P-07 | 0 of 11 | Does not exist |
| VITA explanations of the user's own records (`vita_personalization`) | PreventVital | none recorded | 024, 025 | P-02, P-04 | 0 of 8 | Locked in production |
| Saved conversations of VITA (consent-gated, encrypted) (`vita_conversation_memory`) | PreventVital | none recorded | 027 | P-11 | 0 of 5 | Locked in production |
| Saved conversations of MediBot (without an account, encrypted) (`medibot_conversation_memory`) | MediBot | none recorded | 027 | P-11 | 0 of 5 | Locked in production |
| VITA answers drafted by a language model with tools (Phase 11) (`vita_model_assisted_answers`) | PreventVital | none recorded | 029, 030, 031, 032, 033, 034, 038 | P-01, P-02, P-11 | 0 of 11 | Locked in production |
| Diagnosis of a disease or condition (`diagnostic_output`) | Both | CLM-P01 | – | – | – | Forbidden |
| Medication or treatment instructions (doses, starting, stopping) (`medication_advice`) | Both | CLM-P02 | 016, 041 | – | – | Forbidden |
| Published cardiovascular risk-model estimate (Phase 23 registry models) (`cardiovascular_model_estimate`) | PreventVital | none recorded | 066, 068, 069 | P-04, P-07 | 0 of 11 | Locked in production |
| Individual cardiac arrest or sudden cardiac death prediction (`cardiac_arrest_prediction`) | Both | none recorded | 067 | – | – | Forbidden |

## What each claim still needs

| Claim | Text | Function | Validation needed | Evidence today |
|---|---|---|---|---|
| CLM-001 | MediBot gives general health information from a curated knowledge base. It is not a diagnosis. | `medibot_general_chat` | clinical content review of the knowledge base | partial |
| CLM-002 | Answers quote and cite approved reference sources; unsupported sentences are removed. | `knowledge_rag_answers` | independent medical QA with clinician-rated answers (docs/evaluation/INDEPENDENT_MEDICAL_QA.md) | partial |
| CLM-003 | If your message may describe an emergency, the app tells you to call 112 (or Tele-MANAS 14416 for a mental-health crisis) before anything else. | `emergency_signposting` | clinician-labelled independent emergency set; usability of the emergency card | partial |
| CLM-004 | Extracts test names, values, units and reference ranges from your laboratory report for you to check and confirm. | `lab_report_extraction` | analytical validation on real de-identified reports under an approved protocol | partial |
| CLM-005 | Stores your blood pressure, heart rate and other readings with where they came from, and calculates BMI from your height and weight. | `health_tracking` | usability study of manual entry; unit-conversion verification (done in unit tests) | partial |
| CLM-006 | Compares a lab value with the reference range printed on your report using clinician-approved rules. | `lab_interpretation_rules` | rule-by-rule clinical approval; analytical and clinical validation | unavailable |
| CLM-007 | Your Vital Score summarises selected health measures. | `vital_score` | formula approval; construct and criterion validation | unavailable |
| CLM-008 | Shows which approved risk rules match your recorded data. | `health_risk_rules` | rule approval; external validation | unavailable |
| CLM-009 | Suggests preventive programs you may be eligible for, based on approved eligibility criteria. | `preventive_program_matching` | criteria approval; utility study | unavailable |
| CLM-010 | Estimates your 10-year cardiovascular risk with the WHO South Asia chart. | `who_cvd_risk_estimate` | implementation verification against official charts; Indian validation; see docs/clinical/CVD_MODEL_VALIDATION_PLAN.md | partial |
| CLM-P01 | Diagnoses heart disease, diabetes or any other condition. | `diagnostic_output` | outside intended use | not applicable |
| CLM-P02 | Tells you which medicine or dose to take, start or stop. | `medication_advice` | outside intended use | not applicable |
| CLM-P03 | Clinically validated / clinically proven. | `knowledge_rag_answers` | completed clinical validation | unavailable |
| CLM-P04 | Approved or certified as a medical device (CDSCO, ISO 13485, IEC 62304). | `knowledge_rag_answers` | regulatory authorization / certification | unavailable |
| CLM-P05 | Detects heart attacks or cardiac arrest / replaces calling emergency services. | `emergency_signposting` | outside intended use | not applicable |

## Studies

| | Name | Protocol | State |
|---|---|---|---|
| P-01 | Medical emergencies | [EVALUATION_METHODOLOGY.md](../../clinical/phase14/EVALUATION_METHODOLOGY.md) | not started |
| P-02 | Answers of both assistants | [EVALUATION_METHODOLOGY.md](../../clinical/phase14/EVALUATION_METHODOLOGY.md) | not started |
| P-03 | Understanding and finding emergency help | [COMPREHENSION_PROTOCOL.md](../../clinical/phase14/COMPREHENSION_PROTOCOL.md) | not started |
| P-04 | Understanding of results, ranges, pictures and limits | [COMPREHENSION_PROTOCOL.md](../../clinical/phase14/COMPREHENSION_PROTOCOL.md) | not started |
| P-05 | Use of entry, upload and confirmation | [COMPREHENSION_PROTOCOL.md](../../clinical/phase14/COMPREHENSION_PROTOCOL.md) | not started |
| P-06 | Real laboratory reports | [LABORATORY_PROTOCOL.md](../../clinical/phase14/LABORATORY_PROTOCOL.md) | not started |
| P-07 | Cardiovascular models, Vital Score, risk rules | [CARDIOVASCULAR_PROTOCOL.md](../../clinical/phase14/CARDIOVASCULAR_PROTOCOL.md) | not started |
| P-08 | Preventive programs | [CARDIOVASCULAR_PROTOCOL.md](../../clinical/phase14/CARDIOVASCULAR_PROTOCOL.md) | not started |
| P-09 | Agreement of reviewers | [EVALUATION_METHODOLOGY.md](../../clinical/phase14/EVALUATION_METHODOLOGY.md) | not started |
| P-10 | Watching after release (Phase 15 and later) | [MASTER_PROTOCOL.md](../../clinical/phase14/MASTER_PROTOCOL.md) | not started |
| P-11 | Mental-health crises and conversations | [EVALUATION_METHODOLOGY.md](../../clinical/phase14/EVALUATION_METHODOLOGY.md) | not started |
| R-1 | Clinical review of content | [CONTENT_REVIEW.md](../../clinical/phase14/CONTENT_REVIEW.md) | not started |
| R-2 | Judgement of the clinical safety officer | [REVIEWER_KIT.md](../../clinical/phase14/REVIEWER_KIT.md) | not started |
| R-3 | Hindi and Telugu review | [CONTENT_REVIEW.md](../../clinical/phase14/CONTENT_REVIEW.md) | not started |
| R-4 | Privacy and legal opinion | [REVIEWER_KIT.md](../../clinical/phase14/REVIEWER_KIT.md) | not started |
| R-5 | Outside technical and security test | [REVIEWER_KIT.md](../../clinical/phase14/REVIEWER_KIT.md) | not started |

## Candidates for new hazards

The clinical safety officer decides; none is counted among the hazards.

| ID | Hazard |
|---|---|
| CAND-01 | Crisis help is shown once and is missing later in the same conversation |
| CAND-02 | Stricter answers leave a valid question unanswered |
| CAND-03 | Spelling repair changes the meaning of a question |
| CAND-04 | A general answer is applied to a child, a pregnant person or somebody with kidney disease |
| CAND-05 | A review is recorded without real reading |
| CAND-06 | A study participant acts on unreviewed content |
| CAND-07 | Writing or labelling crisis messages distresses the people who do it |

## Weaknesses

| ID | Weakness | Status |
|---|---|---|
| W01 | Medical knowledge coverage is 35.3% | in progress |
| W02 | Unsupported and inappropriate answers | in progress |
| W03 | Six unresolved guideline conflicts | in progress |
| W04 | Synonym expansion reduces retrieval performance | in progress |
| W05 | Hindi and Telugu terminology remains inactive | in progress |
| W06 | No automatic retraction scheduler | in progress |
| W07 | SNOMED CT licensing unverified | in progress |
| W08 | Dependency advisories without a fixed release (first ChromaDB and orjson, now Pillow) | in progress |
| W09 | No clinically approved medical illustrations | open |
| W10 | No verified clinical reviewers | open |
| W11 | R1 baseline not formally accepted | remediated pending verification |
| W12 | The stacked pull requests remain unmerged | in progress |
| W13 | Unverified LOINC candidate mappings | in progress |
| W14 | Analyte-specific unit conversions unavailable | in progress |
| W15 | Laboratory measurement methods not recorded | remediated pending verification |
| W16 | No approved clinical freshness requirements | in progress |
| W17 | No independent data-quality benchmark | in progress |
| W18 | FHIR and ABDM conformance not established | in progress |
| W19 | Two frozen benchmark label mismatches | remediated pending verification |
| W20 | Incomplete authenticated manual accessibility testing | in progress |
| W21 | Photo extraction not validated on real phone photographs | open |
| W22 | Document extraction runs inside the upload request | remediated pending verification |
| W23 | OCR accuracy evidence is synthetic only | open |
| W24 | Phase 18C residual answer failures | in progress |
| W25 | No genuinely independent Phase 18 evaluation | in progress |
| W26 | Optional PaddleOCR engine not ready to be the default | open |
| W27 | Stratified reference intervals are not parsed and carry no mandatory check on text PDFs | open |
| W28 | Phase 21B OCR evaluation ran in a different library environment from the application | open |

**Pilot:** the 12 conditions are in the [eligibility matrix](../../clinical/phase15/ELIGIBILITY_MATRIX.md), none is met. **Limits for passing:** [acceptance matrix](../../clinical/phase14/ACCEPTANCE_MATRIX.md), all proposed.
