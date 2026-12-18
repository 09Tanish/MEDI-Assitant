# Phase 20 data-quality evaluation

Benchmark: `evaluation/data_quality/cases_v1.json` (118 synthetic cases), frozen before the first run
(SHA-256 `d7ba42f0df748400ada115f88627f31697de911d6137c64ab19f67ce78764672`, `FROZEN.json`). Evaluator:
`tools/evaluate_phase20.py` (refuses to run on a changed case file). **Synthetic engineering benchmark; no clinical
validity is claimed.**

## Results

Run 1 (`docs/evaluation/phase20_results_run1_prefix.json`) was the first run; run 2 (`phase20_results.json`) is after
the fixes listed below. The cases were not changed between runs.

| Set | Run 1 | Run 2 | Key safety measure (run 2) |
|---|---|---|---|
| Validation (DQ-01) | 26/26 | 26/26 | valid values falsely rejected: 0 of 13 |
| Unit conversion (DQ-03) | 16/22 | 20/22 | unsafe conversions performed: 0 of 10 that must be refused |
| Duplicate / conflict detection (DQ-06/07), 17 scenarios | 17/17 | 17/17 | duplicates P 1.0 R 1.0 (7 groups); conflicts P 1.0 R 1.0 (5); repeats wrongly flagged 0 of 6 |
| Historical compatibility (DQ-09) | 16/16 | 16/16 | unsafe "compatible" verdicts: 0 |
| Missing data and freshness (DQ-08/10) | 15/16 | 16/16 | |
| Downstream readiness (DQ-13) | 14/14 | 14/14 | ineligible rows passed as eligible: 0 |
| End-to-end (DQ-18), 7 scenarios | 6/7 | 7/7 | isolation 404, anonymous 401, withdrawal erases, concurrent 409, duplicate counted once, conflict excluded from Vital Score, no values in errors |
| Latency | | | `detect` on 600 observations: median 1.49 ms (20 runs, build container; indicative) |

## Run-1 failures and what was done

| Case | Cause | Action |
|---|---|---|
| C07, C08, C19, C22 | Registry did not resolve official UCUM codes (`[lb_av]`, `[in_i]`, `[ft_i]`) | **Engine fix**: UCUM codes now resolve (collision-checked); regression test `test_official_ucum_codes_resolve_to_the_same_units` |
| F04 | A date-only sample date that is already today in India was "in the future" at 20:00 UTC | **Engine fix**: date-only dates compared with UTC+14; regression test `test_date_only_sample_is_not_in_the_future_while_it_is_today_somewhere` |
| E03 | Evaluator withdrew consent through an unsupported request instead of the real `/withdraw` endpoint | **Evaluator harness fix** (disclosed); the product behaviour was already covered by `test_withdrawing_consent_and_deleting_reports_erase_dq_records` |
| C06, C11 (still failing) | Frozen labels `arbitrary_unit` / `incompatible` differ from the code's `arbitrary_unit_not_convertible` / `incompatible_dimension`; the conversion was correctly refused in both | Not changed. Counted as failures; no label aliasing added after seeing results |

## Limitations

Cases were written by the same engineering session that wrote the code (no independent author); expected outcomes
encode the specification, not clinical truth; all data is synthetic; the run-2 result is after fixes informed by
run 1, so it is optimistic for the fixed categories. A held-out set written by a different author is needed before
any claim beyond engineering correctness.
