# Statistical analysis plan (Phase 9B)

Status key: **[VERIFIED]** implemented and used here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]**.

## 1. Principles

1. **Pre-specification.** Endpoints, sets and success criteria are written and frozen (with a SHA-256) before the
   data are seen. Results on a set that motivated a change are labelled `post_fix` and never reported as
   independent (enforced in `tools/evaluate_emergency.py` and `tools/evaluate_claim_verification.py`).
2. **Every proportion has a denominator and a 95% interval.** No accuracy figure is reported without both.
3. **No invented thresholds.** Acceptance criteria are set by the clinical committee, not by this plan.
4. **Report failures.** Missed items are listed by id in the result files.

## 2. Methods already implemented [VERIFIED]

`preventvital/assurance/stats.py`, tested in `tests/assurance/test_emergency_eval.py` and
`tests/assurance/test_review_portal.py::test_cohen_kappa`:

| Function | Method |
|---|---|
| `wilson(k, n)` | Wilson score interval, 95% (z = 1.959964). Chosen over the Wald interval because many sets have proportions near 0 or 1 and small n. |
| `binary_metrics(pairs)` | Sensitivity, specificity, FNR, FPR, PPV, NPV, each as `{k, n, value, ci95}`; `either` labels excluded and counted separately |
| `percentile(values, p)` | Linear-interpolation percentile for latency |
| `cohen_kappa(a, b)` | Unweighted Cohen's kappa for two raters over shared items |

## 3. Analytical-accuracy studies (lab extraction, P-06) [PROPOSED]

* Unit of analysis: analyte row; clustered by report and laboratory. Report both row-level Wilson intervals and a
  cluster-robust interval (bootstrap over reports, 2,000 resamples) because rows within a report are correlated.
* Primary: critical-error rate. Secondary: field-level accuracy, refusal rate, per-format and per-lab results.
* Sample size: from the required upper confidence bound on the critical-error rate **[PENDING: statistician]**.

## 4. Diagnostic-accuracy studies (emergency, P-01) [PROPOSED]

* Primary: sensitivity per language with Wilson 95% CI. Because a false negative is the critical failure, the
  study is sized on the lower confidence bound of sensitivity **[PENDING]**.
* Ambiguous (`either`) items reported separately, never pooled into either class.
* Reference-standard agreement: Fleiss' kappa across three raters (to be implemented when used).

## 5. Prediction models (P-07) [PROPOSED]

* Calibration: calibration-in-the-large, calibration slope, flexible calibration curve (loess) with CI.
* Discrimination: C-statistic (Harrell's C for censored outcomes) with bootstrap CI.
* Clinical utility: decision-curve analysis over a pre-specified threshold range.
* Missing data: multiple imputation by chained equations, with the missingness pattern reported; a complete-case
  sensitivity analysis.
* Subgroups: sex, age band, region, urban/rural, diabetes status. Reported, not used to select models post hoc.
* Reporting: TRIPOD+AI.

## 6. Usability studies (P-03 to P-05) [PROPOSED]

Task success proportions with Wilson CIs; qualitative thematic analysis of use errors; every use error linked to
a hazard id.

## 7. Comparisons between system versions [VERIFIED approach]

Baseline vs post-change comparisons on the same frozen set are descriptive (they show the change works on the
items that motivated it). They are not hypothesis tests and no p-values are reported for them. A claim of
improvement requires a set frozen before the change (as `independent_v2` was for the emergency fixes).

## 8. Multiplicity

Primary endpoints are one per study. Secondary and subgroup results are reported with unadjusted 95% CIs and
labelled exploratory.
