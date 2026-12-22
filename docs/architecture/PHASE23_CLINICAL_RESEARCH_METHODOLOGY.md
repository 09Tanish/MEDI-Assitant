# Phase 23: clinical research and cardiovascular methodology

**Nothing here is clinically approved, and no user sees a risk estimate.** Built on PR #22 (`9a2350d`) plus the combined
acceptance record (CHG-2026-022). Owner authorisation: `docs/quality/R1_BASELINE_DECISION.md` §7.

## Requirement status

| ID | Status | Evidence |
|---|---|---|
| CR-01 Research protocol | Implemented; not independently reviewed | `docs/research/CR01_RESEARCH_PROTOCOL.md` |
| CR-02 Model comparison | Implemented; 16 entries | `docs/research/CARDIOVASCULAR_MODEL_COMPARISON.md` |
| CR-03 Indian population | Implemented; key studies read as abstracts | `docs/research/INDIAN_POPULATION_EVIDENCE.md` §5 |
| CR-04 Vital Score | Decision recorded: no score activated; three disabled candidates | `docs/research/PHASE23_REVIEW_PACKAGES.md` §4 |
| CR-05 Calculation engine | Implemented for Globorisk, PCE, Framingham BMI, LE8. Other models blocked (below) | `preventvital/cardio/` |
| CR-06 Cardiac arrest | Implemented; prediction prohibited | `docs/research/CARDIAC_ARREST_SCIENTIFIC_REVIEW.md` |
| CR-07 Prevention programs | Candidate criteria prepared; none active | Review packages §5 |
| CR-08 Conversions (W14) | Package prepared; biochemist review pending | Review packages §1 |
| CR-09 Freshness (W16) | Research done; no published input-validity window found | Review packages §2 |
| CR-10 Conflicts (W03) | All six investigated; none resolved | Review packages §3 |
| CR-11 Eligibility | Implemented | `preventvital/cardio/assessment.py` |
| CR-12 Uncertainty | Implemented; seven separate states, nothing imputed | `tests/cardio/test_api_governance.py` |
| CR-13 Model registry | Implemented | `governance/clinical_model_registry.json` |
| CR-14 Reproducibility | 42 reference cases plus 528 comparison profiles | `tests/cardio/test_equations.py` |
| CR-15 Validation protocol | Draft; not started | `docs/clinical/CVD_CLINICAL_VALIDATION_PROTOCOL.md` |
| CR-16 User interface | Implemented; no usability test with people | `frontend/src/components/health/CardioMethodology.tsx` |
| CR-17 Integration | Implemented for VITA, data quality and governance; Vital Score, Risk Engine and programs unchanged | §3 |
| CR-18 Testing and governance | See the pull request for the final results | `governance/` |

## 1. How an estimate is stopped

```
your records ─► inputs with status and source ─► approved model? ─► applies to you? ─► all inputs? ─► usable? ─► estimate
                (nothing filled or inferred)          no │             no │              no │           no │
                                                         ▼               ▼                ▼              ▼
                                               unapproved methodology  not applicable  incomplete    not usable
```

An approval needs a clinician who is not the submitter, passed reference checks, verified eligibility rules, and hashes of
the exact registry entry and parameter file. If either file changes, the approval stops working. Production also needs the
release gates. There is no demonstration mode and no public calculator endpoint.

## 2. Selected methods

| Method | Decision | Reason |
|---|---|---|
| Globorisk office, India | First candidate for clinical review | Best performer in the one Indian cohort that tested tools against outcomes; PreventVital records every input; MIT licence; matches the authors' code |
| Globorisk laboratory, India | Second candidate | Same evidence, but needs cholesterol in mmol/L (W14) |
| Life's Essential 8 | Candidate for the Vital Score only | Published health construct, not a risk model. PreventVital does not collect its diet questionnaire |
| PCE | Reference only | US model. It needs a race group, which is never recorded or guessed, so it never gives an estimate |
| Framingham BMI and Indian recalibrations | Reference only | Coefficients checked against a secondary source only; one table discrepancy; the recalibrations disagree |
| WHO, PREVENT, SCORE2, SCORE2-OP, SCORE2 Asia-Pacific, QRISK3, AICVD | Blocked | Exact parameters not accessible, or licence not clear |
| INTERHEART, HCM Risk-SCD | Not for personal use here | Case-control score; specialist tool |

Globorisk is not "validated for India". The evidence is one rural cohort with 102 events over five years, read as an abstract.

## 3. Integration

- **Data quality:** inputs come through the Phase 20 readiness checks. Conflicting, unconfirmed or unsupported values are refused.
- **VITA:** says whether an estimate is available and what is missing. It never receives a risk number.
- **Vital Score, Risk Engine, programs:** unchanged. No model feeds them.
- **Audit:** viewing an assessment is recorded with a count only, never with values.

## 4. Defects found and fixed in this phase

- Unanswered heart history was treated as "none" when a related question was answered. It is now missing.
- Recorded readings are stored as text, and the calculator refused them. They are now read as numbers without changing the record.
- A recorded sex with no published equation is now reported as such and never mapped.
- The registry said no Indian outcome validation existed. It does (PMID 38149975), and the entries were corrected.

## 5. Recorded for the final audit, not fixed

- The Phase 18 value extractor misreads "5.7%" as "7%" and accepts a standard deviation as a cut-off. The effect is a false
  conflict, so content is over-restricted. No wrong threshold is shown.
