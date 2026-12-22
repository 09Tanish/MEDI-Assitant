# Cardiovascular risk models: selection and validation plan (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** not yet run · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]**.
Capability `who_cvd_risk_estimate` (`not_implemented`) · claim CLM-010 (not eligible) · hazards HAZ-006 (wrong population), HAZ-007, HAZ-020.

**Phase 23 update (2026-12-22):** some models are now implemented for research (`docs/research/CARDIOVASCULAR_MODEL_COMPARISON.md`), and one Indian cohort has tested models against outcomes (`docs/research/INDIAN_POPULATION_EVIDENCE.md` §5). **None is approved or active.** The detailed study design is `CVD_CLINICAL_VALIDATION_PROTOCOL.md`. The text below is the Phase 9B record.

PR 9 built an input-readiness view
(`docs/clinical/CVD_INPUT_READINESS.md`) that only reports which inputs are present. This document plans how a
model would be chosen and validated; it does not choose one.

## 1. Candidate models [VERIFIED citations]

Citations checked against PubMed esummary on 2026-12-16.

| Model | Source | Population developed in | Outcome | Notes for India |
|---|---|---|---|---|
| WHO CVD risk charts, South Asia region | WHO CVD Risk Chart Working Group, *Lancet Glob Health* 2019; PMID 31488387 | Recalibrated to 21 global regions from pooled cohorts | 10-year fatal + non-fatal MI and stroke | Only model with an explicit South Asia recalibration; lab and non-lab versions; used by India's NPNCD/HEARTS context **[VERIFY programme use: PENDING]** |
| PREVENT | Khan SS et al., *Circulation* 2024; PMID 37947085 | US cohorts | 10- and 30-year total CVD, ASCVD, heart failure | Includes eGFR; not validated in Indian adults **[UNAVAILABLE]** |
| SCORE2 | SCORE2 working group, *Eur Heart J* 2021; PMID 34120177 | European cohorts, four risk regions | 10-year fatal + non-fatal CVD, age 40–69 | No Indian region |
| SCORE2-OP | *Eur Heart J* 2021; PMID 34120185 | Older Europeans ≥ 70 | Same | No Indian region |
| Framingham general CVD | D'Agostino RB et al., *Circulation* 2008; PMID 18212285 | US (Framingham) | 10-year general CVD | Known to mis-calibrate in other populations; Indian evidence mixed |
| Indian-derived models | — | — | — | No widely adopted, externally validated Indian model was identified in this phase **[UNAVAILABLE]**; a systematic search is step 2 below |

## 2. Selection process [PROPOSED]

1. **Intended use first** (`INTENDED_USE.md`): who sees the number (user vs clinician), and what action follows.
   A user-facing risk number is a higher-risk claim than a clinician-facing one.
2. **Systematic search** for models developed or externally validated in Indian adults (PubMed, plus ICMR and
   WHO SEARO grey literature), appraised with PROBAST+AI.
3. **Licensing**: confirm the model coefficients may be implemented **[LEGAL]**. WHO charts are published
   under WHO's licence terms; check the specific terms before coding.
4. **Committee decision** recorded as a `evidence_review` gate decision on `who_cvd_risk_estimate`.

## 3. Validation steps once a model is chosen [PROPOSED]

| Step | Method | Gate |
|---|---|---|
| Implementation verification | Re-compute every published worked example / chart cell; zero tolerance beyond rounding | `analytical_validation` |
| Input checks | Units, ranges, missing-data refusal, out-of-population refusal (age, prior CVD, pregnancy) | `analytical_validation`, `safety_assessment` |
| External validation in Indian data | Calibration (calibration-in-the-large, slope, plot), discrimination (C-statistic), decision-curve analysis; TRIPOD+AI reporting (Collins GS et al., *BMJ* 2024; PMID 38626948) | `independent_clinical_validation` |
| Recalibration (if needed) | Only with a documented method and re-validation; a recalibrated model is a new model | all |
| Communication | Risk shown with its uncertainty and population; tested in usability study P-04 | `human_factors` |

### Data needed [UNAVAILABLE]

An Indian cohort with baseline risk factors and ≥ 10-year CVD outcomes. Candidates in
`MEDICAL_DATASET_REGISTRY.md` (e.g., CARRS-type cohorts, LASI for cross-sectional distribution only). None is
accessible to the project today. Cross-sectional surveys (NFHS, STEPS, ICMR-INDIAB) can describe input
distributions but **cannot** validate a prediction model, because they have no outcomes.

## 4. What is explicitly not allowed

* Encoding any coefficient or chart from memory. Coefficients come from the primary source, cited by section.
* Showing a risk number from a synthetic or unapproved configuration in production (enforced by
  `preventvital/assurance/gates.py` once implemented; `not_implemented` capabilities are always refused).
* Using a model outside its population without a warning and committee approval.
