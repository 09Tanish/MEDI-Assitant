# Vital Score: validation plan (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** not yet run · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]**.
Claim CLM-007 · capability `vital_score` (`runtime_release_gate`) · hazards HAZ-007 (unapproved configuration in production),
HAZ-008 (synthetic configuration in production), HAZ-009 (missing data read as normal or poor), HAZ-020 (over-trust).

## 1. Status today [VERIFIED]

* No Vital Score formula is approved. In production `GET /api/v1/vital-score` returns
  `scoring_configuration_unavailable` (PR 5). Phase 9B adds a second, independent lock: even an approved
  configuration is refused unless every release gate for `vital_score` has a current `passed` decision recorded by
  the right role (`preventvital/assurance/gates.py`; tests in `tests/assurance/test_release_gates.py`).
* The engine (`preventvital/score/engine.py`) contains no thresholds or weights; missing inputs are excluded and
  reported, never scored as poor (tested in `tests/score`).
* No formula has been activated in this phase.

## 2. The question the score must answer [PENDING: CLINICAL]

The product brief describes a 0–100 "Vital Score". Before any validation can start, the clinical committee must
decide what construct it measures. Two options exist:

| Option | Meaning | Consequence |
|---|---|---|
| A. Cardiovascular-health construct | A summary of health behaviours and factors, like a health-behaviour index | Validate as a *measurement* (construct validity, reliability), not as a risk prediction |
| B. Risk summary | Higher score = lower predicted risk of an outcome | It becomes a prediction model: needs outcome data, TRIPOD+AI development and external validation (`CVD_MODEL_VALIDATION_PLAN.md`); much heavier |

Option A is the lower-risk path for the January 2027 MVP and is the one this plan details.

## 3. Life's Essential 8 investigation [VERIFIED source; PROPOSED use]

The American Heart Association's **Life's Essential 8** (Lloyd-Jones DM et al., *Circulation* 2022;
PMID 35766027, verified via PubMed esummary on 2026-12-16) defines a 0–100 cardiovascular-health score from eight
metrics: diet, physical activity, nicotine exposure, sleep health, body-mass index, blood lipids (non-HDL
cholesterol), blood glucose (or HbA1c) and blood pressure.

What PreventVital already collects (PR 2 labs, PR 9 vitals/lifestyle):

| LE8 metric | Data PreventVital stores | Gap |
|---|---|---|
| Diet | PR 9 lifestyle: diet entries (self-report, free categories) | LE8 uses a specific diet questionnaire (MEPA / HEI-based) — not collected |
| Physical activity | PR 9 activity minutes (self-report) | Moderate/vigorous split must match LE8 definitions **[CLINICAL]** |
| Nicotine exposure | PR 9 tobacco status | Second-hand smoke and smokeless tobacco (common in India) need a definition |
| Sleep | PR 9 sleep duration | Available |
| BMI | PR 9 height/weight | South Asian BMI cut-offs differ from those used in LE8 **[CLINICAL]** |
| Lipids | PR 2 lab extraction (total cholesterol, HDL) | Non-HDL derivable only when both are confirmed |
| Glucose / HbA1c | PR 2 lab extraction | Available when confirmed |
| Blood pressure | PR 9 BP readings | Available |

**Decision points [PENDING: CLINICAL]**

1. Adopt LE8 scoring *as published*, adapt it for Indian adults, or use a different construct. Adapting it makes it
   a new instrument that needs its own validation.
2. Whether the AHA's scoring tables may be reproduced in software **[LEGAL]** (the paper is copyrighted; the
   points tables would be implemented from the publication, not copied text).
3. The South Asian BMI and waist-circumference question.

**No LE8 points table has been encoded in this repository.** An LE8 configuration would be authored by a clinician
through the PR 5 configuration schema and go through the PR 5 approval workflow plus the Phase 9B gates.

## 4. Validation steps (Option A) [PROPOSED]

| Step | Method | Data | Gate |
|---|---|---|---|
| 1. Specification review | Two clinicians independently review the configuration against its source | Configuration file | `evidence_review` |
| 2. Implementation verification | Hand-calculated synthetic cases (from the source's worked examples where they exist) re-computed by the engine; exact match required | Synthetic | `analytical_validation` |
| 3. Reliability | Same input → same score (already tested: deterministic Decimal engine); sensitivity to one-unit input changes | Synthetic | `analytical_validation` |
| 4. Missing-data behaviour | Score withheld below coverage limits; never imputed as poor | Synthetic | `safety_assessment` |
| 5. Construct validity | Correlation with LE8 computed by a reference implementation on a public dataset with all 8 metrics (NHANES — `governance/datasets.json`, DS-NHANES) | Public, de-identified | `independent_clinical_validation` |
| 6. Indian applicability | Distribution in an Indian sample (LASI or ICMR-INDIAB access needed — `MEDICAL_DATASET_REGISTRY.md`) | Restricted, not downloaded | `independent_clinical_validation` |
| 7. Comprehension | Usability study P-04 (`docs/research/CLINICAL_STUDY_PROTOCOLS.md`): do users read the score as a diagnosis? | Participants | `human_factors` |

Success criteria for steps 5–7 are set before data are seen by the clinical committee **[PENDING]**; this plan
does not invent them.

## 5. What would never be acceptable

* A score shown without its limitations and missing-input list.
* A score computed from unconfirmed extracted values.
* Wording that the score predicts disease or replaces a check-up (prohibited claims CLM-P01 diagnosis and CLM-P03 "clinically validated").
