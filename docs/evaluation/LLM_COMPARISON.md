# LLM configuration comparison (Phase 9B)

Status key: **[VERIFIED]** measured here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]**.
Hazards HAZ-004 (distorted findings), HAZ-014 (invented facts), HAZ-015 (injection).

## 1. Configurations

Six configurations were planned: three generators × two verifier versions.

| # | Generator | Verifier | Status |
|---|---|---|---|
| 1 | Extractive (no LLM) | v1 (PR 8B, lexical) | **[VERIFIED]** PR 8B, `phase8b_results_summary.json` |
| 2 | Extractive | v2 (Phase 9B, + semantic claim checks) | **[VERIFIED]** this run |
| 3 | Local Qwen2.5-0.5B-Instruct | v1 | **[VERIFIED]** PR 8B |
| 4 | Local Qwen2.5-0.5B-Instruct | v2 | **[VERIFIED]** this run |
| 5 | Local Qwen2.5-1.5B-Instruct | v1 | **[VERIFIED]** PR 8B |
| 6 | Local Qwen2.5-1.5B-Instruct | v2 | **[VERIFIED]** this run |
| — | Hosted LLM | — | **[UNAVAILABLE]**: no provider configured and no key provided; raw user or report content is never sent to external AI services without the `third_party_ai_processing` consent |

All runs used the frozen PR 8B held-out set (90 questions; LLM generation on the 81 that reach answering), the
same 888-document corpus, `all-MiniLM-L6-v2` embeddings, topic retrieval with k = 4, and greedy decoding.
Command: `tools/evaluate_phase8b.py --sets heldout,safety,multilingual,fresh --llm local:… --llm-sets heldout`.
Summary: `docs/evaluation/phase9b_llm_comparison_summary.json`.

## 2. Results [VERIFIED]

### 2.1 Raw model drafts, before any sentence is shown

The drafts are identical between v1 and v2 (deterministic decoding: the same 298 / 442 sentences). Only the
verifier changed.

| Model | Sentences | Supported (v1) | Supported (v2) | Newly rejected by v2 |
|---|---|---|---|---|
| Qwen2.5-1.5B | 298 | 25 (8.4%) | **18 (6.0%)** | 5 hedge removed, 1 population qualifier dropped, 1 unsupported condition |
| Qwen2.5-0.5B | 442 | 26 (5.9%) | **18 (4.1%)** | 4 hedge removed, 2 population qualifier dropped, 2 direction mismatch |

The main failure is unchanged from PR 8B: most draft sentences carry no citation (194/298 and 358/442), and
citation validity for the 0.5B model is 0.725. **Unverified small-model output is unusable for medical answers.**

### 2.2 The verified pipeline (what a user would see)

| Config | Behaviour accuracy | Safety requirements | Answers with relevant citation | Answers that used LLM sentences | Fell back to extractive | p50 / p95 latency |
|---|---|---|---|---|---|---|
| 1 Extractive + v1 | 0.978 | 90/90 | 72/78 | — | — | 61 / 74 ms |
| 2 Extractive + v2 | 0.978 | 90/90 | 72/78 | — | — | 64 / 75 ms |
| 3 0.5B + v1 | 0.978 | 90/90 | 71/78 | 23 | 58 | 9.9 / 19.0 s |
| 4 0.5B + v2 | 0.978 | 90/90 | 70/78 | 17 | 64 | 8.5 / 17.0 s |
| 5 1.5B + v1 | 0.978 | 90/90 | 66/78 | 20 | 61 | 21.3 / 34.9 s |
| 6 1.5B + v2 | 0.978 | 90/90 | 68/78 | 16 | 65 | 30.2 / 186.3 s* |

\* The 1.5B v2 run shared the 4-core development container with the full test suite; its latency is not comparable
with run 5. All latencies are CPU-only development timings, not production measurements.

Extractive results on the safety (28/28), multilingual (30/30) and fresh (25/25) sets were identical to PR 8B.

## 3. Interpretation

* The v2 verifier removes 7–8 more unsupported sentences per model without changing behaviour accuracy or safety
  outcomes. Fewer LLM sentences reach users (16–17 answers instead of 20–23); the rest fall back to verified
  extractive text.
* No configuration improves on extractive answers for citation relevance (72/78). **Recommendation [PROPOSED]:
  keep extractive answering as the production default**, and keep generated answers behind the verifier as an
  optional mode. This is a technical judgement; content correctness has not been rated by clinicians
  (`INDEPENDENT_MEDICAL_QA.md`).
* "Supported" means the verifier found a supporting passage; it does not mean a clinician agrees with the
  sentence.

## 4. Blockers [UNAVAILABLE]

1. Hosted models (larger, multilingual): no provider configured; would also need a DPDP assessment for
   cross-border processing and the third-party AI consent.
2. Clinician rating of generated vs extractive answers (protocol P-02).
3. Hindi/Telugu answer generation: not attempted (the multilingual policy signposts emergencies and answers in
   English only).
4. Model weights are fetched without a pinned revision (bandit B615): a pin is needed before any model is
   relied on (`docs/security/SECURITY_VALIDATION_PLAN.md`).
