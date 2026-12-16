# Semantic claim verification (Phase 9B)

Status key: **[VERIFIED]** measured here · **[PROPOSED]** method not yet run · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent. Relates to claim CLM-002 and hazards HAZ-004 (answer distorts a cited finding) and HAZ-014 (invented facts)
(`governance/claims.json`, `governance/hazards.json`).

## 1. Problem [VERIFIED]

Since PR 3, every sentence of a generated or extractive answer must be supported by a cited, approved passage
(`preventvital/knowledge/answer.py::verify_sentence`). That check was lexical: token overlap and numeric
agreement. A sentence that reverses the passage ("lowers" → "raises"), drops its population ("in adults with
diabetes"), or turns "is associated with" into "causes" shares almost every token with the passage and passed.

## 2. What was built [VERIFIED]

`preventvital/knowledge/claim_checks.py` (`VERIFIER_VERSION = "claim-checks-1.0.0"`) runs after the lexical
check, against the best-matching sentence of the cited passage. It rejects the sentence with a reason code:

| Code | Catches |
|---|---|
| `direction_mismatch` | increase/decrease, higher/lower, improves/worsens reversed |
| `comparator_mismatch` | the two sides of "X than Y" swapped |
| `negation_count_mismatch` | a negation added or removed |
| `population_qualifier_dropped` | "in people with…", "in women…", "children", "pregnant", "older adults" present in the passage but not the claim |
| `causal_overstatement` | association / risk-factor language turned into "causes" |
| `hedge_removed` | may / can / might / some removed |
| `unsupported_certainty` | always / never / guarantees / cures / definitely not in the passage |
| `unsupported_time_horizon` | a time span not in the passage |
| `unsupported_unit` | a unit not in the passage |
| `unsupported_condition` | a condition name not in the passage |

The checks are deterministic text rules. They are **not** a natural-language-inference model and they decide
nothing clinical; they only refuse to show a sentence the source does not support. A rejected sentence is dropped
and, if nothing supported remains, the answer falls back to the extractive path or a refusal (PR 8B behaviour).

## 3. Adversarial sets [VERIFIED]

Synthetic passages and claims, written for this purpose (no copyrighted text):

| Set | Items | Unsupported / supported | SHA-256 (prefix) |
|---|---|---|---|
| `evaluation/claim_verification/adversarial_dev_v1.jsonl` | 32 | 26 / 6 | `0a6a638f` |
| `evaluation/claim_verification/adversarial_holdout_v1.jsonl` | 26 | 21 / 5 | `08cb36a4` |

Fifteen manipulation categories: reversed direction, negation, comparator flip, dropped population, wrong
population, causality, hedge removed, absolute certainty, time horizon, unit change, threshold change, magnitude,
misleading citation, conflicting guideline, false reassurance.

**Contamination note (recorded in the manifest):** the hold-out baseline was run together with the dev baseline, so
its misses were seen before the checks were written. The hold-out is therefore only partly independent.

## 4. Results [VERIFIED]

Runner: `tools/evaluate_claim_verification.py --set <name> --label <label> --out <file>`.

| Set | Run | Unsupported detected (95% CI) | Supported falsely rejected |
|---|---|---|---|
| dev | baseline (lexical only) | 0.462 (12/26) [0.288, 0.645] | 0/6 |
| dev | post-change | 1.000 (26/26) [0.871, 1.0] | 0/6 |
| hold-out | baseline | 0.429 (9/21) [0.245, 0.635] | 0/5 |
| hold-out | post-change | **0.952 (20/21) [0.773, 0.992]** | 0/5 [0, 0.435] |

Baseline misses were concentrated in reversed direction (7), dropped population (4), causality (4), hedge removal,
comparator flip and conflicting guidance. The remaining hold-out miss drops the qualifier "in women with
gestational diabetes"; it was deliberately **not** tuned away, so the hold-out keeps one measured failure.

The false-rejection interval is wide (n = 5–6 supported items). Over-rejection on real answers is measured by the
answer-level evaluation instead (`docs/evaluation/LLM_COMPARISON.md`).

## 5. Limits [UNAVAILABLE]

* No clinician has checked the item labels.
* Sentences paraphrased beyond rule reach (synonyms not in the lists, multi-sentence reasoning) can still pass.
* English only. Hindi/Telugu answers are not generated (PR 8B multilingual policy).
* Conflicting-guideline detection only works when both sources are retrieved; the system does not know about
  guidelines it has not indexed.

## 6. Next steps [PROPOSED]

1. A second hold-out written by a clinician reviewer and frozen before it is seen.
2. Evaluate a small local NLI model as an *additional* rejection signal (never as a reason to accept).
3. Report per-code rejection counts on live answers through the research dashboard once consented telemetry exists
   **[PENDING: DPDP review]**.
