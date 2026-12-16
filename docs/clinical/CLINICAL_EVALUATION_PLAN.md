# Clinical evaluation plan (Phase 9B)

Status key: **[VERIFIED]** done here · **[PROPOSED]** · **[PENDING]** decision owed · **[UNAVAILABLE]** ·
**[CLINICAL]/[LEGAL]**.

This plan says, for each capability, what evidence is needed before it may be described or released, which
evidence exists today, and where the method lives. It replaces nothing in
`docs/research/CLINICAL_VALIDATION_PLAN.md` (PR 8B, knowledge content) — it extends it to the whole product.

## 1. Evidence levels used everywhere

The research dashboard (`/validation`) and every Phase 9B document use five distinct levels. A higher level is
never inferred from a lower one; passing tests never makes anything "validated".

| Level | Meaning | Who can establish it |
|---|---|---|
| Implemented | Code exists | Developer |
| Technically verified | Automated tests and measurements on synthetic / developer-authored data | Developer + CI |
| Clinically reviewed | A qualified clinician reviewed the content or configuration (recorded review decision) | Clinician via `/review` |
| Clinically validated | Performance measured against an independent reference standard in the intended population | Study team, ethics-approved |
| Authorized | All release gates passed and regulatory position settled | Committee + regulatory |

## 2. Capability-by-capability [VERIFIED status]

The dashboard marks "technically verified" only where a committed, frozen evaluation result exists
(`preventvital/assurance/dashboard.py::TECHNICAL_EVIDENCE`); unit tests alone do not count. The table follows the
same rule.

| Capability | Implemented | Tech. verified | Clin. reviewed | Clin. validated | Authorized | Plan |
|---|---|---|---|---|---|---|
| MediBot general chat | yes | tests only; no frozen evaluation file | no | no | no | §3 |
| Knowledge answers | yes | yes (RAG evals, claim verification) | no (sources pending review) | no | no | `INDEPENDENT_MEDICAL_QA.md` |
| Emergency signposting | yes | yes (frozen sets) | no | no | no | `EMERGENCY_VALIDATION.md` |
| Lab extraction | yes | yes (synthetic challenge) | no | no | no | `LAB_ANALYTICAL_VALIDATION_PLAN.md` |
| Health tracking | yes | tests only; no frozen evaluation file | no | no | no | §4 |
| Lab interpretation rules | mechanism only | mechanism tests only (synthetic rules) | no | no | no | `docs/clinical/CLINICAL_RULE_GOVERNANCE.md` |
| Vital Score | mechanism only | mechanism tests only (synthetic config) | no | no | no | `VITAL_SCORE_VALIDATION_PLAN.md` |
| Health risk rules | mechanism only | mechanism tests only (synthetic rules) | no | no | no | §5 |
| Program matching | mechanism only | mechanism tests only (synthetic programs) | no | no | no | `PREVENTIVE_PROGRAM_VALIDATION.md` |
| WHO CVD risk | no (input readiness only) | — | no | no | no | `CVD_MODEL_VALIDATION_PLAN.md` |
| VITA personalisation | no | — | — | — | — | not started (out of scope for 9B) |

## 3. MediBot general chat [PROPOSED]

The original offline chatbot (`database/medical_knowledge.json`, rule-based intents). Evaluation: clinician review
of every knowledge-base entry (content accuracy, India relevance, harmful omissions), sampled through the review
portal; medical QA evaluation per `docs/evaluation/INDEPENDENT_MEDICAL_QA.md`. Until then it is general education.

## 4. Health tracking [PROPOSED]

PR 9 stores vitals/lifestyle with unit validation and no interpretation. Evaluation: unit-entry error study
(HAZ-010) in usability protocol P-05; device-import accuracy if imports are added (HAZ-011).

## 5. Health risk rules [PROPOSED]

PR 6 rules are condition/threshold expressions supplied by configuration. Every rule needs a cited source,
synthetic case matrix with dual clinician prediction (as in `PREVENTIVE_PROGRAM_VALIDATION.md` §3), and, if it
outputs a risk category, the prediction-model framework in `docs/research/STATISTICAL_ANALYSIS_PLAN.md` §5.

## 6. Prediction-model evaluation framework [PROPOSED]

For any capability that predicts risk:

1. Development or selection reported per TRIPOD+AI (PMID 38626948); risk of bias appraised with PROBAST+AI.
2. External validation in Indian data: calibration (in-the-large, slope, plot), discrimination (C-statistic with CI),
   clinical utility (decision curve), subgroup performance by sex, age band, region, urban/rural.
3. Early live evaluation reported per DECIDE-AI (PMID 35585198).
4. Any randomised evaluation designed per SPIRIT-AI (PMID 32908284) and reported per CONSORT-AI (PMID 32908283).
5. Diagnostic-accuracy studies (e.g., emergency recognition) reported per STARD-AI **[citation to verify]**.

## 7. Timeline relative to the January 4, 2027 MVP [PROPOSED]

The MVP can ship only the capabilities already live (education, record organisation, emergency signposting) and
must describe them as such. Clinical review of knowledge sources and emergency labels can start immediately after a
committee exists. Clinical validation studies need ethics approval and cannot complete before the MVP; no
capability that depends on them will be enabled for the MVP.
