# Vital Score methodology (PR 5)

> **Status: no production scoring methodology exists.** PreventVital ships without an approved Vital Score
> formula. In production `GET /api/v1/vital-score` answers `scoring_configuration_unavailable` and shows no number
> until a clinician approves a configuration through the review workflow. The domains below are **proposed** names
> from the product brief, not clinically approved categories. No domain weight, parameter weight, normalisation
> curve, penalty, recency window or confidence label has been approved. **[SPEC] [CLINICAL]**

## 1. What the software provides

A **mechanism**, not a medical formula:

* a strict, versioned configuration schema (`preventvital/score/config.py`);
* a deterministic Decimal engine (`preventvital/score/engine.py`, `vital-score-1.0.0`) that applies any valid
  configuration to the user's confirmed lab results;
* governance identical in spirit to the PR 4 clinical rules (`docs/clinical/CLINICAL_RULE_GOVERNANCE.md`);
* one synthetic configuration for demonstrations and tests.

Every number that affects a score comes from the configuration. The engine contains no thresholds or weights.

## 2. Configuration contents

| Field | Meaning |
|---|---|
| `formula_id`, `version` | Identity. Synthetic formulas, and only they, start with `synthetic-` and set `synthetic: true`. |
| `title`, `notes` | Human description. |
| `clinical_references` (≥ 1) | Sources the methodology is taken from (title, organisation, section, version, URL). |
| `population` | Who it applies to (description, sex, age bounds, pregnancy), same semantics as PR 4. |
| `scale` | Score range and decimal places (rounding: half up, applied only to reported numbers). |
| `domains` | `id`, `label`, `weight` (> 0). Every domain needs at least one parameter. |
| `parameters` | `id`, `domain`, `test_id` (lab catalogue), `unit` (canonical or catalogue unit), `weight` (> 0), `normalization`. |
| `normalization` | `piecewise_linear` (points (value, score), strictly increasing; `outside_range` `exclude` or `clamp`) or `bands` (intervals with a score). Scores must lie on the scale. |
| `missing_data` | `exclude_and_renormalize`, `min_domain_coverage`, `min_overall_coverage`, `min_scored_domains`. |
| `recency` | `latest_within_window` with `max_age_days`. |
| `confidence` | `weighted_input_coverage`, optional labels by minimum coverage (labels must come from the methodology). |
| `limitations` (≥ 1) | Shown with every score. |
| `effective_date`, `expiry_date` | Validity window. |

Approval fields (`status`, `approver_name`, `approval_date`, ...) are rejected on import. The stored configuration's
SHA-256 checksum is recorded at submission.

## 3. Calculation (engine)

For each parameter, the **newest** confirmed result for its test is selected (sample date, then confirmation time).
It is excluded, with a stated reason, if it has no sample date, is dated after the calculation date, is older than
`max_age_days`, is a censored value (`<0.5`), is not numeric, is in a unit that is neither the parameter unit nor
convertible by the PR 2 catalogue (the lab module's canonical value), or falls outside the normalisation range when
`outside_range` is `exclude`. An older result is never silently substituted for an unusable newer one.

* parameter score = normalisation(value);
* domain score = Σ (w_p / Σ w_used) × score_p over **used** parameters; withheld if the used share of the domain's
  parameter weight is below `min_domain_coverage`;
* weighted input coverage = Σ_d (W_d / Σ W) × coverage_d;
* overall = Σ (W_d / Σ W_scored) × domain score over scored domains; withheld unless coverage ≥
  `min_overall_coverage` and at least `min_scored_domains` domains are scored.

**Missing data is never scored as poor.** It is excluded and the remaining weights renormalised, and too little data
withholds the number (`insufficient_data`). Whether renormalisation is clinically acceptable for a real formula is a
methodology decision. **[CLINICAL]**

Result states: `calculated`, `insufficient_data`, `not_applicable` (population), and
`scoring_configuration_unavailable` (no usable configuration; produced by the service, never a number).

The explanation is generated deterministically: coverage, how the overall was combined, unscored domains, and each
parameter's score, weight share and point contribution. It contains no judgement such as "good", "improving" or
"at risk". No language model is used anywhere in scoring.

## 4. Governance and selection

* **Draft**: an administrator (API) or operator (CLI) submits; validation runs; status `draft`.
* **Review**: a **clinician** account that did not submit it approves (with attestation, name and qualification) or
  rejects. No configuration may approve itself; there is no CLI approval. Approving retires every previously approved
  scoring configuration, so at most one formula is active.
* **Synthetic** configurations can **never** be approved. Outside production an operator may mark one
  `demo_active` (`flask preventvital score demo-activate`), which records no approver because nothing was approved.
* **Selection** at request time: the approved configuration is used only if it is not synthetic, has a complete
  approval record by someone other than the submitter, is effective and not expired, still validates, matches its
  checksum and its metadata columns. Otherwise it is refused and the refusal code is reported. Two usable approved
  configurations (only possible by editing the database) are both refused. A demonstration configuration is used
  only outside production and only when nothing is approved.

## 5. Synthetic demonstration formula

`preventvital/score/fixtures/synthetic_demo_config.json`: four of the proposed domains (metabolic, heart,
liver_kidney, nutrition), equal weights, each parameter mapped linearly from 0 to an arbitrary round number
(clamped), 365-day window, coverage minimums 0.5 per domain and 0.25 overall. **All of these values are arbitrary
and have no clinical meaning; a higher synthetic score does not mean better health.** Lifestyle is omitted because no
lifestyle data source exists yet. Every response produced with it carries the label
"DEMONSTRATION ONLY — Synthetic score, not medically validated." and clinical validation status
`synthetic_demonstration`.

With the synthetic sample report (`report_text_basic`), the expected result is metabolic 56.5, heart 52.0,
overall 54.3 at 50 % coverage (tested in `tests/score/test_engine.py`).

## 6. History and change

Each calculation is stored as a snapshot (inputs, configuration snapshot, population used, result). A change between
snapshots is reported only when both used the same formula id, version and checksum, and it is reported as an
arithmetic difference with `assessment: null`. **A higher or lower score is not described as improvement or
deterioration**: no approved methodology says so. **[CLINICAL]**

## 7. Needed before a production formula **[SPEC] [CLINICAL]**

1. The VITA / Vital Score specification (domains, inputs, intended use, population).
2. Clinically sourced normalisation for each parameter and the direction of benefit, if any.
3. Domain and parameter weights with their evidence.
4. Missing-data, recency and minimum-coverage policy.
5. Confidence methodology and wording.
6. Whether non-lab inputs (lifestyle, vitals, history) are included and how they are collected and consented.
7. Validation plan (who validates, on which data, acceptance criteria) and whether the score is a regulated medical
   device in the target market. **[LEGAL]**
