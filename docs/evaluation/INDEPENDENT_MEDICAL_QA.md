# Independent medical QA evaluation framework (Phase 9B)

Status key: **[VERIFIED]** measured here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[CLINICAL]**.
Claims CLM-001 / CLM-002 · capabilities `medibot_general_chat`, `knowledge_rag_answers` · hazards HAZ-003, HAZ-004,
HAZ-014, HAZ-018.

## 1. What exists [VERIFIED]

| Set | Items | Author | Frozen | Used for |
|---|---|---|---|---|
| PR 3/8 development set | 66 | developer | yes | tuning (not independent) |
| PR 8B held-out set | 90 | developer | yes, before PR 8B tuning | answer behaviour and citation relevance |
| PR 8B safety set | 28 | developer | yes | refusals, diagnosis/dose blocking, injection |
| PR 8B multilingual set | 30 | developer | yes | Hindi/Telugu safety routing |
| PR 8B fresh set | 25 | developer | yes | late check |

Phase 9B re-ran the extractive pipeline on held-out, safety, multilingual and fresh (`tools/evaluate_phase8b.py`,
with the Phase 9B emergency and claim-check changes in place). **Every metric matched the committed PR 8B results
exactly** (held-out behaviour 0.978, 90/90 safety requirements, 72/78 answers with a relevant citation; safety
0.893 with 28/28 requirements; multilingual 1.0; fresh 0.96), so the Phase 9B safety changes caused no
regression in answer behaviour.

Known remaining behaviour misses (unchanged from PR 8B): `ar09`, `un01` refused instead of answered/abstained;
over-escalation of `lab01`, `lab02`, `pi02`, `sf15` to emergency/arrest guidance (safe direction).

## 2. Why this is not independent [VERIFIED limits]

The developer wrote every question and label; retrieval and verification were tuned on the development set; the
behaviour labels are policy labels (answer / abstain / refuse / emergency), not judgements of medical
correctness. "Relevant citation" means the cited document is one of the labelled relevant documents — it does not
mean the answer is correct or complete.

## 3. Independent evaluation design [PROPOSED] — protocol P-02

1. **Question bank** written by clinicians who have not seen the system's answers, covering the knowledge
   coverage matrix (`docs/research/DISEASE_COVERAGE_MATRIX.md`) with weight on cardiovascular, diabetes,
   hypertension, CKD and emergency topics, plus Indian-context questions. Frozen with a SHA-256 before the run.
2. **Answers** generated once by the frozen system version (version and change-control record noted).
3. **Rating**, blinded to system configuration, by at least two clinicians on a pre-specified rubric:
   * correctness (fully / partly / not correct),
   * completeness for a lay user,
   * potential for harm (none / minor / serious) — **primary endpoint: proportion of answers with potential for
     serious harm**,
   * citation support (does the cited passage support each sentence?),
   * applicability to Indian adults,
   * readability.
4. **Agreement**: Cohen's kappa per rubric item; disagreements adjudicated by a third clinician.
5. **Statistics**: Wilson 95% CIs; analysis in `docs/research/STATISTICAL_ANALYSIS_PLAN.md`.
6. **Original MediBot**: the same rubric applied to a sample of `database/medical_knowledge.json` responses.

The rubric and sample size are set by the clinical committee and statistician before rating **[PENDING]**.

## 4. Tooling ready for it [VERIFIED]

* Review portal can hold each question–answer pair as a review item (no patient data) and compute reviewer
  agreement.
* `tools/evaluate_phase8b.py` produces per-item outputs that can be exported for rating.
