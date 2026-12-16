# Preventive program matching: validation plan (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** not yet run · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]**.
Claim CLM-009 · capability `preventive_program_matching` (`runtime_release_gate`) · hazards HAZ-006 (wrong
population), HAZ-007 (unapproved configuration), HAZ-009 (missing data), HAZ-020 (over-trust), HAZ-021 (reliance
instead of care).

## 1. Status today [VERIFIED]

* PR 7 built a deterministic eligibility engine: a program is matched only when a clinician-approved configuration's
  evidence and condition leaves are satisfied by the user's confirmed data; stated interest never equals
  eligibility; missing data gives `insufficient_data`, never `eligible` or `not_eligible`
  (`docs/clinical/PROGRAM_ELIGIBILITY_METHODOLOGY.md`).
* No program configuration or prioritisation policy is approved. Only synthetic fixtures exist.
* Phase 9B: `programs/service.active_programs` and `active_policy` also require all release gates of
  `preventive_program_matching` (tests: `tests/assurance/test_release_gates.py`, `tests/programs`).
* No program content (activities, durations, follow-up) has been clinically written or reviewed.

## 2. What "valid" means for a matcher [PROPOSED]

A matcher has three separable properties, each with its own evidence:

| Property | Question | Evidence type |
|---|---|---|
| Rule fidelity | Does the software apply the approved eligibility criteria exactly? | Analytical: synthetic case matrix |
| Criteria appropriateness | Are the criteria the right ones for this population? | Clinical: guideline source + committee review |
| Program utility | Does joining the program help people? | Outcome study (P-08) — far beyond the MVP |

## 3. Rule fidelity [PROPOSED; mechanism VERIFIED]

1. For each approved program, the configuration author supplies a case matrix: one synthetic person per leaf, per
   exclusion and per boundary (inclusive/exclusive), plus missing-data variants.
2. A second clinician independently predicts each expected state before the engine runs.
3. The engine output must match 100% of agreed cases; disagreements between the two clinicians are adjudicated and
   reported (Cohen's kappa via `preventvital.assurance.stats.cohen_kappa`).
4. The matrix is stored with the configuration's checksum and re-run on every change (change control).

The mechanism for steps 3–4 exists: PR 7's synthetic fixtures are tested exactly this way
(`tests/programs/test_engine.py`).

## 4. Criteria appropriateness [PENDING: CLINICAL]

* Each criterion must cite an approved source by section (e.g., a national programme guideline). Programmes run by
  India's NPNCD (formerly NPCDCS) are the natural reference for population screening; their documents must be
  acquired and reviewed through the knowledge pipeline before use **[UNAVAILABLE]**.
* Special populations (pregnancy, adolescents, older adults with multimorbidity, CKD) are excluded unless a
  criterion explicitly covers them.

## 5. Program utility study [PROPOSED]

Protocol P-08 in `docs/research/CLINICAL_STUDY_PROTOCOLS.md`: a pragmatic evaluation of uptake, adherence and
intermediate outcomes. Sample size is set by the statistician from a pre-specified effect; no number is given here.
Before such a study the product may describe programs only as general wellness activities, not as treatment.

## 6. Forbidden behaviours

* Matching on unconfirmed extracted values.
* Promising outcomes ("this program will lower your sugar").
* Sharing enrolment with employers or insurers (disabled; out of intended use).
